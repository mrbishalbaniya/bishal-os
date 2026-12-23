import sys, unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import model_eval as ev

class TestModelEval(unittest.TestCase):
    def test_dataset_shape(self):
        rows = ev.load_prompts()
        self.assertEqual(len(rows), 100)
        self.assertEqual(Counter(r["lang"] for r in rows),
                         {"roman": 40, "devanagari": 30, "mixed": 30})
        self.assertEqual(Counter(r["category"] for r in rows),
                         {"quality": 50, "tool": 50})
        self.assertEqual(len({r["id"] for r in rows}), 100)

    def test_scoring(self):
        q = {"category": "quality", "expect_any": ["kathmandu"]}
        self.assertTrue(ev.score(q, "Rajdhani Kathmandu ho"))
        self.assertFalse(ev.score(q, "Pokhara"))
        t = {"category": "tool", "expect_tool": "calc.eval"}
        self.assertTrue(ev.score(t, '{"tool": "calc.eval", "args": {"expr": "15*8"}}'))
        self.assertFalse(ev.score(t, "120 huncha"))
        self.assertFalse(ev.score(t, '{"tool": "date.today", "args": {}}'))

    def test_dry_run_report(self):
        rep = ev.run(ev.load_prompts(), dry=True)
        self.assertEqual(rep["passed"], 100)
        self.assertEqual(rep["by_lang"]["roman"]["n"], 40)
        self.assertIn("ram_available_mb_before", rep)

if __name__ == "__main__":
    unittest.main()
