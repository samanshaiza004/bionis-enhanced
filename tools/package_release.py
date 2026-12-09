#!/usr/bin/env python3
"""Package Bionis Enhanced release artifacts.

Default output is source-only. Compiled runtime binaries are never included
unless --runtime-artifact is passed after licensing clearance.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import posixpath
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "dist" / "release-v0.1.0"
BUILD = ROOT / ".build" / "runtime"
RUNTIME = ROOT / "dist" / "runtime-0.1.0"
VERSION = "0.1.0"

INSTALLER_FILES = {
    "README.md", "LICENSE", "THIRD_PARTY_NOTICES.md",
}
INSTALLER_DIRS = {
    "docs", "mods/clear-rendering", "mods/runtime", "presets",
    "research", "tests", "tools", "third_party",
}
RENDERING_DIRS = {
    "docs", "mods/clear-rendering", "presets", "tools", "third_party",
}
BAD_SUFFIXES = {
    ".7z", ".elf", ".gz", ".nca", ".npdm", ".nro", ".nsp", ".nso",
    ".o", ".obj", ".rar", ".tar", ".xci", ".zip",
}
BAD_NAMES = {"main.npdm", "main.nso", "subsdk9"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def bad_artifact(name: str) -> bool:
    p = Path(name)
    return p.name in BAD_NAMES or p.suffix.lower() in BAD_SUFFIXES


def add_allowed_tree(zf: zipfile.ZipFile, source: Path, prefix: str,
                     files: set[str], dirs: set[str]) -> None:
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(source)
        rel_posix = rel.as_posix()
        if rel_posix not in files and not any(rel_posix == d or rel_posix.startswith(d + "/") for d in dirs):
            continue
        if bad_artifact(rel_posix):
            raise SystemExit(f"Refusing compiled artifact in package: {rel_posix}")
        zf.write(path, posixpath.join(prefix, rel_posix))


def add_git_archive(tf: tarfile.TarFile, tree: Path, commit: str, prefix: str) -> None:
    result = subprocess.run(
        ["git", "-C", str(tree), "archive", "--format=tar", commit],
        capture_output=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"git archive failed for {tree} @ {commit}: {result.stderr.decode(errors='replace')}")
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as src:
        for member in src.getmembers():
            if not (member.isfile() or member.isdir()):
                continue
            if bad_artifact(member.name):
                raise SystemExit(f"Refusing compiled artifact in upstream source: {member.name}")
            member.name = posixpath.join(prefix, member.name)
            if member.isfile():
                tf.addfile(member, src.extractfile(member))
            else:
                tf.addfile(member)


def add_file(tf: tarfile.TarFile, path: Path, prefix: str) -> None:
    if not path.is_file():
        return
    if bad_artifact(path.name):
        raise SystemExit(f"Refusing compiled artifact in source package: {path}")
    tf.add(path, arcname=posixpath.join(prefix, path.name))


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

    installer_zip = out / f"bionis-enhanced-v{VERSION}.zip"
    with zipfile.ZipFile(installer_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        add_allowed_tree(zf, ROOT, "bionis-enhanced", INSTALLER_FILES, INSTALLER_DIRS)

    rendering_zip = out / f"rendering-core-v{VERSION}.zip"
    with zipfile.ZipFile(rendering_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        add_allowed_tree(zf, ROOT, "bionis-enhanced-rendering-core",
                         INSTALLER_FILES, RENDERING_DIRS)

    if not BUILD.joinpath("qol").is_dir() or not BUILD.joinpath("exlaunch").is_dir():
        raise SystemExit(f"Pinned build sources not found in {BUILD}. Run tools/build_runtime.ps1 first.")
    provenance = RUNTIME / "provenance.json"
    if provenance.is_file():
        prov = json.loads(provenance.read_text(encoding="utf-8-sig"))
        qol_commit = prov["qol_commit"]
        exlaunch_commit = prov["exlaunch_commit"]
    else:
        qol_commit = subprocess.run(["git", "-C", str(BUILD / "qol"), "rev-parse", "HEAD"],
                                    capture_output=True, text=True, check=True).stdout.strip()
        exlaunch_commit = subprocess.run(["git", "-C", str(BUILD / "exlaunch"), "rev-parse", "HEAD"],
                                         capture_output=True, text=True, check=True).stdout.strip()

    source_tar = out / f"runtime-source-v{VERSION}.tar.gz"
    with tarfile.open(source_tar, "w:gz") as tf:
        add_git_archive(tf, BUILD / "qol", qol_commit, "runtime-source/upstream-qol")
        add_git_archive(tf, BUILD / "exlaunch", exlaunch_commit, "runtime-source/upstream-exlaunch")
        integration = ROOT / "mods" / "runtime"
        for path in (integration / "src" / "main.cpp", integration / "README.md",
                     integration / "BUILD.md", ROOT / "tools" / "build_runtime.ps1"):
            add_file(tf, path, "runtime-source/integration")
        for path in (ROOT / "THIRD_PARTY_NOTICES.md", ROOT / "docs" / "distribution.md",
                     ROOT / "third_party" / "xcde-qol-patch" / "LICENSE.md",
                     ROOT / "third_party" / "xcde-qol-patch" / "NOTICE.md",
                     ROOT / "third_party" / "exlaunch" / "LICENSE"):
            add_file(tf, path, "runtime-source/licenses")
        if provenance.is_file():
            tf.add(provenance, arcname="runtime-source/provenance.json")
        manifest = {
            "version": VERSION,
            "qol_commit": qol_commit,
            "exlaunch_commit": exlaunch_commit,
            "bionis_commit": subprocess.run(
                ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                capture_output=True, text=True, check=True).stdout.strip(),
            "note": "Pristine upstream sources plus integration source. No compiled outputs.",
        }
        data = (json.dumps(manifest, indent=2) + "\n").encode()
        info = tarfile.TarInfo("runtime-source/SOURCE-MANIFEST.json")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))

    outputs = [installer_zip, rendering_zip, source_tar]
    if args.runtime_artifact:
        runtime_dir = Path(args.runtime_artifact).resolve()
        for name in ("main.npdm", "subsdk9", "provenance.json"):
            if not (runtime_dir / name).is_file():
                raise SystemExit(f"Runtime artifact missing {name}: {runtime_dir}")
        runtime_zip = out / f"runtime-v{VERSION}.zip"
        with zipfile.ZipFile(runtime_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            for name in ("main.npdm", "subsdk9", "provenance.json", "THIRD_PARTY_NOTICES.md"):
                p = runtime_dir / name
                if p.is_file():
                    zf.write(p, posixpath.join(f"runtime-v{VERSION}", name))
            lic = runtime_dir / "licenses"
            if lic.is_dir():
                for p in lic.rglob("*"):
                    if p.is_file():
                        zf.write(p, posixpath.join(f"runtime-v{VERSION}/licenses", p.relative_to(lic).as_posix()))
        outputs.append(runtime_zip)
        print("WARNING: compiled runtime included. Publish only after licensing clearance.")

    sums = out / "SHA256SUMS.txt"
    sums.write_text("".join(f"{sha256(p)}  {p.name}\n" for p in outputs), encoding="utf-8")
    for p in outputs + [sums]:
        print(f"{sha256(p)}  {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
