#!/usr/bin/env python3
"""Package source-only Bionis Enhanced release artifacts.

By default no compiled runtime is included. Pass --runtime-artifact only after
the GPLv2/Apache-2.0 licensing path has been cleared.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "dist" / "release-v0.1.0"
BUILD = ROOT / ".build" / "runtime"
RUNTIME = ROOT / "dist" / "runtime-0.1.0"

SKIP_PARTS = {".git", ".build", "dist", "__pycache__", ".venv", "backups"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def include(path: Path) -> bool:
    return not any(part in SKIP_PARTS for part in path.parts) and path.suffix not in SKIP_SUFFIXES


def add_tree(zf: zipfile.ZipFile, source: Path, arc_root: str) -> None:
    for path in source.rglob("*"):
        if not path.is_file() or not include(path.relative_to(source)):
            continue
        zf.write(path, str(Path(arc_root) / path.relative_to(source)))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--runtime-artifact", default=None,
                        help="Optional cleared runtime directory; omit for source-only release")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    installer_zip = out / "bionis-enhanced-v0.1.0.zip"
    with zipfile.ZipFile(installer_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        add_tree(zf, ROOT, "bionis-enhanced")

    if not BUILD.is_dir():
        raise SystemExit(f"Build sources not found: {BUILD}. Run tools/build_runtime.ps1 first.")
    source_tar = out / "runtime-source-v0.1.0.tar.gz"
    with tarfile.open(source_tar, "w:gz") as tf:
        for name in ("qol", "exlaunch"):
            tree = BUILD / name
            if not tree.is_dir():
                raise SystemExit(f"Missing pinned source: {tree}")
            for path in tree.rglob("*"):
                if path.is_file() and include(path.relative_to(BUILD)):
                    tf.add(path, arcname=str(Path("runtime-source") / path.relative_to(BUILD)))
        for rel in ("mods/runtime/src/main.cpp", "mods/runtime/BUILD.md",
                    "mods/runtime/README.md", "tools/build_runtime.ps1",
                    "THIRD_PARTY_NOTICES.md", "docs/distribution.md",
                    "third_party/xcde-qol-patch/LICENSE.md",
                    "third_party/xcde-qol-patch/NOTICE.md",
                    "third_party/exlaunch/LICENSE"):
            path = ROOT / rel
            if path.is_file():
                tf.add(path, arcname=str(Path("runtime-source") / rel))
        if RUNTIME.joinpath("provenance.json").is_file():
            tf.add(RUNTIME / "provenance.json", arcname="runtime-source/provenance.json")

    outputs = [installer_zip, source_tar]
    if args.runtime_artifact:
        runtime_dir = Path(args.runtime_artifact).resolve()
        for name in ("main.npdm", "subsdk9", "provenance.json"):
            if not (runtime_dir / name).is_file():
                raise SystemExit(f"Runtime artifact missing {name}: {runtime_dir}")
        runtime_zip = out / "runtime-v0.1.0.zip"
        with zipfile.ZipFile(runtime_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for name in ("main.npdm", "subsdk9", "provenance.json", "THIRD_PARTY_NOTICES.md"):
                p = runtime_dir / name
                if p.is_file():
                    zf.write(p, f"runtime-v0.1.0/{name}")
            lic = runtime_dir / "licenses"
            if lic.is_dir():
                add_tree(zf, lic, "runtime-v0.1.0/licenses")
        outputs.append(runtime_zip)
        print("WARNING: runtime binary included. Publish only after licensing clearance.")

    sums = out / "SHA256SUMS.txt"
    sums.write_text("".join(f"{sha256(p)}  {p.name}\n" for p in outputs), encoding="utf-8")
    for p in outputs + [sums]:
        print(f"{sha256(p)}  {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
