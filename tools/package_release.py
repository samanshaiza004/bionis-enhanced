#!/usr/bin/env python3
"""Package Bionis Enhanced release artifacts.

Pass --runtime-artifact with the built runtime directory to include the compiled
runtime in the installer archive (licensing cleared; combined runtime is
GPL-2.0-only). Omit it for a source-only package.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import posixpath
import re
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
RUNTIME_FILES = ("main.npdm", "subsdk9", "provenance.json", "THIRD_PARTY_NOTICES.md")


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


def expected_pins() -> tuple[str, str]:
    """QoL and exlaunch pins declared in tools/build_runtime.ps1."""
    script = (ROOT / "tools" / "build_runtime.ps1").read_text(encoding="utf-8")
    qol = re.search(r'\$QolCommit\s*=\s*"([0-9a-f]{40})"', script)
    ex = re.search(r'\$ExlaunchCommit\s*=\s*"([0-9a-f]{40})"', script)
    if not qol or not ex:
        raise SystemExit("Could not read pinned QoL/exlaunch commits from build_runtime.ps1")
    return qol.group(1), ex.group(1)


def validate_runtime(runtime_dir: Path) -> None:
    for name in RUNTIME_FILES:
        if not (runtime_dir / name).is_file():
            raise SystemExit(f"Runtime artifact missing {name}: {runtime_dir}")

    prov = json.loads((runtime_dir / "provenance.json").read_text(encoding="utf-8-sig"))
    qol_pin, ex_pin = expected_pins()

    if prov.get("version") != VERSION:
        raise SystemExit(f"Runtime provenance version {prov.get('version')!r} != {VERSION!r}")
    if prov.get("bionis_dirty"):
        raise SystemExit("Runtime was built from a dirty Bionis Enhanced tree; rebuild clean")
    if prov.get("m2_occlusion_diagnostic"):
        raise SystemExit("Runtime was built with M2 diagnostic hooks enabled; rebuild without them")
    if prov.get("mode") != "Dynamic30_60":
        raise SystemExit(f"Runtime mode {prov.get('mode')!r} != 'Dynamic30_60'")
    if prov.get("vsync_policy") != "Interval1":
        raise SystemExit(f"Runtime VSync policy {prov.get('vsync_policy')!r} != 'Interval1'")
    if prov.get("nvn_present_policy") != "Disabled":
        raise SystemExit(f"Runtime NVN present policy {prov.get('nvn_present_policy')!r} != 'Disabled'")
    if prov.get("drs_policy") != "Disabled":
        raise SystemExit(f"Runtime DRS policy {prov.get('drs_policy')!r} != 'Disabled'")
    if prov.get("qol_commit") != qol_pin:
        raise SystemExit(f"Runtime QoL pin {prov.get('qol_commit')} != expected {qol_pin}")
    if prov.get("exlaunch_commit") != ex_pin:
        raise SystemExit(f"Runtime exlaunch pin {prov.get('exlaunch_commit')} != expected {ex_pin}")

    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()
    if prov.get("bionis_commit") != head:
        raise SystemExit(f"Runtime Bionis commit {prov.get('bionis_commit')} != HEAD {head}")

    status = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain"],
                            capture_output=True, text=True, check=True).stdout
    if status.strip():
        raise SystemExit("Current Bionis Enhanced tree is dirty; commit or clean before packaging")

    artifacts = prov.get("artifacts") or {}
    for name in ("main.npdm", "subsdk9"):
        actual = sha256(runtime_dir / name)
        if artifacts.get(name) != actual:
            raise SystemExit(f"Runtime {name} hash mismatch vs provenance: "
                             f"{artifacts.get(name)} != {actual}")


def add_runtime(zf: zipfile.ZipFile, runtime_dir: Path) -> None:
    # Compiled runtime where the installer expects it by default
    # (mods/runtime/exefs), so release users do not need --runtime-dir.
    exefs = "bionis-enhanced/mods/runtime/exefs"
    zf.write(runtime_dir / "main.npdm", posixpath.join(exefs, "main.npdm"))
    zf.write(runtime_dir / "subsdk9", posixpath.join(exefs, "subsdk9"))
    bundle = "bionis-enhanced/runtime"
    for name in ("provenance.json", "THIRD_PARTY_NOTICES.md"):
        zf.write(runtime_dir / name, posixpath.join(bundle, name))
    lic = runtime_dir / "licenses"
    if lic.is_dir():
        for path in lic.rglob("*"):
            if path.is_file():
                zf.write(path, posixpath.join(
                    bundle + "/licenses", path.relative_to(lic).as_posix()))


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
    runtime_dir = Path(args.runtime_artifact).resolve() if args.runtime_artifact else None
    if runtime_dir is not None:
        validate_runtime(runtime_dir)
    with zipfile.ZipFile(installer_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        add_allowed_tree(zf, ROOT, "bionis-enhanced", INSTALLER_FILES, INSTALLER_DIRS)
        if runtime_dir is not None:
            add_runtime(zf, runtime_dir)
            print("Compiled runtime included; combined runtime is GPL-2.0-only.")

    rendering_zip = out / f"rendering-core-v{VERSION}.zip"
    with zipfile.ZipFile(rendering_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        add_allowed_tree(zf, ROOT, "bionis-enhanced-rendering-core",
                         INSTALLER_FILES, RENDERING_DIRS)

    if not BUILD.joinpath("qol").is_dir() or not BUILD.joinpath("exlaunch").is_dir():
        raise SystemExit(f"Pinned build sources not found in {BUILD}. Run tools/build_runtime.ps1 first.")
    # The corresponding-source archive must describe the binary being shipped:
    # use the provenance from the runtime artifact when one is supplied.
    provenance = (runtime_dir / "provenance.json") if runtime_dir else (RUNTIME / "provenance.json")
    if not provenance.is_file():
        raise SystemExit(f"Runtime provenance not found: {provenance}")
    prov = json.loads(provenance.read_text(encoding="utf-8-sig"))
    qol_commit = prov["qol_commit"]
    exlaunch_commit = prov["exlaunch_commit"]

    source_tar = out / f"runtime-source-v{VERSION}.tar.gz"
    with tarfile.open(source_tar, "w:gz") as tf:
        add_git_archive(tf, BUILD / "qol", qol_commit, "runtime-source/upstream-qol")
        add_git_archive(tf, BUILD / "exlaunch", exlaunch_commit, "runtime-source/upstream-exlaunch")
        integration = ROOT / "mods" / "runtime"
        for path in (integration / "src" / "main.cpp", integration / "README.md",
                     integration / "BUILD.md", ROOT / "tools" / "build_runtime.ps1",
                     ROOT / "tools" / "rebuild_runtime_from_source.ps1"):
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
            "note": "Pristine upstream sources plus integration source and an "
                    "archive-based rebuild script. No compiled outputs in this "
                    "archive; use integration/rebuild_runtime_from_source.ps1."
        }
        data = (json.dumps(manifest, indent=2) + "\n").encode()
        info = tarfile.TarInfo("runtime-source/SOURCE-MANIFEST.json")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))

    outputs = [installer_zip, rendering_zip, source_tar]

    sums = out / "SHA256SUMS.txt"
    sums.write_text("".join(f"{sha256(p)}  {p.name}\n" for p in outputs), encoding="utf-8")
    for p in outputs + [sums]:
        print(f"{sha256(p)}  {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
