import importlib.util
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


class BionisTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="bionis-test-"))
        self.eden = self.tmp / "eden"
        self.load = self.eden / "load" / bionis.TITLE_ID
        self.custom_dir = self.eden / "config" / "custom"
        self.log_dir = self.eden / "log"
        for path in (self.load, self.custom_dir, self.log_dir):
            path.mkdir(parents=True, exist_ok=True)
        self.source = self.tmp / "lib_nx.ini"
        self.source.write_text(SAMPLE_INI, encoding="utf-8", newline="")
        (self.custom_dir / f"{bionis.TITLE_ID}.ini").write_text(
            SAMPLE_CONFIG, encoding="utf-8", newline=""
        )
        self.runtime = self.tmp / "runtime"
        self.runtime.mkdir()
        (self.runtime / "main.npdm").write_bytes(b"npdm")
        (self.runtime / "subsdk9").write_bytes(b"nso")
        self.backup = self.tmp / "backup"
        self.log = self.log_dir / "eden_log.txt"
        self.log.write_text(
            "ExeFS: Update (v0.3.0) applied successfully\n"
            f"build_id={bionis.BUILD_ID}, name=main\n"
            "Installed GetMeasuredDelta hook at MAIN+0x6e7720\n"
            "Installed SetVSync hook at MAIN+0x683df0\n",
            encoding="utf-8",
        )

    def tearDown(self):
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
        config = bionis.custom_config(self.eden)
        text = config.read_text(encoding="utf-8")
        self.assertIn("max_anisotropy\\use_global=false", text)
        self.assertIn("max_anisotropy=5", text)
        backups = list(self.backup.glob("custom-*.ini"))
        self.assertEqual(len(backups), 1)

        # Reinstall must not duplicate entries or backups.
        self.assertEqual(bionis.main(self.install_args()), 0)
        text2 = config.read_text(encoding="utf-8")
        self.assertEqual(text2.count("max_anisotropy=5"), 1)
        self.assertEqual(text2.count("max_anisotropy\\use_global=false"), 1)
        self.assertEqual(len(list(self.backup.glob("custom-*.ini"))), 1)

        self.assertEqual(bionis.main(["verify", "--eden-dir", str(self.eden), "--log", str(self.log)]), 0)
        self.assertEqual(bionis.main(["uninstall", "--eden-dir", str(self.eden)]), 0)
        self.assertFalse(mod.exists())
        restored = config.read_text(encoding="utf-8")
        self.assertIn("max_anisotropy\\use_global=true", restored)
        self.assertNotIn("max_anisotropy=5", restored)

    def test_verify_fails_without_update_exefs(self):
        self.assertEqual(bionis.main(self.install_args()), 0)
        self.log.write_text(
            f"build_id={bionis.BUILD_ID}, name=main\n"
            "Installed GetMeasuredDelta hook\nInstalled SetVSync hook\n",
            encoding="utf-8",
        )
        self.assertEqual(bionis.main(["verify", "--eden-dir", str(self.eden), "--log", str(self.log)]), 1)

    def test_conflict_detection(self):
        other = self.load / "Other Timing Mod" / "exefs"
        other.mkdir(parents=True)
        (other / "subsdk9").write_bytes(b"other")
        self.assertEqual(bionis.main(self.install_args()), 2)
        self.assertEqual(bionis.main(self.install_args("--force")), 0)

    def test_bad_source_fails(self):
        self.source.write_text("tmaa=on\n", encoding="utf-8")
        self.assertEqual(bionis.main(self.install_args()), 2)


if __name__ == "__main__":
    unittest.main()
