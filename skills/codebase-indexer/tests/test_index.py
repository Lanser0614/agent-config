import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "scripts/agent-index"


class IndexTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="agent index tests ")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.cache = self.base / "cache"
        self.project = self.repository("first/same name")
        self.env = dict(os.environ, AGENT_INDEX_CACHE_ROOT=str(self.cache), AGENT_INDEX_EXCLUDE="")

    def repository(self, name):
        project = self.base / name
        project.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "--template=", str(project)], check=True)
        return project

    def cli(self, command, *arguments, project=None, check=True):
        invocation = [CLI, command]
        if command != "doctor":
            invocation += ["--project", project or self.project]
        return subprocess.run(invocation + list(arguments), env=self.env, check=check,
                              capture_output=True, text=True)

    def get(self, command, *arguments, **kwargs):
        return json.loads(self.cli(command, *arguments, **kwargs).stdout)

    def source(self, path, content):
        target = self.project / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(content)

    def pointer(self, project=None):
        key = hashlib.sha256(os.fsencode((project or self.project).resolve())).hexdigest()
        return self.cache / "projects" / key

    def test_symbols_methods_types_dependencies_and_calls(self):
        self.source("support.py", "def calculate(amount: int) -> int:\n    return amount\n")
        self.source("delivery.py", """from support import calculate

class CourierSalaryUseCase:
    def total(self, amount: int) -> int:
        return calculate(amount)
""")
        self.get("build")
        self.assertEqual(self.get("find", "CourierSalaryUseCase")[0]["kind"], "class")
        method, = self.get("find", "total")
        self.assertEqual((method["kind"], method["returns"], method["parameters"][1]),
                         ("method", "int", {"name": "amount", "type": "int"}))
        self.assertEqual(self.get("dependencies"), [
            {"file": "delivery.py", "import": "support", "candidates": ["support.py"]}
        ])
        edge, = self.get("callees", "total")
        self.assertEqual(edge["name"], "calculate")
        self.assertEqual(self.get("callers", "calculate"), [edge])
        self.assertIn("support.py:1:calculate", edge["candidates"])

    def test_incremental_edit_delete_and_source_immutability(self):
        self.source("a.py", "def first(): pass\n")
        self.source("b.py", "def stable(): pass\n")

        def snapshot():
            return {str(p.relative_to(self.project)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in self.project.rglob("*") if p.is_file()}

        before = snapshot()
        self.assertEqual(self.get("update")["parsed"], 2)
        self.assertEqual(snapshot(), before)
        self.assertEqual(self.cli("status").stdout.strip(), "current")
        self.source("a.py", "def second(): pass\n")
        self.assertEqual(self.cli("status").stdout.strip(), "stale")
        self.assertEqual(self.get("update"), dict(files=2, parsed=1, reused=1, errors=0))
        self.assertEqual(self.get("find", "first"), [])
        self.assertEqual(self.get("find", "second")[0]["name"], "second")
        (self.project / "a.py").unlink()
        self.assertEqual(self.get("update")["files"], 1)
        self.assertEqual(self.get("find", "second"), [])

    def test_excludes_secrets_ignored_generated_and_symlinks(self):
        self.source(".gitignore", "ignored.py\n")
        for path in (".env.py", "credentials.py", "ignored.py", "generated/a.py",
                     "vendor/a.py", "internal/a.py"):
            self.source(path, "def do_not_index(): pass\n")
        self.source("generated_marker.py", "# @generated\ndef generated_marker(): pass\n")
        self.source("embedded.py", 'password = "synthetic-value"\ndef embedded(): pass\n')
        self.source("main.py", 'def allowed(value: str = "synthetic-value") -> str: pass\n')
        outside = self.base / "outside.py"
        outside.write_text("def escaped(): pass\n")
        (self.project / "link.py").symlink_to(outside)
        (self.project / "directory").symlink_to(self.base, target_is_directory=True)
        subprocess.run(["git", "-C", str(self.project), "add", "-f", "ignored.py", "link.py"], check=True)
        self.assertEqual(self.get("build", "--exclude", "internal/*")["files"], 1)
        manifest = (self.pointer() / "ast_manifest.json").read_text()
        self.assertEqual(set(json.loads(manifest)), {"main.py"})
        self.assertNotIn("synthetic-value", manifest)

    def test_project_isolation_and_clear(self):
        other = self.repository("second/same name")
        self.source("a.py", "def first(): pass\n")
        (other / "a.py").write_text("def second(): pass\n")
        self.get("build")
        self.get("build", project=other)
        self.assertNotEqual(self.pointer(), self.pointer(other))
        self.assertEqual(self.get("find", "first", project=other), [])
        self.cli("clear")
        self.assertFalse(self.pointer().exists())
        self.assertEqual(self.get("find", "second", project=other)[0]["name"], "second")
        self.assertEqual(self.cache.stat().st_mode & 0o777, 0o700)
        self.assertEqual((self.pointer(other) / "metadata.json").stat().st_mode & 0o777, 0o600)

    def test_corrupt_cache_and_schema_recovery(self):
        self.source("a.py", "def first(): pass\n")
        self.get("build")
        (self.pointer() / "ast_manifest.json").write_text("{")
        self.assertEqual(self.cli("status").stdout.strip(), "stale or corrupt")
        self.assertNotEqual(self.cli("find", "first", check=False).returncode, 0)
        self.assertEqual(self.get("update")["parsed"], 1)
        meta = self.pointer() / "metadata.json"
        metadata = json.loads(meta.read_text())
        metadata["schema"] -= 1
        meta.write_text(json.dumps(metadata))
        self.assertEqual(self.get("update")["parsed"], 1)
        metadata = json.loads(meta.read_text())
        metadata["parsers"]["python-ast"] = "different"
        meta.write_text(json.dumps(metadata))
        self.assertEqual(self.get("update")["parsed"], 1)
        self.assertEqual(self.cli("status").stdout.strip(), "current")

    def test_concurrent_updates_publish_one_snapshot(self):
        self.source("a.py", "def first(): pass\n")
        processes = [subprocess.Popen([CLI, "update", "--project", self.project],
                                      env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                     for _ in range(4)]
        for process in processes:
            _, errors = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 0, errors.decode())
        self.assertEqual(self.cli("status").stdout.strip(), "current")
        self.assertEqual(len(list(self.cache.joinpath("projects").iterdir())), 3)

    def test_rejects_cache_inside_project_and_public_cache(self):
        self.env["AGENT_INDEX_CACHE_ROOT"] = str(self.project / "forbidden")
        self.assertNotEqual(self.cli("build", check=False).returncode, 0)
        self.assertFalse((self.project / "forbidden").exists())
        self.env["AGENT_INDEX_CACHE_ROOT"] = str(self.cache)
        self.cache.mkdir()
        self.cache.chmod(0o755)
        self.assertNotEqual(self.cli("build", check=False).returncode, 0)

    def test_tree_sitter_adapters(self):
        installed = self.get("doctor")["available_extensions"]
        cases = {
            ".php": "<?php namespace Demo; class Service { public function run(int $n): int { return $n; } }",
            ".java": "package demo; class Service { int run(int n) { return n; } }",
            ".kt": "package demo\nclass Service { fun run(n: Int): Int { return n } }",
            ".ts": "class Service { run(n: number): number { return n; } }",
        }
        for extension, body in cases.items():
            with self.subTest(extension=extension):
                if extension not in installed:
                    self.skipTest(f"optional parser for {extension} unavailable")
                filename = "Service" + extension
                self.source(filename, body)
                self.assertEqual(self.get("update")["errors"], 0)
                where = {symbol["name"]: symbol for symbol in self.get("find", "Service")
                         if symbol["file"] == filename}
                self.assertEqual(where["Service"]["kind"], "class")
                self.assertEqual(where["run"]["kind"], "method")
                parameters, = where["run"]["parameters"]
                self.assertIn(parameters["name"], {"n", "$n"})
                self.assertTrue(parameters["type"])
                self.assertTrue(where["run"]["returns"])


if __name__ == "__main__":
    unittest.main()
