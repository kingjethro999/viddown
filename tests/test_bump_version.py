import importlib.util, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bump", ROOT/"scripts"/"bump_version.py")
bump_mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(bump_mod)
class TestBump(unittest.TestCase):
    def test_patch_increments(self): self.assertEqual(bump_mod.bump("0.0.1"), "0.0.2")
    def test_patch_9_rolls_to_minor(self): self.assertEqual(bump_mod.bump("0.0.9"), "0.1.0")
    def test_minor_99_rolls_to_major(self): self.assertEqual(bump_mod.bump("0.99.9"), "1.0.0")
    def test_tenth_commit_is_0_1_0(self):
        v="0.0.0"
        for _ in range(10): v=bump_mod.bump(v)
        self.assertEqual(v,"0.1.0")
    def test_invalid(self):
        for bad in ["", "1.2", "a.b.c", "-1.0.0"]:
            with self.assertRaises(ValueError): bump_mod.bump(bad)
if __name__=="__main__": unittest.main()
