import json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from model_deprecation_migration_kit.core import gate_report, load_deprecations, inventory_estate, classify_id_kind
from model_deprecation_migration_kit.parsers import parse_env_text, json_references, toml_references
DEPS = ROOT / "fixtures" / "deprecations.json"
SEEDED = ROOT / "fixtures" / "seeded_estate"
CLEAN = ROOT / "fixtures" / "clean_estate"

class TestKinds(unittest.TestCase):
    def test_dated(self): self.assertEqual(classify_id_kind("nova-1-2024-06-01"), "dated_snapshot")
    def test_floating(self): self.assertEqual(classify_id_kind("nova-1-latest"), "floating_alias")
    def test_pinned(self): self.assertEqual(classify_id_kind("lumen-mini-2"), "pinned")

class TestParsers(unittest.TestCase):
    def test_env(self): self.assertEqual(parse_env_text("A=1\n# c\nB_MODEL=x\n"), {"A": "1", "B_MODEL": "x"})
    def test_json(self): self.assertEqual(len(json_references('{"model":"a","x":1,"nested":{"judge_model":"b"}}', "f.json")), 2)
    def test_toml(self): self.assertEqual(len(toml_references('[a]\nmodel="x"\n', "f.toml")), 1)

class TestSeeded(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.rep = gate_report(str(SEEDED), str(DEPS))
    def test_total(self): self.assertEqual(self.rep["total_references"], 23)
    def test_by_format(self): self.assertEqual(self.rep["references_by_format"], {"env": 3, "json": 13, "toml": 3, "txt": 4})
    def test_retired(self): self.assertEqual(self.rep["retired_references"], 11)
    def test_env_indirection_retired(self): self.assertEqual(self.rep["hard_cases"]["env_indirection_retired"], 1)
    def test_env_indirection_total(self): self.assertEqual(self.rep["hard_cases"]["env_indirection_total"], 2)
    def test_fallback(self): self.assertEqual(self.rep["hard_cases"]["fallback_retired"], 2)
    def test_floating(self): self.assertEqual(self.rep["hard_cases"]["floating_alias_retired"], 1)
    def test_baseline(self): self.assertEqual(self.rep["hard_cases"]["eval_baseline_invalidated"], 1)
    def test_all_blocked(self): self.assertTrue(all(v["verdict"] == "BLOCKED" for v in self.rep["surfaces"].values()))
    def test_deadline_order(self):
        dates = [d["retire_on"] for d in self.rep["deadline_order"]]
        self.assertEqual(dates, sorted(dates)); self.assertEqual(dates[0], "2026-01-15")
    def test_replacements(self): self.assertTrue(all(r["replacement"] for r in self.rep["references"] if r["status"] == "retired"))

class TestClean(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.rep = gate_report(str(CLEAN), str(DEPS))
    def test_no_retired(self): self.assertEqual(self.rep["retired_references"], 0)
    def test_all_ready(self): self.assertTrue(all(v["verdict"] == "READY" for v in self.rep["surfaces"].values()))
    def test_total(self): self.assertEqual(self.rep["total_references"], 23)

class TestCLI(unittest.TestCase):
    def run_cli(self, *a):
        return subprocess.run([sys.executable, "-m", "model_deprecation_migration_kit", *a], cwd=ROOT, capture_output=True, text=True)
    def test_check_seeded_nonzero(self): self.assertEqual(self.run_cli("check").returncode, 1)
    def test_check_clean_zero(self): self.assertEqual(self.run_cli("check", "--estate", str(CLEAN)).returncode, 0)
    def test_demo_zero(self):
        r = subprocess.run([sys.executable, str(ROOT / "demo.py")], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

if __name__ == "__main__": unittest.main()
