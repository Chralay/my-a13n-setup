import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
import sync


class ConfigTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "runtime"
        self.repo = Path(tmp.name) / "repo"
        source = Path(__file__).resolve().parent
        self.repo.mkdir()
        for name in ("manifest.json", "agents.yaml", "models.yaml"):
            shutil.copy(source / name, self.repo)
        for folder in ("agents", "subagents", "acp_agents"):
            shutil.copytree(source / folder, self.repo / folder)
        agy = self.repo / "agy.exe"
        agy.touch()
        mock = patch("shutil.which", return_value=str(agy))
        mock.start()
        self.addCleanup(mock.stop)

    def run_sync(self, command="apply", write=True, validator=lambda root: None):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            sync.config_sync(self.repo, self.root, command, write, validator)
        return output.getvalue()

    def test_roundtrip(self):
        self.run_sync(write=False)
        self.assertFalse(self.root.exists())
        self.run_sync()
        self.assertIn("0 configuration", self.run_sync())
        self.assertIn("0 configuration", self.run_sync("pull"))
        primary = yaml.safe_load((self.root / "agents/primary.yaml").read_bytes())
        self.assertEqual(primary["model"], "model-astra-medium")
        roots = next(c["configuration"]["roots"] for c in primary["capabilities"]
                     if c["capability"] == "skills")
        self.assertEqual(roots, [(self.root / "skills").as_posix()])
        shutil.copytree(Path(__file__).resolve().parent / "skills", self.repo / "skills")
        with contextlib.redirect_stdout(io.StringIO()):
            sync.synchronize(self.repo, self.root, "apply", True, validator=lambda root: None)
        self.assertTrue((self.root / "skills/write-frontend-spec/SKILL.md").exists())

    def test_validation_rollback(self):
        def fail(root):
            raise sync.SyncError("invalid")
        with self.assertRaisesRegex(sync.SyncError, "invalid"):
            self.run_sync(validator=fail)
        self.assertFalse(any(p.is_file() for p in self.root.rglob("*")))

    def test_conflicts(self):
        self.run_sync()
        path = self.root / "models/codex.yaml"
        data = yaml.safe_load(path.read_bytes())
        for field in ("id", "name"):
            raw = sync.config_yaml(dict(data, **{field: "another"}))
            path.write_bytes(raw)
            with self.assertRaises(sync.SyncError):
                self.run_sync()
            self.assertEqual(raw, path.read_bytes())

    def test_sensitive_fields(self):
        self.run_sync()
        path = self.root / "models/codex.yaml"
        data = yaml.safe_load(path.read_bytes())
        data["authentication"]["token"] = "secret"
        path.write_bytes(sync.config_yaml(data))
        with self.assertRaises(sync.SyncError):
            self.run_sync("pull")
        self.assertNotIn("secret", (self.repo / "models.yaml").read_text(encoding="utf8"))

