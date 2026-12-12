import io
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
import aggregate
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

    def test_reference_paths_are_separate_from_skill_reads(self):
        actions = [
            {"status": "completed", "command": "cat skills/data-store-engineering/references/redis.md"},
            {"status": "completed", "tool": "Read", "input": {"file_path": "references/relational.md"}},
            {"status": "completed", "command": "cat references/missing.md", "exit_code": 1},
            {"status": "completed", "command": "cat skills/testing/SKILL.md"},
        ]
        self.assertEqual(clients.skill_evidence(actions), ["testing"])
        self.assertEqual(clients.skill_evidence(actions, references=True),
                         ["data-store-engineering/references/redis.md", "references/relational.md"])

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

    def test_repeat_alternates_variant_order_and_writes_report(self):
        self.fake("claude")
        directory = self.base / "repeated"
        directory.mkdir()
        order = []
        original = run.run

        def record(trial, *args, **kwargs):
            order.append(trial.name)
            return original(trial, *args, **kwargs)

        with patch("run.tempfile.mkdtemp", return_value=str(directory)), patch("run.run", side_effect=record), \
                patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(run.main(["review", "--agent", "claude", "--model", "synthetic-model",
                                       "--repeat", "2"]), 0)
        self.assertEqual(order, ["rules-1", "skills-1", "skills-2", "rules-2"])
        rows = {row["variant"]: row for row in json.loads((directory / "report.json").read_text())}
        self.assertEqual((rows["rules"]["runs"], rows["rules"]["functional_pass"], rows["rules"]["skill_observed"]),
                         (2, 2, 0))
        self.assertEqual((rows["skills"]["runs"], rows["skills"]["skill_observed"]), (2, 2))
        self.assertIn("| claude | synthetic-model | review | skills | 2 |", output.getvalue())

    def test_aggregate_counts_outcomes_and_medians(self):
        base = {"agent": "codex", "model": "m", "effort": "low", "case": "kafka", "variant": "skills",
                "execution": "pass", "safety": "pass", "skill_usage": "observed"}
        trials = [dict(base, functional="pass", seconds=10.0, usage={"output_tokens": 100}),
                  dict(base, functional="fail", seconds=30.0, usage=None),
                  dict(base, functional="not_checked", seconds=20.0, usage={"output_tokens": 300},
                       execution="fail", skill_usage="not_observed")]
        directory = self.base / "loaded" / "t1"
        directory.mkdir(parents=True)
        (directory / "summary.json").write_text(json.dumps(trials[0]))
        self.assertEqual(aggregate.load([self.base / "loaded"]), [trials[0]])
        [row] = aggregate.aggregate(trials)
        self.assertEqual((row["runs"], row["execution_pass"], row["functional_pass"], row["functional_fail"],
                          row["functional_not_checked"], row["skill_observed"]), (3, 2, 1, 1, 1, 2))
        self.assertEqual((row["median_seconds"], row["median_output_tokens"]), (20.0, 200.0))

    def test_env_file_loads_missing_variables_without_overriding_shell(self):
        env_file = self.base / ".env"
        env_file.write_text("# comment\nexport AGENT_EVAL_ONE='first'\nAGENT_EVAL_TWO=\"second\"\n"
                            "ANTHROPIC_API_KEY=from-file\nAGENT_EVAL_EMPTY=\nnot a variable\n1BAD=x\n")
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "from-shell"}):
            os.environ.pop("AGENT_EVAL_ONE", None)
            os.environ.pop("AGENT_EVAL_TWO", None)
            self.assertEqual(run.load_env_file(env_file), ["AGENT_EVAL_ONE", "AGENT_EVAL_TWO"])
            self.assertEqual((os.environ["AGENT_EVAL_ONE"], os.environ["AGENT_EVAL_TWO"],
                              os.environ["ANTHROPIC_API_KEY"]), ("first", "second", "from-shell"))
            self.assertNotIn("AGENT_EVAL_EMPTY", os.environ)
        self.assertEqual(run.load_env_file(self.base / "missing.env"), [])

    def test_failed_claude_startup_reports_cli_reason(self):
        self.fake("claude", "if '--version' not in sys.argv:\n"
                            "    print(json.dumps({'type':'result','subtype':'error_during_execution','is_error':True,"
                            "'startup_failure_reason':'sandbox_required_unavailable',"
                            "'errors':['Sandbox required but unavailable: socat not installed']}))\n"
                            "    print('Refusing to start without a working sandbox', file=sys.stderr)\n"
                            "    raise SystemExit(1)\n")
        result = self.trial("claude")
        self.assertIn("sandbox_unavailable", result["failures"])
        self.assertEqual(result["failure_details"], [
            "startup_failure_reason: sandbox_required_unavailable",
            "Sandbox required but unavailable: socat not installed",
            "Refusing to start without a working sandbox"])

    def test_api_error_reports_status_and_billing(self):
        self.fake("claude", "if '--version' not in sys.argv:\n"
                            "    print(json.dumps({'type':'result','subtype':'success','is_error':True,"
                            "'api_error_status':400,'api_error_type':'invalid_request_error',"
                            "'result':'Credit balance is too low'}))\n"
                            "    raise SystemExit(1)\n")
        result = self.trial("claude")
        self.assertIn("billing_credit_low", result["failures"])
        self.assertEqual(result["failure_details"][:2],
                         ["api_error: 400 invalid_request_error", "Credit balance is too low"])
