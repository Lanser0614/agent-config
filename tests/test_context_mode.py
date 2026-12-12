import importlib.util
import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/context-mode.py"


class ContextMode(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        env = patch.dict(os.environ, {"HOME": tmp.name, "CONTEXT_AGENTS": "claude,opencode"}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        spec = importlib.util.spec_from_file_location("context", SCRIPT)
        self.cm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.cm)
        node = patch.object(self.cm.subprocess, "check_output", side_effect=lambda cmd, **kw:
                            "/bin/node" if cmd[-1] == "process.execPath" else "24.15.0")
        node.start()
        self.addCleanup(node.stop)
        probe = patch.object(self.cm, "probe")
        probe.start()
        self.addCleanup(probe.stop)

    def prepare(self):
        pkg = self.cm.STATE / "packages" / self.cm.VERSION / "node_modules/context-mode"
        self.cm.write(pkg / "package.json", {"version": self.cm.VERSION})
        (pkg / "server.mjs").touch()

    def test_dry_run(self):
        self.cm.run("install", True)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_repeat_and_scoped_removal(self):
        self.prepare()
        file = self.cm.CONFIG["claude"]
        original = {"other": 42, "mcpServers": {"existing": {"command": "other"}}}
        self.cm.write(file, original)
        for action in ("install", "install", "doctor", "update"):
            self.cm.run(action, False)
        self.assertEqual(len(list((self.cm.STATE / "backups").glob("*/*"))), 1)
        os.environ["CONTEXT_AGENTS"] = "claude"
        self.cm.run("uninstall", False)
        self.assertEqual(self.cm.read(file), original)
        self.assertTrue(self.cm.current("opencode")["enabled"])

    def test_foreign_entry_blocks_all(self):
        self.prepare()
        self.cm.write(self.cm.CONFIG["opencode"], {"mcp": {"context-mode": {"enabled": False}}})
        with self.assertRaises(ValueError):
            self.cm.run("install", False)
        self.assertIsNone(self.cm.current("claude"))

    def test_edited_registration_survives(self):
        self.prepare()
        self.cm.run("install", False)
        path = self.cm.CONFIG["claude"]
        data = self.cm.read(path)
        data["mcpServers"]["context-mode"]["command"] = "custom"
        self.cm.write(path, data)
        with self.assertRaises(ValueError):
            self.cm.run("uninstall", False)
        self.assertEqual(self.cm.read(path), data)
