import shutil, subprocess, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
class TestInstallers(unittest.TestCase):
    def test_sh_structure_and_syntax(self):
        sh = (ROOT/"install.sh").read_text(encoding="utf-8")
        self.assertIn("venv", sh); self.assertIn(".local/bin", sh); self.assertIn("--uninstall", sh)
        self.assertIn("VIDDOWN_VENV", sh)
        if shutil.which("sh"):
            r = subprocess.run(["sh", "-n", str(ROOT/"install.sh")], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
    def test_ps1_structure(self):
        ps1 = (ROOT/"install.ps1").read_text(encoding="utf-8")
        self.assertIn("LOCALAPPDATA", ps1); self.assertIn("Scripts\\", ps1); self.assertIn("$App.exe", ps1)
        self.assertIn("-Uninstall", ps1); self.assertIn('"User"', ps1)  # user PATH
if __name__ == "__main__": unittest.main()
