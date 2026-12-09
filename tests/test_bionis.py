import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bionis", ROOT / "tools" / "bionis.py")
bionis = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(bionis)

SAMPLE_INI = """tonemap=on
ssao=off
bloom=on
godray=on
AntiAliasing=on
ColReduction=on
dof=off
lut=on
AA_Sharpness=8.0
red_sclX=1.0
red_sclY=1.0
red_hdsclX=0.75
red_hdsclY=0.75
red_Auto=on
red_AtMaxX=1.0
red_AtMaxY=1.0
red_AtMinX=0.7
red_AtMinY=0.7
blur=off
shadowStr=1.0
shadowHalf=on
tmaa=on
tssao = on
ssr = on
shadowCloud = on
TransReduction = on
trans_red_sclX = 0.5
trans_red_sclY = 0.5
blur2=on
furBlur=on
lightShaft=on
tmaaNewUpScale=on
cam_near=0.1
cam_far=80000.0
""".replace("\n", "\r\n")

SAMPLE_CONFIG = """[Renderer]
backend\\use_global=true
max_anisotropy\\use_global=true

[System]
use_docked_mode\\use_global=true
""".replace("\n", "\r\n")


def write_raw(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(text)


def sample_log(include_update=True, include_boot=True):
    lines = [
        f"Loader PatchExeFS: Patching ExeFS for title_id={bionis.TITLE_ID}",
    ]
    if include_update:
        lines.append("Loader PatchExeFS:     ExeFS: Update (v0.3.0) applied successfully")
        lines.append(
            f"Loader HasNSOPatch: build_id={bionis.BUILD_ID}, name=main"
        )
    if include_boot:
        lines.append(
            f"Frontend BootGame: Booting game: {bionis.TITLE_ID} | Xenoblade Chronicles: Definitive Edition (64-bit) | 1.1.2"
        )
        lines.append(
            "Debug.Emulated Runtime config: mode=4 minFps=30.0 maxFps=60.0 "
            "force30Movies=1 forceVSync=1 vsyncInterval=1 drs=0 nvnPresent=0"
        )
        lines.append("Debug.Emulated Installed GetMeasuredDelta hook at MAIN+0x6e7720")
        lines.append("Debug.Emulated Installed SetVSync hook at MAIN+0x683df0")
    return "\n".join(lines) + "\n"


class BionisTests(unittest.TestCase):
    def setUp(self):
        self._orig_running = bionis.is_eden_running
        bionis.is_eden_running = lambda: False
        self.tmp = Path(tempfile.mkdtemp(prefix="bionis-test-"))
        self.eden = self.tmp / "eden"
        self.load = self.eden / "load" / bionis.TITLE_ID
        self.custom_dir = self.eden / "config" / "custom"
        self.log_dir = self.eden / "log"
        for path in (self.load, self.custom_dir, self.log_dir):
            path.mkdir(parents=True, exist_ok=True)
        self.source = self.tmp / "lib_nx.ini"
        write_raw(self.source, SAMPLE_INI)
        self.config = self.custom_dir / f"{bionis.TITLE_ID}.ini"
        write_raw(self.config, SAMPLE_CONFIG)
        self.runtime = self.tmp / "runtime"
        self.runtime.mkdir()
        (self.runtime / "main.npdm").write_bytes(b"npdm")
        (self.runtime / "subsdk9").write_bytes(b"nso")
        self.backup = self.tmp / "backup"
        self.log = self.log_dir / "eden_log.txt"
        self.log.write_text(sample_log(), encoding="utf-8")

    def tearDown(self):
        bionis.is_eden_running = self._orig_running
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install_args(self, *extra):
        return [
            "install",
            "--eden-dir", str(self.eden),
            "--source-ini", str(self.source),
            "--runtime-dir", str(self.runtime),
            "--backup-dir", str(self.backup),
            *extra,
        ]

    def test_generate(self):
        output = self.tmp / "out.ini"
        self.assertEqual(bionis.main(["generate", "--source-ini", str(self.source), "--output", str(output)]), 0)
        text = output.read_text(encoding="utf-8")
        self.assertIn("tmaa=off", text)
        self.assertIn("AntiAliasing=off", text)
        self.assertIn("TransReduction = off", text)
        self.assertIn("trans_red_sclX = 1.0", text)
        self.assertIn("shadowHalf=off", text)
        self.assertIn("blur2=off", text)
        self.assertIn("tmaaNewUpScale=off", text)
        self.assertIn("cam_far=80000.0", text)

    def test_install_idempotent_and_uninstall(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        mod = bionis.mod_dir(self.eden)
        self.assertTrue((mod / "romfs/monolib/shader/lib_nx.ini").is_file())
        self.assertTrue((mod / "exefs/subsdk9").is_file())
        text = self.config.read_text(encoding="utf-8")
        self.assertIn("max_anisotropy\\use_global=false", text)
        self.assertIn("max_anisotropy\\default=false", text)
        self.assertIn("max_anisotropy=5", text)
        self.assertEqual(len(list(self.backup.glob("custom-*.ini"))), 1)

        self.assertEqual(bionis.main(self.install_args()), 0)
        text2 = self.config.read_text(encoding="utf-8")
        self.assertEqual(text2.count("max_anisotropy=5"), 1)
        self.assertEqual(text2.count("max_anisotropy\\use_global=false"), 1)
        self.assertEqual(text2.count("max_anisotropy\\default=false"), 1)
        self.assertEqual(len(list(self.backup.glob("custom-*.ini"))), 1)

        self.assertEqual(bionis.main(["verify", "--eden-dir", str(self.eden), "--log", str(self.log)]), 0)
        self.assertEqual(bionis.main(["uninstall", "--eden-dir", str(self.eden)]), 0)
        self.assertFalse(mod.exists())
        restored = self.config.read_text(encoding="utf-8")
        self.assertIn("max_anisotropy\\use_global=true", restored)
        self.assertNotIn("max_anisotropy=5", restored)

    def test_reinstall_removes_obsolete_setting(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        manifest_path = bionis.manifest_path(self.eden)
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["settings"].append({
            "section": "Renderer", "key": "fsr_sharpening_slider", "value": "27"
        })
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        text = self.config.read_text(encoding="utf-8")
        text = text.replace(
            "[System]",
            "fsr_sharpening_slider\\use_global=false\nfsr_sharpening_slider=27\n\n[System]",
        )
        write_raw(self.config, text)
        self.assertEqual(bionis.main(self.install_args()), 0)
        result = self.config.read_text(encoding="utf-8")
        self.assertNotIn("fsr_sharpening_slider", result)

    def test_skip_runtime_reinstall_removes_exefs(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        mod = bionis.mod_dir(self.eden)
        self.assertTrue((mod / "exefs/subsdk9").is_file())
        self.assertEqual(bionis.main(self.install_args("--skip-runtime")), 0)
        self.assertFalse((mod / "exefs").exists())
        self.assertTrue((mod / "romfs/monolib/shader/lib_nx.ini").is_file())

    def test_verify_fails_without_update_exefs(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        self.log.write_text(sample_log(include_update=False), encoding="utf-8")
        self.assertEqual(bionis.main(["verify", "--eden-dir", str(self.eden), "--log", str(self.log)]), 1)

    def test_verify_rejects_stale_update_evidence(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        stale = sample_log(include_update=True)
        recent = sample_log(include_update=False)
        self.log.write_text(stale + recent, encoding="utf-8")
        self.assertEqual(bionis.main(["verify", "--eden-dir", str(self.eden), "--log", str(self.log)]), 1)

    def test_render_only_verify_does_not_require_hooks(self):
        self.assertEqual(bionis.main(self.install_args("--skip-runtime")), 0)
        self.log.write_text(sample_log(include_update=True), encoding="utf-8")
        self.assertEqual(bionis.main(["verify", "--eden-dir", str(self.eden), "--log", str(self.log)]), 0)

    def test_refuses_when_eden_running(self):
        bionis.is_eden_running = lambda: True
        self.assertEqual(bionis.main(self.install_args()), 2)

    def test_uninstall_preserves_user_modified_config(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        text = self.config.read_text(encoding="utf-8")
        write_raw(self.config, text.replace("max_anisotropy=5", "max_anisotropy=4"))
        self.assertEqual(bionis.main(["uninstall", "--eden-dir", str(self.eden)]), 0)
        self.assertIn("max_anisotropy=4", self.config.read_text(encoding="utf-8"))
        self.assertFalse(bionis.mod_dir(self.eden).exists())

    def test_conflict_detection(self):
        other = self.load / "Other Timing Mod" / "exefs"
        other.mkdir(parents=True)
        (other / "subsdk9").write_bytes(b"other")
        self.assertEqual(bionis.main(self.install_args()), 2)

    def test_bad_source_fails(self):
        self.source.write_text("tmaa=on\n", encoding="utf-8")
        self.assertEqual(bionis.main(self.install_args()), 2)

    def test_non_utf8_source_rejected(self):
        self.source.write_bytes(b"\xff\xfe\x00\x00")
        with self.assertRaises(bionis.BionisError):
            bionis.read_text(self.source)
        self.assertEqual(bionis.main(self.install_args()), 2)

    def test_rollback_on_commit_failure(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        mod = bionis.mod_dir(self.eden)
        original = self.config.read_text(encoding="utf-8")
        self.assertTrue(mod.exists())
        real_atomic = bionis.atomic_write_text

        def fail_atomic(path, text):
            if path.name.endswith(".ini"):
                raise OSError("injected config write failure")
            return real_atomic(path, text)

        bionis.atomic_write_text = fail_atomic
        try:
            self.assertEqual(bionis.main(self.install_args()), 2)
        finally:
            bionis.atomic_write_text = real_atomic
        self.assertEqual(self.config.read_text(encoding="utf-8"), original)

    def test_migration_and_uninstall_restores_legacy(self):
        legacy_cr = self.load / "Clear Rendering"
        (legacy_cr / "backup").mkdir(parents=True)
        shutil.copy2(self.source, legacy_cr / "backup/lib_nx.ini.original")
        legacy_qol = self.load / "XCDE QoL Patch" / "exefs"
        legacy_qol.mkdir(parents=True)
        shutil.copy2(self.runtime / "main.npdm", legacy_qol / "main.npdm")
        shutil.copy2(self.runtime / "subsdk9", legacy_qol / "subsdk9")

        dry = self.install_args("--dry-run")
        dry[0] = "migrate"
        dry = [a for a in dry if a not in ("--runtime-dir", str(self.runtime), "--backup-dir", str(self.backup))]
        self.assertEqual(bionis.main(dry + ["--dry-run"]), 0)
        self.assertTrue(legacy_cr.exists())

        migration = ["migrate", "--eden-dir", str(self.eden)]
        self.assertEqual(bionis.main(migration), 0)
        self.assertFalse(legacy_cr.exists())
        self.assertFalse((self.load / "XCDE QoL Patch").exists())
        self.assertTrue(bionis.mod_dir(self.eden).exists())

        self.assertEqual(bionis.main(["uninstall", "--eden-dir", str(self.eden)]), 0)
        self.assertTrue(legacy_cr.exists())
        self.assertTrue((self.load / "XCDE QoL Patch/exefs/subsdk9").exists())


if __name__ == "__main__":
    unittest.main()
