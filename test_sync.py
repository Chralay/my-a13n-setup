import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import yaml
import sync


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name) / "repo"
        self.root = Path(self.temporary.name) / "runtime"
        self.repo.mkdir()
        (self.root / "agents").mkdir(parents=True)
        (self.root / "subagents").mkdir()
        self.entries = [
            {"source": "agents/primary.md", "target": "agents/primary.yaml", "kind": "agent", "id": "agent-primary"},
            {"source": "subagents/test.md", "target": "subagents/test.md", "kind": "subagent", "id": "subagent-test"},
        ]
        (self.repo / "manifest.json").write_text(json.dumps({"prompts": self.entries}), encoding="utf-8")
        self.agent = self.root / "agents/primary.yaml"
        self.agent.write_bytes(b"# Keep this comment\r\nid: agent-primary\r\nmodel: original\r\ninstructions: 'Original prompt'\r\ncapabilities: []\r\n")
        (self.root / "subagents/test.md").write_text(
            "---\nid: subagent-test\ninstruction: Old header\n---\n# Original body\n", encoding="utf-8")

    def run_sync(self, command, write=False, validator=lambda root: None):
        with contextlib.redirect_stdout(io.StringIO()):
            sync.synchronize(self.repo, self.root, command, write, validator)

    def import_prompts(self):
        self.run_sync("pull", True)

    def test_initial_import_and_preview_never_write_runtime(self):
        original = self.agent.read_bytes()
        self.run_sync("pull")
        self.assertFalse((self.repo / "agents").exists())
        self.assertFalse((self.repo / ".sync-state.json").exists())
        self.import_prompts()
        self.assertEqual((self.repo / "agents/primary.md").read_text(), "Original prompt")
        self.assertEqual(self.agent.read_bytes(), original)
        self.run_sync("apply")
        self.assertEqual(self.agent.read_bytes(), original)

    def test_apply_preserves_current_non_prompt_settings_and_backups(self):
        self.import_prompts()
        self.agent.write_bytes(self.agent.read_bytes().replace(b"model: original", b"model: changed-in-ui"))
        before = self.agent.read_bytes()
        prompt = "中文规则：don't invent behavior.\n\n- 保留 # 注释\n"
        (self.repo / "agents/primary.md").write_text(prompt, encoding="utf-8")
        calls = []
        self.run_sync("apply", True, lambda root: calls.append(root))
        updated = yaml.safe_load(self.agent.read_text(encoding="utf-8"))
        self.assertEqual(updated["instructions"], prompt)
        self.assertEqual(updated["model"], "changed-in-ui")
        self.assertTrue(self.agent.read_bytes().startswith(b"# Keep this comment\r\n"))
        self.assertEqual(calls, [self.root.resolve()])
        saved = list((self.repo / ".backups").glob("*/apply/agents/primary.yaml"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_bytes(), before)

    def test_conflict_prevents_all_writes_and_keeps_state(self):
        self.import_prompts()
        state = (self.repo / ".sync-state.json").read_bytes()
        (self.repo / "agents/primary.md").write_text("Local edit", encoding="utf-8")
        self.agent.write_bytes(self.agent.read_bytes().replace(b"Original prompt", b"Runtime edit"))
        (self.repo / "subagents/test.md").write_text(
            "---\nid: subagent-test\ninstruction: Changed\n---\nNew body\n", encoding="utf-8")
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        for command in ("apply", "pull"):
            with self.assertRaises(sync.SyncError):
                self.run_sync(command, True)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.assertEqual(state, (self.repo / ".sync-state.json").read_bytes())

    def test_validator_failure_rolls_back_every_file(self):
        self.import_prompts()
        originals = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        state = (self.repo / ".sync-state.json").read_bytes()
        (self.repo / "agents/primary.md").write_text("Changed", encoding="utf-8")
        sub = self.repo / "subagents/test.md"
        sub.write_text(sub.read_text().replace("Old header", "New header"), encoding="utf-8")
        def fail(root):
            raise sync.SyncError("Invalid configuration")
        with self.assertRaises(sync.SyncError):
            self.run_sync("apply", True, fail)
        self.assertEqual(originals, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.assertEqual(state, (self.repo / ".sync-state.json").read_bytes())

    def test_pull_runtime_edit_and_reject_overwriting_local_edit(self):
        self.import_prompts()
        self.agent.write_bytes(self.agent.read_bytes().replace(b"Original prompt", b"Runtime edit"))
        self.run_sync("pull", True)
        self.assertEqual((self.repo / "agents/primary.md").read_text(), "Runtime edit")
        (self.repo / "agents/primary.md").write_text("Unsynced local edit", encoding="utf-8")
        with self.assertRaises(sync.SyncError):
            self.run_sync("pull", True)

    def test_no_baseline_refuses_to_overwrite_existing_different_prompt(self):
        (self.repo / "agents").mkdir()
        (self.repo / "agents/primary.md").write_text("Existing source", encoding="utf-8")
        for command in ("apply", "pull"):
            with self.assertRaises(sync.SyncError):
                self.run_sync(command, True)
        self.assertFalse((self.repo / ".sync-state.json").exists())

    def test_subagent_id_is_stable_but_instruction_is_managed(self):
        self.import_prompts()
        local = self.repo / "subagents/test.md"
        original = local.read_text()
        local.write_text(original.replace("Old header", "New header"), encoding="utf-8")
        self.run_sync("apply", True)
        self.assertIn("New header", (self.root / "subagents/test.md").read_text())
        local.write_text(original.replace("subagent-test", "wrong-role"), encoding="utf-8")
        with self.assertRaises(sync.SyncError):
            self.run_sync("apply", True)

    def test_yaml_scalar_forms_and_newlines_round_trip(self):
        for scalar in ("'old'\n", "|-\n  old\n", "|\n  old\n", '"old"\n'):
            for prompt in ("中文规则", "line\n", "line\n\n", "\nintro\n\nparagraph\n"):
                with self.subTest(scalar=scalar, prompt=prompt):
                    raw = ("id: agent-primary\ninstructions: " + scalar + "model: unchanged\n").encode()
                    updated = sync.render_runtime(raw, prompt, self.entries[0])
                    self.assertEqual(yaml.safe_load(updated),
                                     {"id": "agent-primary", "instructions": prompt, "model": "unchanged"})


if __name__ == "__main__":
    unittest.main()
