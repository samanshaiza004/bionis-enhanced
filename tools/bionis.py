#!/usr/bin/env python3
"""Bionis Enhanced installer, generator, verifier, migration and uninstaller.

Standard library only. Does not read or write game keys, ROMs or saves. The
only game-derived file is the user's own original lib_nx.ini.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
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
BASE_V0_BUILD_ID = "2E071B4562D6656BA316306D9401698DA5E68DE7"
LEGACY_MODS = ("Clear Rendering", "XCDE QoL Patch")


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
    """Read UTF-8 with line endings preserved, on Python 3.11+."""
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return f.read()
    except UnicodeDecodeError as exc:
        raise BionisError(f"Refusing to modify non-UTF-8 file: {path}") from exc


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(text)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    try:
        with tmp.open("w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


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


def is_eden_running() -> bool:
    if os.name == "nt":
        for image in ("eden.exe", "eden-cli.exe"):
            try:
                out = subprocess.run(
                    ["tasklist", "/FI", f"IMAGENAME eq {image}", "/FO", "CSV", "/NH"],
                    capture_output=True, text=True, timeout=10,
                ).stdout
            except (OSError, subprocess.SubprocessError):
                continue
            if image.lower() in out.lower():
                return True
        return False
    for name in ("eden", "eden-cli"):
        try:
            result = subprocess.run(["pgrep", "-x", name], capture_output=True)
        except OSError:
            continue
        if result.returncode == 0:
            return True
    return False


def require_eden_closed() -> None:
    if is_eden_running():
        raise BionisError("Eden is running. Close Eden completely before changing mods.")


def find_source_ini(eden_dir: Path, explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise BionisError(f"Source INI not found: {path}")
        return path.resolve()
    candidates = [
        game_load_dir(eden_dir) / "Clear Rendering" / "backup" / "lib_nx.ini.original",
        mod_dir(eden_dir) / "backup" / "lib_nx.ini.original",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    manifest = load_manifest(eden_dir)
    if manifest:
        source = manifest.get("clear_rendering", {}).get("source_ini")
        if source and Path(source).is_file():
            return Path(source).resolve()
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
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    bounds = find_section(lines, section)
    if bounds is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(f"[{section}]")
        bounds = (len(lines) - 1, len(lines))
    start, end = bounds
    global_key = f"{key}\\use_global"
    default_key = f"{key}\\default"
    filtered: list[str] = []
    for line in lines[start + 1 : end]:
        stripped = line.strip()
        lhs = stripped.split("=", 1)[0].strip() if "=" in stripped else stripped
        if lhs in (key, global_key, default_key):
            continue
        filtered.append(line)
    filtered.extend([f"{global_key}=false", f"{default_key}=false", f"{key}={value}"])
    lines = lines[: start + 1] + filtered + lines[end:]
    return newline.join(lines).rstrip("\r\n") + newline


def remove_override(text: str, section: str, key: str) -> str:
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    bounds = find_section(lines, section)
    if bounds is None:
        return text
    start, end = bounds
    keys = {key, f"{key}\\use_global", f"{key}\\default"}
    filtered = []
    for line in lines[start + 1 : end]:
        stripped = line.strip()
        lhs = stripped.split("=", 1)[0].strip() if "=" in stripped else stripped
        if lhs in keys:
            continue
        filtered.append(line)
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


def parse_ini(text: str) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    section: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith(";"):
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped[1:-1].strip()
            result.setdefault(section, {})
            continue
        if section is not None and "=" in stripped:
            key, value = stripped.split("=", 1)
            result[section][key.strip()] = value.strip()
    return result


def conflicts(eden_dir: Path, ignore_names: tuple[str, ...] = ()) -> list[str]:
    load = game_load_dir(eden_dir)
    found: list[str] = []
    if not load.is_dir():
        return found
    for child in sorted(load.iterdir()):
        if child.name == MOD_NAME or child.name in ignore_names or not child.is_dir():
            continue
        if (child / "exefs" / "subsdk9").exists() or (child / "exefs" / "main.npdm").exists():
            found.append(f"runtime exefs mod: {child}")
        if (child / "romfs" / "monolib" / "shader" / "lib_nx.ini").exists():
            found.append(f"overlapping lib_nx.ini mod: {child}")
        for patch in child.rglob("*.pchtxt"):
            found.append(f"static patch: {patch}")
    return found


def load_manifest(eden_dir: Path) -> dict[str, Any] | None:
    path = manifest_path(eden_dir)
    if not path.is_file():
        return None
    return json.loads(read_text(path))


def save_manifest(eden_dir: Path, manifest: dict[str, Any]) -> None:
    atomic_write_text(manifest_path(eden_dir), json.dumps(manifest, indent=2) + "\n")


def backup_config(eden_dir: Path, target: Path) -> dict[str, Any]:
    source = custom_config(eden_dir)
    if not source.is_file():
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


def manifest_for(relative_path: Path, root: Path) -> str:
    return str(relative_path.relative_to(root))


def stage_install(
    eden_dir: Path,
    source_ini: Path,
    runtime: Path | None,
    preset: dict[str, Any],
    spec: dict[str, Any],
    backup_root: Path,
    legacy_backups: list[dict[str, str]] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    staging = Path(tempfile.mkdtemp(prefix=".bionis-staging-", dir=eden_dir))
    staged_mod = staging / "mod"
    generated, applied = apply_replacements(read_text(source_ini), spec)
    ini_path = staged_mod / "romfs" / "monolib" / "shader" / "lib_nx.ini"
    write_text(ini_path, generated)

    runtime_info: dict[str, Any] = {"installed": False}
    if runtime:
        exefs = staged_mod / "exefs"
        exefs.mkdir(parents=True, exist_ok=True)
        for name in ("main.npdm", "subsdk9"):
            shutil.copy2(runtime / name, exefs / name)
        runtime_info = {
            "installed": True,
            "source": str(runtime),
            "main_npdm_sha256": sha256_file(exefs / "main.npdm"),
            "subsdk9_sha256": sha256_file(exefs / "subsdk9"),
        }

    previous = load_manifest(eden_dir)
    if previous:
        config_backup = previous.get("config", {})
        existing_backup = previous.get("existing_mod_backup")
    elif dry_run:
        source_config = custom_config(eden_dir)
        config_backup = {
            "path": str(source_config),
            "backup_path": None,
            "existed": source_config.is_file(),
            "original_sha256": sha256_file(source_config) if source_config.is_file() else None,
        }
        existing_backup = None
    else:
        config_backup = backup_config(eden_dir, backup_root)
        existing_backup = None
        target = mod_dir(eden_dir)
        if target.exists():
            backup_root.mkdir(parents=True, exist_ok=True)
            existing = backup_root / "existing-mod"
            if not existing.exists():
                shutil.copytree(target, existing)
                existing_backup = str(existing)

    config_path = custom_config(eden_dir)
    config_existed = config_path.is_file()
    pre_config = staging / "pre-config.ini"
    if config_existed:
        shutil.copy2(config_path, pre_config)
    config_text = read_text(config_path) if config_existed else ""
    config_text, settings = install_overrides(config_text, preset)
    if previous:
        new_keys = {(item["section"], item["key"]) for item in settings}
        for old in previous.get("settings", []):
            if (old.get("section"), old.get("key")) not in new_keys:
                config_text = remove_override(
                    config_text, old.get("section", ""), old.get("key", "")
                )
    config_stage = staging / "config.ini"
    write_text(config_stage, config_text)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest = {
        "project": PROJECT,
        "version": VERSION,
        "installed_at": stamp,
        "eden_dir": str(eden_dir),
        "mod_dir": str(mod_dir(eden_dir)),
        "title_id": TITLE_ID,
        "game": preset.get("game", {}),
        "settings": settings,
        "backup_root": str(backup_root),
        "existing_mod_backup": existing_backup,
        "legacy_backups": legacy_backups or (previous.get("legacy_backups", []) if previous else []),
        "clear_rendering": {
            "source_ini": str(source_ini),
            "output_sha256": sha256_file(ini_path),
        },
        "runtime": runtime_info,
        "config": {
            **config_backup,
            "installed_sha256": sha256_text(config_text),
        },
        "managed_files": [
            manifest_for(mod_dir(eden_dir) / "romfs" / "monolib" / "shader" / "lib_nx.ini", eden_dir),
            manifest_for(config_path, eden_dir),
        ],
    }
    if runtime:
        manifest["managed_files"].extend([
            manifest_for(mod_dir(eden_dir) / "exefs" / "main.npdm", eden_dir),
            manifest_for(mod_dir(eden_dir) / "exefs" / "subsdk9", eden_dir),
        ])
    manifest["managed_files"].append(
        str((mod_dir(eden_dir) / ".bionis-install.json").relative_to(eden_dir))
    )
    write_text(staged_mod / ".bionis-install.json", json.dumps(manifest, indent=2) + "\n")
    return {
        "staging": staging,
        "staged_mod": staged_mod,
        "config_stage": config_stage,
        "pre_config": pre_config,
        "pre_config_existed": config_existed,
        "manifest": manifest,
        "applied": applied,
        "had_manifest": previous is not None,
    }


def rollback_commit(eden_dir: Path, plan: dict[str, Any], old_mod: Path | None) -> None:
    target = mod_dir(eden_dir)
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    if old_mod and old_mod.exists():
        shutil.move(str(old_mod), str(target))
    config_path = Path(plan["manifest"].get("config", {}).get("path", custom_config(eden_dir)))
    if plan.get("pre_config_existed") and plan.get("pre_config", Path()).is_file():
        shutil.copy2(plan["pre_config"], config_path)
    elif not plan.get("pre_config_existed") and config_path.exists():
        config_path.unlink()
    shutil.rmtree(plan["staging"], ignore_errors=True)


def commit_plan(eden_dir: Path, plan: dict[str, Any]) -> None:
    target = mod_dir(eden_dir)
    old_mod = plan["staging"] / "previous-mod"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if target.exists():
            shutil.move(str(target), str(old_mod))
        shutil.move(str(plan["staged_mod"]), str(target))
        atomic_write_text(Path(plan["manifest"]["config"]["path"]), read_text(plan["config_stage"]))
    except Exception as exc:
        rollback_commit(eden_dir, plan, old_mod)
        raise BionisError(f"Installation failed and was rolled back: {exc}") from exc
    if old_mod.exists():
        if plan["had_manifest"]:
            shutil.rmtree(old_mod, ignore_errors=True)
        else:
            existing = Path(plan["manifest"]["backup_root"]) / "existing-mod"
            if existing.exists():
                shutil.rmtree(old_mod, ignore_errors=True)
            else:
                shutil.move(str(old_mod), str(existing))
    shutil.rmtree(plan["staging"], ignore_errors=True)


def print_install_plan(plan: dict[str, Any], runtime: Path | None) -> None:
    print("Bionis Enhanced install plan")
    print(f"  Mod: {plan['manifest']['mod_dir']}")
    print(f"  Runtime: {runtime if runtime else 'skipped'}")
    print(f"  Settings: {plan['manifest']['config']['path']}")
    print(f"  Backup: {plan['manifest']['backup_root']}")
    for item in plan["applied"]:
        print(f"    {item['key']}: {item['old']} -> {item['new']}")


def cmd_generate(args: argparse.Namespace) -> int:
    source = Path(args.source_ini).expanduser()
    if not source.is_file():
        raise BionisError(f"Source INI not found: {source}")
    spec = load_toml(PATCH_SPEC)
    text, applied = apply_replacements(read_text(source), spec)
    output = Path(args.output).expanduser()
    if output.exists() and not args.force:
        raise BionisError(f"Output exists; use --force to overwrite: {output}")
    atomic_write_text(output, text)
    print(f"Generated {output}")
    for item in applied:
        print(f"  {item['key']}: {item['old']} -> {item['new']}")
    return 0


def cmd_install(args: argparse.Namespace, allow_conflicts: bool = False,
                legacy_backups: list[dict[str, str]] | None = None) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    require_eden_closed()
    source_ini = find_source_ini(eden_dir, args.source_ini)
    spec = load_toml(PATCH_SPEC)
    preset = load_toml(PRESET)

    if args.skip_runtime:
        runtime = None
    else:
        runtime = Path(args.runtime_dir).expanduser() if args.runtime_dir else RUNTIME_LOCAL
        if not (runtime / "main.npdm").is_file() or not (runtime / "subsdk9").is_file():
            raise BionisError(
                f"Runtime directory must contain main.npdm and subsdk9: {runtime}. "
                "Build it with mods/runtime/BUILD.md or use --skip-runtime."
            )
        runtime = runtime.resolve()

    found = conflicts(eden_dir)
    if found and not allow_conflicts:
        raise BionisError(
            "Conflicting mods detected:\n  " + "\n  ".join(found) +
            "\nRemove them, or use the migrate command for the known legacy mods."
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_root = (
        Path(args.backup_dir).expanduser().resolve()
        if args.backup_dir
        else eden_dir / "backups" / "bionis-enhanced" / stamp
    )
    previous = load_manifest(eden_dir)
    if previous and previous.get("backup_root"):
        backup_root = Path(previous["backup_root"])

    plan = stage_install(
        eden_dir, source_ini, runtime, preset, spec, backup_root,
        legacy_backups, dry_run=args.dry_run,
    )
    print_install_plan(plan, runtime)
    if args.dry_run:
        shutil.rmtree(plan["staging"], ignore_errors=True)
        print("Dry run: no files changed.")
        return 0
    commit_plan(eden_dir, plan)
    print(f"Installed {PROJECT} {VERSION}")
    print(f"Manifest: {manifest_path(eden_dir)}")
    return 0


def cmd_migrate(args: argparse.Namespace) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    require_eden_closed()
    load = game_load_dir(eden_dir)
    legacy = [load / name for name in LEGACY_MODS if (load / name).is_dir()]
    source_ini = find_source_ini(eden_dir, args.source_ini)
    runtime_arg = args.runtime_dir
    if not runtime_arg and not args.skip_runtime:
        candidate = load / "XCDE QoL Patch" / "exefs"
        if (candidate / "main.npdm").is_file() and (candidate / "subsdk9").is_file():
            runtime_arg = str(candidate)
    found = conflicts(eden_dir, ignore_names=LEGACY_MODS)
    if found:
        raise BionisError(
            "Non-legacy conflicts detected:\n  " + "\n  ".join(found) +
            "\nResolve these manually before migrating."
        )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    migration_root = (
        Path(args.backup_dir).expanduser().resolve()
        if args.backup_dir
        else eden_dir / "backups" / "bionis-enhanced" / f"migration-{stamp}"
    )
    print("Bionis Enhanced migration plan")
    for item in legacy:
        print(f"  Move legacy mod: {item} -> {migration_root / 'legacy' / item.name}")
    print(f"  Install from: {source_ini}")
    print(f"  Runtime: {runtime_arg or 'skipped'}")
    print(f"  Migration backup: {migration_root}")
    if args.dry_run:
        print("Dry run: no files changed.")
        return 0

    migration_root.mkdir(parents=True, exist_ok=True)
    migration_source = source_ini
    if source_ini.is_relative_to(load):
        migration_source = migration_root / "source-lib_nx.ini"
        shutil.copy2(source_ini, migration_source)
    migration_runtime = runtime_arg
    if runtime_arg:
        runtime_path = Path(runtime_arg)
        if runtime_path.is_relative_to(load):
            migration_runtime_path = migration_root / "runtime"
            migration_runtime_path.mkdir(parents=True, exist_ok=True)
            for name in ("main.npdm", "subsdk9"):
                shutil.copy2(runtime_path / name, migration_runtime_path / name)
            migration_runtime = str(migration_runtime_path)

    moved: list[tuple[Path, Path]] = []
    try:
        for item in legacy:
            destination = migration_root / "legacy" / item.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(item), str(destination))
            moved.append((item, destination))
        install_args = argparse.Namespace(
            eden_dir=str(eden_dir), source_ini=str(migration_source),
            runtime_dir=migration_runtime, skip_runtime=args.skip_runtime,
            backup_dir=str(migration_root), dry_run=False,
        )
        legacy_backups = [{"name": src.name, "backup_path": str(dst)} for src, dst in moved]
        cmd_install(install_args, allow_conflicts=False, legacy_backups=legacy_backups)
    except Exception:
        target = mod_dir(eden_dir)
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        for src, dst in moved:
            if dst.exists() and not src.exists():
                src.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst), str(src))
        raise
    print("Migration completed.")
    return 0


def cmd_uninstall(args: argparse.Namespace) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    require_eden_closed()
    manifest = load_manifest(eden_dir)
    target = mod_dir(eden_dir)
    if manifest is None:
        if not target.exists():
            print("Bionis Enhanced is not installed.")
            return 0
        raise BionisError(f"No manifest found at {manifest_path(eden_dir)}; refusing to delete {target}.")
    config = manifest.get("config", {})
    config_path = Path(config.get("path", custom_config(eden_dir)))
    installed_sha = config.get("installed_sha256")
    current_sha = sha256_file(config_path) if config_path.is_file() else None
    backup_path = Path(config["backup_path"]) if config.get("backup_path") else None

    for rel in manifest.get("managed_files", []):
        path = eden_dir / rel
        if path.is_file() and path.resolve() != config_path.resolve():
            path.unlink()
    for directory in sorted((p for p in target.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass
    if target.exists():
        try:
            target.rmdir()
        except OSError:
            print(f"Warning: leftover unmanaged files remain in {target}")
    else:
        print(f"Removed managed files from {target}")

    if config.get("existed") and backup_path and backup_path.is_file():
        if installed_sha == current_sha:
            shutil.copy2(backup_path, config_path)
            print(f"Restored per-game config from {backup_path}")
        else:
            print("Per-game config changed since install; left in place.")
            print(f"Manual restore backup: {backup_path}")
    elif not config.get("existed") and installed_sha == current_sha and config_path.is_file():
        config_path.unlink()
        print(f"Removed generated per-game config: {config_path}")

    existing = manifest.get("existing_mod_backup")
    if existing and Path(existing).is_dir() and not target.exists():
        shutil.move(existing, target)
        print(f"Restored previous mod folder from {existing}")

    if not target.exists():
        for legacy in manifest.get("legacy_backups", []):
            destination = game_load_dir(eden_dir) / legacy["name"]
            if Path(legacy["backup_path"]).is_dir() and not destination.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(legacy["backup_path"], destination)
                print(f"Restored legacy mod: {destination}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    eden_dir = resolve_eden_dir(args.eden_dir)
    log_path = Path(args.log).expanduser() if args.log else eden_dir / "log" / "eden_log.txt"
    manifest = load_manifest(eden_dir)
    checks: list[tuple[str, bool]] = []
    base_program_seen = False
    checks.append(("manifest present", manifest is not None))
    if manifest:
        target = mod_dir(eden_dir)
        ini_path = target / "romfs" / "monolib" / "shader" / "lib_nx.ini"
        checks.append(("Clear Rendering INI present", ini_path.is_file()))
        if ini_path.is_file():
            checks.append(("Clear Rendering hash matches", sha256_file(ini_path) == manifest["clear_rendering"]["output_sha256"]))
        runtime = manifest.get("runtime", {})
        if runtime.get("installed"):
            for name, key in (("main.npdm", "main_npdm_sha256"), ("subsdk9", "subsdk9_sha256")):
                p = target / "exefs" / name
                checks.append((f"runtime {name} present", p.is_file()))
                if p.is_file():
                    checks.append((f"runtime {name} hash matches", sha256_file(p) == runtime.get(key)))
        config_path = Path(manifest["config"]["path"])
        parsed = parse_ini(read_text(config_path)) if config_path.is_file() else {}
        for setting in manifest.get("settings", []):
            section = parsed.get(setting["section"], {})
            key = setting["key"]
            checks.append((
                f"setting {setting['section']}.{key}",
                section.get(key) == setting["value"] and
                section.get(f"{key}\\use_global") == "false",
            ))
        checks.append(("no active conflicts", not conflicts(eden_dir)))

    checks.append(("Eden log exists", log_path.is_file()))
    if log_path.is_file():
        lines = read_text(log_path).splitlines()
        boot_index = None
        for i, line in enumerate(lines):
            if "Booting game:" in line and TITLE_ID in line:
                boot_index = i
        checks.append(("recent boot entry for game", boot_index is not None))
        patch_index = None
        if boot_index is not None:
            for i in range(boot_index, -1, -1):
                if "PatchExeFS: Patching ExeFS" in lines[i]:
                    patch_index = i
                    break
        checks.append(("recent ExeFS patch entry", patch_index is not None))
        recent = "\n".join(lines[patch_index:]) if patch_index is not None else ""
        base_program_seen = f"build_id={BASE_V0_BUILD_ID}, name=main" in recent
        checks.extend([
            ("update ExeFS applied", "ExeFS: Update" in recent and "applied successfully" in recent),
            ("v1.1.2 main Build ID", f"build_id={BUILD_ID}, name=main" in recent),
            ("no fatal ARM exception", "Cannot execute instruction at unmapped address" not in recent),
        ])
        if manifest and manifest.get("runtime", {}).get("installed"):
            checks.extend([
                ("effective runtime config logged", "Runtime config:" in recent),
                ("dynamic 30-60 runtime config", "minFps=30.0 maxFps=60.0" in recent),
                ("GetMeasuredDelta hook installed", "Installed GetMeasuredDelta hook" in recent),
                ("SetVSync hook installed", "Installed SetVSync hook" in recent),
                ("no fail-safe refusal", "Timing hooks not installed" not in recent),
            ])

    failed = False
    for name, ok in checks:
        print(("PASS  " if ok else "FAIL  ") + name)
        failed = failed or not ok
    if failed:
        if base_program_seen:
            print(
                "\nDiagnostic: Eden loaded the base v0 main image, so the update "
                "ExeFS is not active. Possible causes include an update/Add-on "
                "being disabled, a missing update installation, or a mis-encoded "
                "title-key entry. This check does not assume a single cause."
            )
        print("Verification failed. See docs/compatibility.md.")
        return 1
    scope = "runtime-enabled" if manifest and manifest.get("runtime", {}).get("installed") else "rendering-only"
    print(f"\nVerification passed ({scope}). Not a full campaign claim.")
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
    install.set_defaults(func=cmd_install)

    migrate = sub.add_parser("migrate", help="Move legacy mods aside and install")
    migrate.add_argument("--eden-dir", default=None)
    migrate.add_argument("--source-ini", default=None)
    migrate.add_argument("--runtime-dir", default=None)
    migrate.add_argument("--skip-runtime", action="store_true")
    migrate.add_argument("--backup-dir", default=None)
    migrate.add_argument("--dry-run", action="store_true")
    migrate.set_defaults(func=cmd_migrate)

    uninstall = sub.add_parser("uninstall", help="Remove Bionis Enhanced managed files")
    uninstall.add_argument("--eden-dir", default=None)
    uninstall.set_defaults(func=cmd_uninstall)

    verify = sub.add_parser("verify", help="Verify install and recent Eden log")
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
