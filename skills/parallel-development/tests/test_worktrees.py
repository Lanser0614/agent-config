import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "scripts/worktrees.py"


class Worktrees(unittest.TestCase):
    def call(self, root, *args, success=True):
        result = subprocess.run(args, cwd=root, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr + result.stdout)
        return result.stdout.strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.root = Path(temp.name).resolve() / "my repo"
        self.root.mkdir()
        self.call(self.root, "git", "init", "-b", "develop")
        self.call(self.root, "git", "config", "user.name", "Tester")
        self.call(self.root, "git", "config", "user.email", "test@example.org")
        self.commit(self.root, ".gitignore", ".env")
        self.base = self.call(self.root, "git", "rev-parse", "HEAD")
        self.call(self.root, sys.executable, CLI, "start", "demo", "feature/a", "feature/b")
        self.a, self.b = [self.root.with_name(f"my repo-demo-{n}") for n in (1, 2)]
        self.commit(self.a, "a", "one")
        self.commit(self.b, "b", "two")

    def commit(self, root, name, text):
        (root / name).write_text(text)
        self.call(root, "git", "add", name)
        self.call(root, "git", "commit", "-m", name)

    def finish(self, ok=False, code="pass"):
        self.call(self.root, sys.executable, CLI, "finish", "demo", "--apply",
                  "--check", sys.executable, "-c", code, success=ok)
        if not ok:
            self.assertTrue(self.a.exists() and self.b.exists())

    def test_preview_then_integrate_and_keep_branches_and_foreign_tree(self):
        other = self.root.with_name("foreign")
        self.call(self.root, "git", "worktree", "add", "--detach", other)
        self.call(self.root, sys.executable, CLI, "finish", "demo")
        self.assertEqual(self.call(self.root, "git", "rev-parse", "HEAD"), self.base)
        self.finish(True, "assert open('a').read() == 'one' and open('b').read() == 'two'")
        self.assertTrue(other.exists())
        self.assertFalse(self.a.exists() or self.b.exists())
        for branch in ("feature/a", "feature/b"):
            self.call(self.root, "git", "merge-base", "--is-ancestor", branch, "HEAD")

    def test_failed_verification_and_retry(self):
        self.finish(code="raise SystemExit(1)")
        self.finish(True)

    def test_dirty_ignored_locked_wrong_branch_and_target(self):
        for path in (self.b / ".env", self.a / "new", self.root / "local"):
            path.write_text("keep")
            self.finish()
            self.assertTrue(path.exists())
            path.unlink()
        self.call(self.root, "git", "worktree", "lock", self.b)
        self.finish()
        self.call(self.root, "git", "worktree", "unlock", self.b)
        self.call(self.b, "git", "switch", "-c", "unexpected")
        self.finish()
        self.call(self.b, "git", "switch", "feature/b")
        self.call(self.root, "git", "switch", "-c", "other")
        self.finish()
        self.assertEqual(self.call(self.root, "git", "rev-parse", "HEAD"), self.base)

    def test_conflict_preserves_both(self):
        self.commit(self.b, "a", "conflict")
        self.finish()
        self.assertIn("AA a", self.call(self.root, "git", "status", "--short"))

    def test_during_checks(self):
        self.finish(code=f"from pathlib import Path; Path({str(self.b / '.env')!r}).touch()")

    def stage(self, action, *extra, ok=True):
        flags = [] if action == "status" else ["--apply"]
        return self.call(self.root, sys.executable, CLI, action, "demo", *flags, *extra, success=ok)

    def test_separate_stages_and_stale_verification(self):
        self.stage("cleanup", ok=False)
        self.stage("integrate")
        self.stage("cleanup", ok=False)
        self.stage("verify", "--check", sys.executable, "-c", "pass")
        self.commit(self.root, "new", "changed")
        self.stage("cleanup", ok=False)
        self.stage("verify", "--check", sys.executable, "-c", "pass")
        self.stage("cleanup")
        self.stage("cleanup")
        self.assertIn("removed", self.stage("status"))

    def test_ignored_artifact_requires_opt_in_and_protects_secrets(self):
        self.commit(self.b, ".gitignore", ".env\nvendor/\n")
        vendor = self.b / "vendor"
        vendor.mkdir()
        (vendor / "autoload.php").touch()
        self.stage("integrate")
        self.stage("verify", "--check", sys.executable, "-c", "pass")
        self.stage("cleanup", ok=False)
        secret = vendor / ".env.local"
        secret.touch()
        self.stage("cleanup", "--allow-artifact", "vendor", ok=False)
        self.assertTrue(secret.exists() and self.a.exists())
        self.assertIn("vendor", self.stage("status"))
        secret.unlink()
        self.stage("cleanup", "--allow-artifact", "vendor")
        self.assertFalse(self.b.exists())

    def test_failed_recheck_invalidates_success(self):
        self.stage("integrate")
        self.stage("verify", "--check", sys.executable, "-c", "pass")
        self.stage("verify", "--check", sys.executable, "-c", "raise SystemExit(1)", ok=False)
        self.stage("cleanup", ok=False)

    def test_hidden_local_edit_blocks_removal(self):
        self.call(self.b, "git", "update-index", "--assume-unchanged", "b")
        (self.b / "b").write_text("private change")
        self.finish()
        self.assertEqual((self.b / "b").read_text(), "private change")
