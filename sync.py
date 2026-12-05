"""Preview or explicitly synchronize prompts and Skill files with a13n."""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from datetime import datetime

import yaml


class SyncError(Exception):
    pass


class Literal(str):
    pass


class PromptDumper(yaml.SafeDumper):
    pass


PromptDumper.add_representer(
    Literal, lambda dumper, value: dumper.represent_scalar("tag:yaml.org,2002:str", value, style="|")
)


def digest(text):
    return hashlib.sha256(text if isinstance(text, bytes) else text.encode("utf-8")).hexdigest()


def inside(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or path == root.resolve():
        raise SyncError(f"Path escapes root: {relative}")
    return path


def decode(raw):
    return raw.decode("utf-8-sig").replace("\r\n", "\n")


def normalize_source_annotations(text):
    """Keep provenance, without exporting the machine-specific checkout prefix."""
    def replace(match):
        source = match[2].replace("\\", "/")
        relative = re.search(r"(?:^|/)((?:local|github)-skills/.*)$", source)
        return match[1] + relative[1] + match[3] if relative else match[0]

    return re.sub(r"(?m)^(<!-- Source: )(.+?)( \| SHA-256: [0-9a-f]+ -->)$", replace, text)


def read_runtime(path, entry):
    if entry["kind"] == "skill":
        raw = path.read_bytes() if path.exists() else None
        return raw, raw
    raw = path.read_bytes()
    text = decode(raw)
    if entry["kind"] in {"agent", "acp_agent"}:
        data = yaml.safe_load(text)
        if entry["kind"] == "acp_agent" and data.get("kind") != "acp_agent":
            raise SyncError(f"Unexpected ACP resource kind: {path}")
        prompt = data.get("instructions", "") if entry["kind"] == "acp_agent" else data.get("instructions")
        if data.get("id") != entry["id"] or not isinstance(prompt, str):
            raise SyncError(f"Unexpected agent ID or instructions: {path}")
        return raw, prompt
    if entry["kind"] != "subagent":
        raise SyncError(f"Unknown kind: {entry['kind']}")
    check_subagent(text, entry)
    return raw, normalize_source_annotations(text)


def check_subagent(text, entry):
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        raise SyncError("Subagent must have YAML frontmatter")
    metadata = yaml.safe_load(parts[1])
    if not isinstance(metadata, dict) or metadata.get("id") != entry["id"]:
        raise SyncError("Subagent ID must remain unchanged")
    if not parts[2].strip():
        raise SyncError("Subagent prompt cannot be empty")


def render_runtime(raw, prompt, entry):
    if entry["kind"] == "skill":
        return prompt
    if not prompt.strip():
        raise SyncError("Prompt cannot be empty")
    if entry["kind"] == "subagent":
        check_subagent(prompt, entry)
        return prompt.encode("utf-8")
    text = decode(raw)
    before = yaml.safe_load(text)
    nodes = [v for k, v in yaml.compose(text).value if k.value == "instructions"]
    if not nodes and entry["kind"] == "acp_agent":
        # ACP instructions are optional; retain the existing document verbatim.
        text = text.rstrip("\r\n") + "\n" + "instructions: ''\n"
        nodes = [v for k, v in yaml.compose(text).value if k.value == "instructions"]
    if len(nodes) != 1:
        raise SyncError("Expected exactly one instructions field")
    node = nodes[0]
    rendered = yaml.dump({"instructions": Literal(prompt)}, Dumper=PromptDumper,
                         allow_unicode=True, sort_keys=False).removeprefix("instructions: ").removesuffix("...\n")
    # Scalar end marks differ for quoted and block strings. Keep following keys intact.
    tail = text[node.end_mark.index:]
    if tail.startswith("\n"):
        tail = tail[1:]
    result = text[:node.start_mark.index] + rendered + tail
    expected = dict(before, instructions=prompt)
    if yaml.safe_load(result) != expected:
        raise SyncError("YAML update changed fields other than instructions")
    newline = "\r\n" if b"\r\n" in raw else "\n"
    encoded = result.replace("\n", newline).encode("utf-8")
    return (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + encoded


def atomic_write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".prompt-sync-", delete=False) as f:
        temporary = Path(f.name)
        f.write(raw)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def validate_runtime(root):
    result = subprocess.run(
        ["a13n-harness-ui", "--config", str(root / "a13n-harness-ui.yaml"),
         "config", "validate"], check=False
    )
    if result.returncode:
        raise SyncError("a13n configuration validation failed")


def synchronize(repo, root, command, write=False, validator=validate_runtime, scope="all"):
    repo, root = Path(repo).resolve(), Path(root).resolve()
    manifest = json.loads((repo / "manifest.json").read_text(encoding="utf-8"))
    entries = []
    for group in ("prompts", "skills"):
        if scope in ("all", group):
            entries.extend(manifest.get(group, []))
    state_path = repo / ".sync-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if state and (state.get("version") != 1 or state.get("runtime_root") != str(root)):
        raise SyncError("Sync state belongs to another root or version")
    baselines = state.get("hashes", {})
    changes, blocked, final_hashes = [], [], dict(baselines)
    for entry in entries:
        key = entry["source"]
        source = inside(repo, key)
        runtime = inside(root, entry["target"])
        runtime_raw, live = read_runtime(runtime, entry)
        source_raw = source.read_bytes() if source.exists() else None
        local = source_raw
        if source_raw is not None and entry["kind"] != "skill":
            local = decode(source_raw)
        base = baselines.get(key)
        if local == live:
            status = "SYNCED"
        elif base is None:
            status = "NO_BASELINE"
        elif live is not None and digest(live) == base:
            status = "LOCAL_CHANGED"
        elif local is not None and digest(local) == base:
            status = "RUNTIME_CHANGED"
        else:
            status = "CONFLICT"
        print(f"{status:16} {key}")
        if command == "status":
            continue
        applying = command == "apply"
        desired = local if applying else live
        current = live if applying else local
        if desired is None:
            blocked.append(f"{key}: source file is missing; deletions are not propagated automatically")
            continue
        final_hashes[key] = digest(desired)
        if desired == current:
            continue
        try:
            old_text = decode(current) if isinstance(current, bytes) else current or ""
            new_text = decode(desired) if isinstance(desired, bytes) else desired
            print("".join(difflib.unified_diff(
                old_text.splitlines(keepends=True), new_text.splitlines(keepends=True),
                fromfile=f"current/{key}", tofile=f"{command}/{key}")), end="\n")
            if old_text == new_text:
                print("Only encoding or line endings differ.")
        except UnicodeDecodeError:
            print(f"Binary content: {len(current or b'')} -> {len(desired)} bytes; new SHA-256: {digest(desired)}")
        # Never overwrite a destination that changed since the last successful sync.
        safe = ((current is None and (not applying or (entry["kind"] == "skill" and base is None)))
                or (current is not None and base is not None and digest(current) == base))
        if not safe:
            blocked.append(f"{key}: destination changed or baseline is missing; reconcile before writing")
            continue
        if applying:
            output = render_runtime(runtime_raw, desired, entry)
        else:
            output = desired if isinstance(desired, bytes) else desired.encode("utf-8")
        changes.append((runtime if applying else source, runtime_raw if applying else source_raw, output))
    if command == "status":
        return
    if blocked:
        raise SyncError("\n".join(blocked))
    if not write:
        print(f"Preview only: {len(changes)} file(s). Add --write to synchronize.")
        return
    backup = repo / ".backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f") / command
    changed = []
    try:
        # Check every destination before writing the first file.
        for path, old, new in changes:
            actual = path.read_bytes() if path.exists() else None
            if actual != old:
                raise SyncError(f"File changed during preview: {path}")
        for path, old, new in changes:
            if old is not None:
                relative = path.relative_to(root if command == "apply" else repo)
                atomic_write(backup / relative, old)
            atomic_write(path, new)
            changed.append((path, old, new))
            if path.read_bytes() != new:
                raise SyncError(f"Read-back verification failed: {path}")
        if command == "apply" and changes:
            validator(root)
        state_bytes = json.dumps({"version": 1, "runtime_root": str(root), "hashes": final_hashes},
                                 ensure_ascii=False, indent=2).encode("utf-8")
        atomic_write(state_path, state_bytes)
    except Exception:
        for path, old, new in reversed(changed):
            if path.read_bytes() != new:
                print(f"Concurrent edit detected; restore manually from backup: {backup}")
                continue
            if old is None:
                path.unlink()
            else:
                atomic_write(path, old)
        raise
    print(f"Synchronized {len(changes)} file(s); state recorded.")
    if backup.exists():
        print(f"Backup: {backup}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["status", "pull", "apply"])
    parser.add_argument("--write", action="store_true", help="Write changes; default is preview only")
    parser.add_argument("--root", type=Path, default=Path.home() / ".a13n-harness-ui")
    parser.add_argument("--scope", choices=["all", "prompts", "skills"], default="all",
                        help="Select prompts, Skill files, or both (default)")
    args = parser.parse_args()
    try:
        synchronize(Path(__file__).resolve().parent, args.root, args.command, args.write, scope=args.scope)
    except (SyncError, OSError, ValueError, yaml.YAMLError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
