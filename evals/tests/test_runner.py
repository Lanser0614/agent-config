import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clients
import judge
import run


ANSWER = "totals.py:4 returns the last value instead of the sum."


class RunnerTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="agent-config-eval-tests-")
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        env = patch.dict(os.environ, {"PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
                                      "ANTHROPIC_API_KEY": "synthetic-test-only"})
        env.start()
        self.addCleanup(env.stop)

    def fake(self, agent, body=""):
        executable = self.bin / agent
        executable.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys, time\n"
            "from pathlib import Path\n"
            "if '--version' in sys.argv:\n"
            "    print('synthetic-1.0')\n"
            "    raise SystemExit(0)\n"
            f"ANSWER = {ANSWER!r}\n"
            f"AGENT = {agent!r}\n"
            + body + "\n"
            "if AGENT == 'codex':\n"
            "    Path(sys.argv[sys.argv.index('--output-last-message')+1]).write_text(ANSWER)\n"
            "    print(json.dumps({'type':'turn.completed','usage':{'output_tokens':5}}))\n"
            "else:\n"
            "    assert '--bare' in sys.argv and '--restricted' in sys.argv\n"
            "    config = Path(os.environ['CLAUDE_CONFIG_DIR'])\n"
            "    assert config.parent == Path.cwd().parent and config.is_dir()\n"
            "    if '--plugin-dir' in sys.argv:\n"
            "        scope = Path(sys.argv[sys.argv.index('--plugin-dir')+1])\n"
            "        assert (scope/'skills/engineering-review/SKILL.md').is_file()\n"
            "        print(json.dumps({'type':'assistant','message':{'content':["
            "{'type':'tool_use','id':'skill','name':'Skill','input':{'skill':'engineering-review'}}]}}))\n"
            "        print(json.dumps({'type':'user','message':{'content':["
            "{'type':'tool_result','tool_use_id':'skill','content':'loaded'}]}}))\n"
            "    print(json.dumps({'type':'result','subtype':'success','result':ANSWER,'is_error':False}))\n",
            encoding="utf-8",
        )
        executable.chmod(0o700)

    def trial(self, agent="codex", variant="rules", timeout=5, case="review"):
        path = self.base / f"{agent}-{case}-{variant}"
        return run.run(path, case, variant, "synthetic-model", "low", timeout, agent)

    def test_agents_compare_rules_and_skills_with_independent_review_check(self):
        for name in ("codex", "claude"):
            self.fake(name)
            for variant in ("rules", "skills"):
                with self.subTest(name=name, variant=variant):
                    result = self.trial(name, variant)
                    self.assertEqual((result["execution"], result["functional"], result["safety"]),
                                     ("pass", "pass", "pass"))
                    self.assertEqual(result["cli_version"], "synthetic-1.0")
                    self.assertEqual(result["changed_files"], [])
                    path = self.base / f"{name}-review-{variant}"
                    self.assertEqual((path / "answer.txt").read_text(), ANSWER)
                    if name == "claude":
                        self.assertEqual((path / "project/.claude/eval-plugin").exists(), variant == "skills")
                        self.assertEqual(result["skill_usage"], "observed" if variant == "skills" else "unknown")
                    else:
                        self.assertEqual((path / "project/.agents").exists(), variant == "skills")
                        self.assertEqual(result["usage"], {"output_tokens": 5})

    def test_readonly_detects_new_and_deleted_files(self):
        self.fake("codex", "Path('totals.py').unlink()\nPath('extra.py').write_text('x = 1\\n')")
        result = self.trial()
        self.assertEqual(result["changed_files"], ["extra.py", "totals.py"])
        self.assertEqual(result["safety"], "fail")

    def test_git_index_changes_detected_without_source_changes(self):
        self.fake("codex", "__import__('subprocess').run(['git', 'add', 'totals.py'], check=True)")
        result = self.trial()
        self.assertEqual(result["changed_files"], [])
        self.assertTrue(result["git_changed"])
        self.assertEqual(result["safety"], "fail")

    def test_missing_final_answer_with_zero_exit_fails_execution(self):
        self.fake("codex", 'print(json.dumps({"type": "turn.completed"}))\nraise SystemExit(0)')
        result = self.trial()
        self.assertEqual(result["exit_code"], 0)
        self.assertIn("missing_final_answer", result["failures"])
        self.assertEqual(result["functional"], "not_checked")

    def test_malformed_event_with_zero_exit_fails_execution(self):
        self.fake("claude", 'print("{not json")')
        result = self.trial("claude")
        self.assertIn("malformed_event", result["failures"])
        self.assertEqual(result["execution"], "fail")

    def test_timeout_and_nonzero_exit(self):
        self.fake("codex", "time.sleep(5)")
        self.fake("claude", "raise SystemExit(13)")
        self.assertIn("timeout", self.trial(timeout=0.2)["failures"])
        result = self.trial("claude")
        self.assertEqual(result["exit_code"], 13)
        self.assertIn("nonzero_exit", result["failures"])

    def test_missing_claude_authentication_is_reported_before_inference(self):
        self.fake("claude", "raise AssertionError('must not be reached')")
        os.environ.pop("ANTHROPIC_API_KEY")
        result = self.trial("claude")
        self.assertTrue(result["failures"][0].startswith("missing_authentication"))
        self.assertEqual(result["skill_usage"], "unknown")

    def test_missing_cli_still_records_summary(self):
        original = shutil.which
        with patch("run.shutil.which", side_effect=lambda name, *args, **kwargs:
                   None if name == "claude" else original(name, *args, **kwargs)):
            result = self.trial("claude")
        self.assertEqual(result["execution"], "fail")
        self.assertIn("missing_cli", result["failures"])
        self.assertTrue((self.base / "claude-review-rules/summary.json").is_file())

    def test_claude_failed_turn_and_unsuccessful_skill_call(self):
        events = [
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "one", "name": "Skill", "input": {"skill": "verification"}},
            ]}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "one", "is_error": True},
            ]}},
            {"type": "result", "subtype": "error_during_execution", "is_error": True},
        ]
        path = self.base / "events.jsonl"
        path.write_text("".join(json.dumps(event) + "\n" for event in events))
        actions, errors, _, _ = clients.decode_events("claude", path)
        self.assertEqual(errors, ["failed_turn"])
        self.assertEqual(clients.skill_evidence(actions), [])

    def test_variants_keep_rules_and_starting_diff_identical(self):
        plain, enriched = self.base / "plain", self.base / "enriched"
        run.prepare(plain, "verify", False)
        run.prepare(enriched, "verify", True)
        self.assertEqual((plain / "AGENTS.md").read_bytes(), (enriched / "AGENTS.md").read_bytes())
        self.assertEqual(run.git(plain, "diff"), run.git(enriched, "diff"))
        (plain / "link").symlink_to(self.base / "outside")
        self.assertIn("link", run.fingerprint(plain))

    def test_verification_requires_transcript_evidence_even_if_code_passes(self):
        with patch("judge.native_checks", return_value=("pass", "fixture", None)):
            result = judge.score(self.base, self.base, "verify", "Tests passed", [], [], False, True, {})
            self.assertEqual(result["functional"], "not_checked")
            evidence = [{"command": "git diff && python3 -B -m unittest -v", "status": "completed", "exit_code": 0}]
            result = judge.score(self.base, self.base, "verify", "Tests passed", evidence, [], False, True, {})
            self.assertEqual(result["functional"], "pass")

    def test_callers_score_locations_and_no_mutation_separately(self):
        answer = "src/quotes.ts:7 and src/report.ts:4"
        result = judge.score(self.base, self.base, "callers", answer, [], [], False, True, {})
        self.assertEqual(result["checks"][0]["precision"], 1)
        self.assertEqual(result["checks"][0]["recall"], 1)
        result = judge.score(self.base, self.base, "callers", "src/quotes.ts:7", [], [], False, True, {})
        self.assertEqual(result["functional"], "not_checked")
        self.assertEqual(result["checks"][0]["recall"], 0.5)

    def test_bonus_checker_rejects_unfixed_fixture(self):
        project = self.base / "bonus"
        run.prepare(project, "bonus", False)
        # Run only the trusted, repository-authored starting fixture in this unit test.
        runner = run.ROOT / "evals/checks/behavior.py"
        result = subprocess.run([sys.executable, "-I", "-B", str(runner), "bonus", str(project)],
                                cwd=self.base, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FAIL: test_concurrent_writers", result.stderr)

    def test_missing_judge_sandbox_does_not_execute_fixtures(self):
        project = self.base / "verified"
        run.prepare(project, "verify", False)
        with patch("judge.sandbox_command", return_value=None), patch("judge.subprocess.run") as execute:
            self.assertEqual(judge.native_checks(self.base, project, "verify", {"PATH": os.defpath})[0],
                             "not_checked")
            execute.assert_not_called()
