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

    def run_sync(self, command, write=False, validator=lambda root: None, scope="all"):
        with contextlib.redirect_stdout(io.StringIO()):
            sync.synchronize(self.repo, self.root, command, write, validator, scope)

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

    def add_skill(self, relative="skills/example/SKILL.md", raw=b"Original skill\r\n"):
        manifest = json.loads((self.repo / "manifest.json").read_text())
        manifest.setdefault("skills", []).append({"source": relative, "target": relative, "kind": "skill"})
        (self.repo / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        target = self.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return relative

    def test_skill_import_preserves_nested_metadata_and_binary_bytes(self):
        examples = {
            "skills/example/SKILL.md": "中文规则\r\n".encode("utf-8"),
            "skills/example/agents/openai.yaml": b"interface:\r\n  display_name: Example\r\n",
            "skills/example/assets/picture.bin": b"\x00\xff\x80binary",
        }
        for relative, raw in examples.items():
            self.add_skill(relative, raw)
        self.run_sync("pull", scope="skills")
        self.assertFalse((self.repo / "skills").exists())
        self.run_sync("pull", True, scope="skills")
        for relative, raw in examples.items():
            self.assertEqual((self.repo / relative).read_bytes(), raw)
        self.assertFalse((self.repo / "agents").exists())

    def test_skill_scope_leaves_unsynced_prompts_and_their_baselines_untouched(self):
        relative = self.add_skill()
        self.import_prompts()
        original_state = json.loads((self.repo / ".sync-state.json").read_text())
        (self.repo / "agents/primary.md").write_text("Unfinished local prompt", encoding="utf-8")
        (self.repo / relative).write_bytes(b"Updated skill\r\n")
        self.run_sync("apply", True, scope="skills")
        self.assertEqual((self.root / relative).read_bytes(), b"Updated skill\r\n")
        self.assertEqual(yaml.safe_load(self.agent.read_text())["instructions"], "Original prompt")
        state = json.loads((self.repo / ".sync-state.json").read_text())
        self.assertEqual(state["hashes"]["agents/primary.md"], original_state["hashes"]["agents/primary.md"])

    def test_skill_conflict_blocks_all_writes(self):
        relative = self.add_skill()
        self.import_prompts()
        (self.repo / "agents/primary.md").write_text("Pending change", encoding="utf-8")
        (self.repo / relative).write_bytes(b"Local skill edit")
        (self.root / relative).write_bytes(b"Runtime skill edit")
        before = self.agent.read_bytes()
        with self.assertRaises(sync.SyncError):
            self.run_sync("apply", True)
        self.assertEqual(self.agent.read_bytes(), before)
        self.assertEqual((self.root / relative).read_bytes(), b"Runtime skill edit")

    def test_new_skill_file_can_be_applied_and_validation_failure_removes_it(self):
        relative = self.add_skill()
        (self.root / relative).unlink()
        source = self.repo / relative
        source.parent.mkdir(parents=True)
        source.write_bytes(b"New skill\n")
        def fail(root):
            raise sync.SyncError("Invalid skill configuration")
        with self.assertRaises(sync.SyncError):
            self.run_sync("apply", True, fail, scope="skills")
        self.assertFalse((self.root / relative).exists())
        self.assertFalse((self.repo / ".sync-state.json").exists())
        self.run_sync("apply", True, scope="skills")
        self.assertEqual((self.root / relative).read_bytes(), b"New skill\n")

    def test_missing_previously_synced_skill_file_is_not_silently_recreated_or_deleted(self):
        relative = self.add_skill()
        self.import_prompts()
        (self.root / relative).unlink()
        for command in ("apply", "pull"):
            with self.assertRaises(sync.SyncError):
                self.run_sync(command, True, scope="skills")
        self.assertTrue((self.repo / relative).exists())
        self.assertFalse((self.root / relative).exists())

    def test_pull_normalizes_source_comment_without_touching_runtime_or_body_paths(self):
        runtime = self.root / "subagents/test.md"
        comment = r"<!-- Source: Z:\private\local-skills\write-unit-test\SKILL.md | SHA-256: abc123 -->"
        body_path = r"Example business path: Z:\private\input.json"
        original = ("---\nid: subagent-test\n---\n" + comment + "\n" + body_path + "\n").encode()
        runtime.write_bytes(original)
        self.import_prompts()
        local = (self.repo / "subagents/test.md").read_text(encoding="utf-8")
        self.assertIn("<!-- Source: local-skills/write-unit-test/SKILL.md | SHA-256: abc123 -->", local)
        self.assertIn(body_path, local)
        self.assertNotIn(r"Z:\private\local-skills", local)
        self.run_sync("pull", True)
        self.run_sync("apply", True)
        self.assertEqual(runtime.read_bytes(), original)

    def test_source_normalization_preserves_unknown_sources_and_handles_posix_paths(self):
        source = "<!-- Source: /home/example/github-skills/review/SKILL.md | SHA-256: abc123 -->"
        self.assertEqual(sync.normalize_source_annotations(source),
                         "<!-- Source: github-skills/review/SKILL.md | SHA-256: abc123 -->")
        unknown = "<!-- Source: documentation/SKILL.md | SHA-256: abc123 -->"
        self.assertEqual(sync.normalize_source_annotations(unknown), unknown)


class AcpSyncTests(unittest.TestCase):
    run_sync = SyncTests.run_sync

    def setUp(self):
        SyncTests.setUp(self)
        self.entries = [{"source": "acp_agents/antigravity.md", "target": "acp_agents/antigravity.yaml",
                         "kind": "acp_agent", "id": "acp-antigravity"}]
        (self.repo / "manifest.json").write_text(json.dumps({"prompts": self.entries}), encoding="utf-8")
        self.acp = self.root / "acp_agents/antigravity.yaml"
        self.acp.parent.mkdir()
        self.acp.write_text("# Keep command\nkind: acp_agent\nid: acp-antigravity\ncommand: agy\nargs: [acp]\ndefault_options: {model: example}\n", encoding="utf-8")

    def test_acp_optional_instructions_roundtrip_and_field_preservation(self):
        original = self.acp.read_bytes()
        self.run_sync("pull", True)
        prompt = self.repo / "acp_agents/antigravity.md"
        self.assertEqual(prompt.read_text(), "")
        prompt.write_text("中文 ACP 指令\n", encoding="utf-8")
        self.run_sync("apply")
        self.assertEqual(self.acp.read_bytes(), original)
        self.run_sync("apply", True)
        expected = yaml.safe_load(original)
        expected["instructions"] = "中文 ACP 指令\n"
        self.assertEqual(yaml.safe_load(self.acp.read_bytes()), expected)
        self.assertTrue(self.acp.read_bytes().startswith(original))
        self.acp.write_text(self.acp.read_text(encoding="utf-8").replace("中文 ACP 指令", "运行端修改"), encoding="utf-8")
        self.run_sync("pull", True)
        self.assertEqual(prompt.read_text(encoding="utf-8"), "运行端修改\n")

    def test_acp_conflict_and_validation_rollback(self):
        self.run_sync("pull", True)
        prompt = self.repo / "acp_agents/antigravity.md"
        prompt.write_text("new", encoding="utf-8")
        original = self.acp.read_bytes()
        state = (self.repo / ".sync-state.json").read_bytes()
        def fail(root):
            raise sync.SyncError("invalid")
        with self.assertRaises(sync.SyncError):
            self.run_sync("apply", True, fail)
        self.assertEqual(self.acp.read_bytes(), original)
        self.assertEqual((self.repo / ".sync-state.json").read_bytes(), state)
        self.acp.write_text(self.acp.read_text() + "instructions: runtime edit\n")
        with self.assertRaises(sync.SyncError):
            self.run_sync("apply", True)

    def test_acp_wrong_identity_or_kind_rejected(self):
        original = self.acp.read_text()
        for old, new in [("id: acp-antigravity", "id: acp-other"), ("kind: acp_agent", "kind: agent")]:
            self.acp.write_text(original.replace(old, new))
            with self.assertRaises(sync.SyncError):
                self.run_sync("pull", True)


class RepositoryManifestTests(unittest.TestCase):
    def test_repository_manifest_entries_exist_and_are_unique(self):
        repo = Path(__file__).resolve().parent
        manifest = json.loads((repo / "manifest.json").read_text(encoding="utf-8"))
        entries = manifest.get("prompts", []) + manifest.get("skills", [])
        self.assertTrue(entries)
        sources, targets = set(), set()
        for entry in entries:
            source = entry["source"]
            target = entry["target"]
            self.assertNotIn(source, sources)
            self.assertNotIn(target, targets)
            sources.add(source)
            targets.add(target)
            path = sync.inside(repo, source)
            self.assertTrue(path.is_file(), f"Missing manifest source file: {source}")
        self.assertIn("skills/write-client-service-spec/SKILL.md", sources)


if __name__ == "__main__":
    unittest.main()
