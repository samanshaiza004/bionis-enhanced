#!/usr/bin/env python3
"""Bionis Enhanced installer, generator, verifier and uninstaller.

No third-party Python dependencies. Does not read or write game keys, ROMs or
saves. The only game-derived file is the user's own original lib_nx.ini.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = "0100FF500E34A000"
MOD_NAME = "Bionis Enhanced"
PROJECT = "Bionis Enhanced"
VERSION = "0.1.0"

PATCH_SPEC = ROOT / "mods" / "clear-rendering" / "patch.toml"
PRESET = ROOT / "presets" / "reference.toml"
RUNTIME_LOCAL = ROOT / "mods" / "runtime" / "exefs"

BUILD_ID = "92C78BB3DCBBC3F7A3CAF601D7B85F7A36C20907"


class BionisError(RuntimeError):
    pass


def eprint(*args: object) -> None:
    print(*args, file=sys.stderr)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace", newline="")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def load_toml(path: Path) -> dict[str, Any]:
    with path.open("rb") as f:
        return tomllib.load(f)


def default_eden_dir() -> Path:
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "eden"
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / "eden"
    return Path.home() / ".local" / "share" / "eden"


def resolve_eden_dir(value: str | None) -> Path:
    path = Path(value).expanduser() if value else default_eden_dir()
    if not path.is_dir():
        raise BionisError(f"Eden user directory not found: {path}")
    return path.resolve()


def game_load_dir(eden_dir: Path) -> Path:
    return eden_dir / "load" / TITLE_ID


def mod_dir(eden_dir: Path) -> Path:
    return game_load_dir(eden_dir) / MOD_NAME


def custom_config(eden_dir: Path) -> Path:
    return eden_dir / "config" / "custom" / f"{TITLE_ID}.ini"


def manifest_path(eden_dir: Path) -> Path:
    return mod_dir(eden_dir) / ".bionis-install.json"


def find_source_ini(eden_dir: Path, explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise BionisError(f"Source INI not found: {path}")
        return path.resolve()
    candidates = [
        game_load_dir(eden_dir) / "Clear Rendering" / "backup" / "lib_nx.ini.original",
        game_load_dir(eden_dir) / MOD_NAME / "backup" / "lib_nx.ini.original",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise BionisError(
        "No original lib_nx.ini supplied. Extract romfs/monolib/shader/lib_nx.ini "
        "from your own game dump and pass --source-ini."
    )


def apply_replacements(source: str, spec: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    text = source
    applied: list[dict[str, str]] = []
    for entry in spec.get("replace", []):
        key = entry["key"]
        old = entry["old"]
        new = entry["new"]
        count = text.count(old)
        if count != 1:
            raise BionisError(
                f"Replacement for {key!r} expected exactly one match, found {count}. "
                "The source INI is not the expected v1.1.2 original."
            )
        text = text.replace(old, new)
        applied.append({"key": key, "old": old, "new": new})
    return text, applied


def find_section(lines: list[str], section: str) -> tuple[int, int] | None:
    target = f"[{section.strip().lower()}]"
    start = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if start is not None:
                return start, i
            if stripped.lower() == target:
                start = i
    if start is not None:
        return start, len(lines)
    return None


def set_override(text: str, section: str, key: str, value: str) -> str:
    """Set key\\use_global=false and key=value in a section, idempotently."""
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    bounds = find_section(lines, section)
    if bounds is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(f"[{section}]")
        bounds = (len(lines) - 1, len(lines))
    start, end = bounds
    prefix_key = f"{key}\\use_global"
    filtered: list[str] = []
    for line in lines[start + 1 : end]:
        stripped = line.strip()
        lhs = stripped.split("=", 1)[0].strip() if "=" in stripped else stripped
        if lhs == key or lhs == prefix_key:
            continue
        filtered.append(line)
    filtered.extend([f"{prefix_key}=false", f"{key}={value}"])
    lines = lines[: start + 1] + filtered + lines[end:]
    return newline.join(lines).rstrip("\r\n") + newline


def install_overrides(text: str, preset: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    values: list[dict[str, str]] = []
    for section_name, section_key in (("Renderer", "renderer"), ("System", "system")):
        section = preset.get("eden", {}).get(section_key, {})
        for key, value in section.items():
            text = set_override(text, section_name, str(key), str(value))
            values.append({"section": section_name, "key": str(key), "value": str(value)})
    return text, values


def scan_conflicts(eden_dir: Path) -> list[str]:
    load = game_load_dir(eden_dir)
    conflicts: list[str] = []
    if not load.is_dir():
        return conflicts
    for child in sorted(load.iterdir()):
        if child.name == MOD_NAME or not child.is_dir():
            continue
        if (child / "exefs" / "subsdk9").exists() or (child / "exefs" / "main.npdm").exists():
            conflicts.append(f"runtime exefs mod: {child}")
        if (child / "romfs" / "monolib" / "shader" / "lib_nx.ini").exists():
            conflicts.append(f"overlapping lib_nx.ini mod: {child}")
        for patch in child.rglob("*.pchtxt"):
            conflicts.append(f"static patch: {patch}")
    return conflicts


def backup_config(eden_dir: Path, target: Path) -> dict[str, Any]:
    source = custom_config(eden_dir)
    existed = source.is_file()
    if not existed:
        target.mkdir(parents=True, exist_ok=True)
        return {"path": str(source), "backup_path": None, "existed": False, "original_sha256": None}
    target.mkdir(parents=True, exist_ok=True)
    backup = target / f"custom-{TITLE_ID}.ini"
    if not backup.exists():
        shutil.copy2(source, backup)
    return {
        "path": str(source),
        "backup_path": str(backup),
        "existed": True,
        "original_sha256": sha256_file(backup),
    }


def backup_existing_mod(eden_dir: Path, target: Path) -> str | None:
    existing = mod_dir(eden_dir)
    if not existing.exists():
        return None
    destination = target / "existing-mod"
    if destination.exists():
        return str(destination)
    shutil.copytree(existing, destination)
    return str(destination)


def load_manifest(eden_dir: Path) -> dict[str, Any] | None:
    path = manifest_path(eden_dir)
    if not path.is_file():
        return None
    return json.loads(read_text(path))


def save_manifest(eden_dir: Path, manifest: dict[str, Any]) -> None:
    write_text(manifest_path(eden_dir), json.dumps(manifest, indent=2) + "\n")


def cmd_generate(args: argparse.Namespace) -> int:
    source = Path(args.source_ini).expanduser()
    if not source.is_file():
        raise BionisError(f"Source INI not found: {source}")
    spec = load_toml(PATCH_SPEC)
    text, applied = apply_replacements(read_text(source), spec)
    output = Path(args.output).expanduser()
    if output.exists() and not args.force:
        raise BionisError(f"Output exists; use --force to overwrite: {output}")
    write_text(output, text)
    print(f"Generated {output}")
    for item in applied:
        print(f"  {item['key']}: {item['old']} -> {item['new']}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    load = game_load_dir(eden_dir)
    target_mod = mod_dir(eden_dir)
    source_ini = find_source_ini(eden_dir, args.source_ini)
    spec = load_toml(PATCH_SPEC)
    preset = load_toml(PRESET)

    if not args.skip_runtime:
        runtime = Path(args.runtime_dir).expanduser() if args.runtime_dir else RUNTIME_LOCAL
        if not (runtime / "main.npdm").is_file() or not (runtime / "subsdk9").is_file():
            raise BionisError(
                f"Runtime directory must contain main.npdm and subsdk9: {runtime}. "
                "Build it with mods/runtime/BUILD.md or use --skip-runtime."
            )
        runtime = runtime.resolve()
    else:
        runtime = None

    generated, applied = apply_replacements(read_text(source_ini), spec)

    current_manifest = load_manifest(eden_dir)
    conflicts = scan_conflicts(eden_dir)
    if conflicts and not args.force:
        raise BionisError(
            "Conflicting mods detected:\n  " + "\n  ".join(conflicts) +
            "\nRemove them or use --force."
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_root = (
        Path(args.backup_dir).expanduser().resolve()
        if args.backup_dir
        else eden_dir / "backups" / "bionis-enhanced" / stamp
    )
    if current_manifest and current_manifest.get("backup_root"):
        backup_root = Path(current_manifest["backup_root"])

    actions = [
        f"Source INI: {source_ini}",
        f"Generate: {target_mod / 'romfs' / 'monolib' / 'shader' / 'lib_nx.ini'}",
        f"Runtime: {runtime if runtime else 'skipped'}",
        f"Per-game settings: {custom_config(eden_dir)}",
        f"Backup: {backup_root}",
    ]
    if conflicts:
        actions.append("Conflicts forced: " + "; ".join(conflicts))

    print("Bionis Enhanced install plan")
    for action in actions:
        print("  " + action)
    for item in applied:
        print(f"    {item['key']}: {item['old']} -> {item['new']}")
    if args.dry_run:
        print("Dry run: no files changed.")
        return 0

    if not current_manifest:
        backup_root.mkdir(parents=True, exist_ok=True)
        config_backup = backup_config(eden_dir, backup_root)
        existing_backup = backup_existing_mod(eden_dir, backup_root)
    else:
        config_backup = current_manifest.get("config", {})
        existing_backup = current_manifest.get("existing_mod_backup")

    target_mod.mkdir(parents=True, exist_ok=True)
    ini_path = target_mod / "romfs" / "monolib" / "shader" / "lib_nx.ini"
    write_text(ini_path, generated)

    runtime_info: dict[str, Any] = {"installed": False}
    if runtime:
        exefs = target_mod / "exefs"
        exefs.mkdir(parents=True, exist_ok=True)
        for name in ("main.npdm", "subsdk9"):
            shutil.copy2(runtime / name, exefs / name)
        runtime_info = {
            "installed": True,
            "source": str(runtime),
            "main_npdm_sha256": sha256_file(exefs / "main.npdm"),
            "subsdk9_sha256": sha256_file(exefs / "subsdk9"),
        }

    config_path = custom_config(eden_dir)
    config_text = read_text(config_path) if config_path.is_file() else ""
    config_text, settings = install_overrides(config_text, preset)
    write_text(config_path, config_text)

    manifest = {
        "project": PROJECT,
        "version": VERSION,
        "installed_at": stamp,
        "eden_dir": str(eden_dir),
        "mod_dir": str(target_mod),
        "title_id": TITLE_ID,
        "game": preset.get("game", {}),
        "settings": settings,
        "backup_root": str(backup_root),
        "existing_mod_backup": existing_backup,
        "clear_rendering": {
            "source_ini": str(source_ini),
            "output_sha256": sha256_file(ini_path),
        },
        "runtime": runtime_info,
        "config": {
            **config_backup,
            "installed_sha256": sha256_file(config_path),
        },
        "managed_files": [
            str(ini_path.relative_to(eden_dir)),
            str(config_path.relative_to(eden_dir)),
        ],
    }
    if runtime:
        manifest["managed_files"].extend([
            str((target_mod / "exefs" / "main.npdm").relative_to(eden_dir)),
            str((target_mod / "exefs" / "subsdk9").relative_to(eden_dir)),
        ])
    save_manifest(eden_dir, manifest)
    print(f"Installed {PROJECT} {VERSION}")
    print(f"Manifest: {manifest_path(eden_dir)}")
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    manifest = load_manifest(eden_dir)
    target_mod = mod_dir(eden_dir)
    if manifest is None:
        if not target_mod.exists():
            print("Bionis Enhanced is not installed.")
            return 0
        if not args.force:
            raise BionisError(
                f"No manifest found at {manifest_path(eden_dir)}. Use --force to remove {target_mod} only."
            )
        shutil.rmtree(target_mod)
        print(f"Removed {target_mod} (no manifest; config left unchanged).")
        return 0

    config = manifest.get("config", {})
    config_path = Path(config.get("path", custom_config(eden_dir)))
    installed_sha = config.get("installed_sha256")
    current_sha = sha256_file(config_path) if config_path.is_file() else None
    backup_path = Path(config["backup_path"]) if config.get("backup_path") else None

    shutil.rmtree(target_mod, ignore_errors=True)
    print(f"Removed {target_mod}")

    if config.get("existed") and backup_path and backup_path.is_file():
        if installed_sha == current_sha:
            shutil.copy2(backup_path, config_path)
            print(f"Restored per-game config from {backup_path}")
        else:
            print("Per-game config changed since install; left in place.")
            print(f"Manual restore backup: {backup_path}")
    elif not config.get("existed"):
        if installed_sha == current_sha and config_path.is_file():
            config_path.unlink()
            print(f"Removed generated per-game config: {config_path}")
        else:
            print("Per-game config changed since install; left in place.")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    log_path = Path(args.log).expanduser() if args.log else eden_dir / "log" / "eden_log.txt"
    manifest = load_manifest(eden_dir)
    checks: list[tuple[str, bool]] = []

    checks.append(("manifest present", manifest is not None))
    if manifest:
        ini_path = mod_dir(eden_dir) / "romfs" / "monolib" / "shader" / "lib_nx.ini"
        checks.append(("Clear Rendering INI present", ini_path.is_file()))
        if ini_path.is_file() and manifest.get("clear_rendering", {}).get("output_sha256"):
            checks.append(("Clear Rendering hash matches", sha256_file(ini_path) == manifest["clear_rendering"]["output_sha256"]))
        runtime = manifest.get("runtime", {})
        if runtime.get("installed"):
            for name in ("main.npdm", "subsdk9"):
                p = mod_dir(eden_dir) / "exefs" / name
                checks.append((f"runtime {name} present", p.is_file()))
                expected = runtime.get(f"{name.replace('.', '_')}_sha256")
                if p.is_file() and expected:
                    checks.append((f"runtime {name} hash matches", sha256_file(p) == expected))
        config_path = Path(manifest.get("config", {}).get("path", custom_config(eden_dir)))
        config_text = read_text(config_path) if config_path.is_file() else ""
        for setting in manifest.get("settings", []):
            needle = f"{setting['key']}={setting['value']}"
            checks.append((f"setting {setting['section']}.{setting['key']}", needle in config_text))

    checks.append(("conflict-free load directory", not scan_conflicts(eden_dir)))
    checks.append(("Eden log exists", log_path.is_file()))
    if log_path.is_file():
        log = read_text(log_path)
        checks.extend([
            ("update ExeFS applied", "ExeFS: Update" in log and "applied successfully" in log),
            ("v1.1.2 main Build ID", f"build_id={BUILD_ID}, name=main" in log),
            ("GetMeasuredDelta hook installed", "Installed GetMeasuredDelta hook" in log),
            ("SetVSync hook installed", "Installed SetVSync hook" in log),
            ("no fatal ARM exception", "Cannot execute instruction at unmapped address" not in log),
            ("no fail-safe refusal", "Timing hooks not installed" not in log),
        ])

    failed = False
    for name, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + name)
        failed = failed or not ok
    if failed:
        print("\nVerification failed. See docs/compatibility.md.")
        return 1
    print("\nVerification passed. This is a boot/hook check, not a full campaign claim.")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    manifest = load_manifest(eden_dir)
    if manifest is None:
        print("Bionis Enhanced is not installed.")
        return 0
    print(json.dumps(manifest, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bionis Enhanced tools")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate the Clear Rendering lib_nx.ini")
    gen.add_argument("--source-ini", required=True)
    gen.add_argument("--output", required=True)
    gen.add_argument("--force", action="store_true")
    gen.set_defaults(func=cmd_generate)

    install = sub.add_parser("install", help="Install Bionis Enhanced into Eden")
    install.add_argument("--eden-dir", default=None)
    install.add_argument("--source-ini", default=None)
    install.add_argument("--runtime-dir", default=None)
    install.add_argument("--skip-runtime", action="store_true")
    install.add_argument("--backup-dir", default=None)
    install.add_argument("--dry-run", action="store_true")
    install.add_argument("--force", action="store_true")
    install.set_defaults(func=cmd_install)

    uninstall = sub.add_parser("uninstall", help="Remove Bionis Enhanced")
    uninstall.add_argument("--eden-dir", default=None)
    uninstall.add_argument("--force", action="store_true")
    uninstall.set_defaults(func=cmd_uninstall)

    verify = sub.add_parser("verify", help="Verify install and Eden log")
    verify.add_argument("--eden-dir", default=None)
    verify.add_argument("--log", default=None)
    verify.set_defaults(func=cmd_verify)

    status = sub.add_parser("status", help="Print install manifest")
    status.add_argument("--eden-dir", default=None)
    status.set_defaults(func=cmd_status)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BionisError as exc:
        eprint(f"error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
