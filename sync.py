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


def config_yaml(data):
    return yaml.dump(data, Dumper=PromptDumper, allow_unicode=True, sort_keys=False).encode()


def portable_config(data):
    """Fail closed on unsupported settings instead of copying arbitrary provider data."""
    kind = data["kind"]
    fields = {
        "model": "route authentication settings model_configuration model_characteristics",
        "agent": "model capabilities harness_plugins mcp_servers subagents description tool_search",
        "acp_agent": "preset command args default_options",
    }
    allowed = set(("schema_version kind id name " + fields[kind]).split())
    nested = set("""kind openai_reasoning_effort openai_service_tier openai_transport thinking
        openai_reasoning_summary openai_store openai_reasoning_mode capabilities context_window_tokens
        proactive_context_management_threshold compact_threshold capability configuration files_enabled
        shell_enabled roots scrape search backends agent markdown enabled mode model thought_level""".split())

    def check(value, keys):
        if isinstance(value, dict):
            if value.keys() - keys:
                raise SyncError("Unsupported configuration fields; review before exporting")
            for item in value.values():
                check(item, nested)
        elif isinstance(value, list):
            for item in value:
                check(item, nested)
        elif isinstance(value, str) and re.search(
                r"[/\\]|sk-|bearer\s|[\r\n]|[A-Za-z0-9_-]{48,}", value, re.I):
            raise SyncError("Potential local path or credential in configuration")

    check(data, allowed)
    if kind == "model" and (data["authentication"] != {"kind": "codex_subscription"}
                            or data.get("model_configuration")
                            or not re.fullmatch(r"openai-codex:[\w.-]+", data["route"])):
        raise SyncError("Only Codex subscription routes are supported")
    if kind == "agent" and (data.get("mcp_servers") or data.get("harness_plugins")):
        raise SyncError("External integrations require manual review")
    if kind == "acp_agent" and (data["command"], data["args"]) != ("agy", ["acp"]):
        raise SyncError("Unexpected ACP command")


def config_sync(repo, root, command, write, validator=validate_runtime):
    root = root.resolve()
    entries = json.loads((repo / "manifest.json").read_bytes())["prompts"]
    targets = {e["target"]: e for e in entries}
    files = ("models.yaml", "agents.yaml")
    old = {f: (repo / f).read_bytes() if (repo / f).exists() else None for f in files}
    groups = {f: {} for f in files}
    changes = []
    if command == "pull":
        paths = sorted(inside(root, "models").glob("*.yaml"))
        for path in paths + [inside(root, t) for t in targets]:
            key = path.relative_to(root).as_posix()
            entry = targets.get(key)
            if entry:
                read_runtime(path, entry)
                if entry["kind"] == "subagent":
                    continue
            data = yaml.safe_load(inside(root, key).read_bytes())
            if entry:
                data.pop("instructions", None)
            if data["kind"] == "acp_agent":
                if Path(data["command"]).name.lower() not in ("agy", "agy.exe"):
                    raise SyncError("Unexpected ACP executable")
                data["command"] = "agy"
            for cap in data.get("capabilities", []):
                if cap["capability"] == "skills":
                    if cap["configuration"]["roots"] != [(root / "skills").as_posix()]:
                        raise SyncError("Custom skill roots require manual review")
                    cap["configuration"]["roots"] = ["$SKILLS"]
            groups["agents.yaml" if entry else "models.yaml"][key] = data
    else:
        groups = {f: yaml.safe_load((repo / f).read_bytes()) for f in files}

    models, agents = groups.values()
    if not models or set(agents) != {k for k, e in targets.items() if e["kind"] != "subagent"}:
        raise SyncError("Incomplete model or agent inventory")
    ids, names = {}, {}
    for key, data in [*models.items(), *agents.items()]:
        if key in models:
            if not re.fullmatch(r"models/[\w.-]+\.yaml", key) or data["kind"] != "model":
                raise SyncError("Invalid model target")
        elif (data["id"], data["kind"]) != (targets[key]["id"], targets[key]["kind"]):
            raise SyncError(f"Manifest mismatch: {key}")
        portable_config(data)
        name = (data["kind"], data["name"])
        if data["id"] in ids or name in names:
            raise SyncError(f"Duplicate ID or name: {key}")
        ids[data["id"]] = names[name] = key
    for data in agents.values():
        if data["kind"] == "agent" and ids.get(data["model"]) not in models:
            raise SyncError(f"Missing model for {data['id']}")
        for ref in data.get("subagents", []):
            target = next((e for e in entries if e["id"] == ref.get("agent", ref.get("markdown"))), None)
            if not target or target["kind"] != ("agent" if "agent" in ref else "subagent"):
                raise SyncError("Unknown child agent")

    if command == "pull":
        for f, group in groups.items():
            if old[f]:
                for key, previous in yaml.safe_load(old[f]).items():
                    if key not in group or group[key]["id"] != previous["id"]:
                        raise SyncError(f"Refusing removal or ID change: {key}")
            new = config_yaml(group)
            if old[f] != new:
                changes.append((repo / f, old[f], new))
    else:
        for folder in ("models", "agents", "acp_agents", "subagents"):
            for path in inside(root, folder).glob("*.md" if folder == "subagents" else "*.yaml"):
                key = path.relative_to(root).as_posix()
                raw = decode(inside(root, key).read_bytes())
                item = yaml.safe_load(raw.split("---", 2)[1] if folder == "subagents" else raw)
                if folder == "subagents":
                    for t, e in targets.items():
                        if e["kind"] == "subagent":
                            meta = yaml.safe_load(decode(inside(repo, e["source"]).read_bytes()).split("---", 2)[1])
                            if key != t and (item["id"] == e["id"] or item["name"] == meta["name"]):
                                raise SyncError(f"Subagent conflict: {key}")
                elif any(t and t != key for t in (ids.get(item["id"]), names.get((item["kind"], item["name"])))):
                    raise SyncError(f"ID or name conflict: {key}")
        for key in [*models, *targets]:
            path = inside(root, key)
            if key in targets:
                entry = targets[key]
                prompt = decode(inside(repo, entry["source"]).read_bytes())
                if entry["kind"] == "subagent":
                    check_subagent(prompt, entry)
                    if path.exists():
                        if read_runtime(path, entry)[1] != prompt:
                            raise SyncError(f"Subagent differs: {key}")
                    else:
                        changes.append((path, None, prompt.encode()))
                    continue
                data = agents[key]
                for cap in data.get("capabilities", []):
                    if cap["capability"] == "skills":
                        cap["configuration"]["roots"] = [(root / "skills").as_posix()]
                if data["kind"] == "acp_agent":
                    import shutil
                    agy = shutil.which("agy") or Path.home() / "AppData/Local/agy/bin/agy.exe"
                    if path.exists():
                        existing = yaml.safe_load(path.read_bytes())["command"]
                        if Path(existing).name.lower() in ("agy", "agy.exe") and Path(existing).is_file():
                            agy = existing
                    if not Path(agy).is_file():
                        raise SyncError("Install agy before restoring Antigravity")
                    data["command"] = str(agy)
                data["instructions"] = Literal(prompt)
            else:
                data = models[key]
            if path.exists():
                current = yaml.safe_load(path.read_bytes())
                diff = sorted(k for k in current.keys() | data.keys()
                              if k not in current or k not in data or current[k] != data[k])
                if diff:
                    raise SyncError(f"Conflict: {key} ({', '.join(diff)})")
            else:
                changes.append((path, None, config_yaml(data)))

    for path, before, new in changes:
        print("UPDATE" if before else "CREATE", path.name)
    print(f"{len(changes)} configuration change(s)")
    if not write or command == "status" or not changes:
        return
    done = []
    try:
        for path, before, new in changes:
            if before is None:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(new)
            else:
                if path.read_bytes() != before:
                    raise SyncError(f"Concurrent edit: {path}")
                atomic_write(path, new)
            done.append((path, before, new))
            if path.read_bytes() != new:
                raise SyncError(f"Readback failed: {path}")
        if command == "apply":
            validator(root)
    except Exception:
        for path, before, new in reversed(done):
            if path.exists() and path.read_bytes() == new:
                if before is None:
                    path.unlink()
                else:
                    atomic_write(path, before)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["status", "pull", "apply"])
    parser.add_argument("--write", action="store_true", help="Write changes; default is preview only")
    parser.add_argument("--root", type=Path, default=Path.home() / ".a13n-harness-ui")
    parser.add_argument("--scope", choices=["all", "prompts", "skills", "config"], default="all",
                        help="all (default) includes prompts and skills only; config is opt-in")
    args = parser.parse_args()
    try:
        if args.scope == "config":
            return config_sync(Path(__file__).resolve().parent, args.root, args.command, args.write)
        synchronize(Path(__file__).resolve().parent, args.root, args.command, args.write, scope=args.scope)
    except (KeyError, TypeError, IndexError, SyncError, OSError, ValueError, yaml.YAMLError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
