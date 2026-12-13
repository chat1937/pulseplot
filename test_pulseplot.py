from pathlib import Path
import json
import runpy
import unittest

base = Path(__file__).resolve().parent
module = runpy.run_path(str(base / "pulseplot.py"))
analyze = module["analyze"]


def event(timestamp, buf="ticks", code=71):
    return f"10.{timestamp:03} app.123 {buf} {code} SLOG2_INFO <script>secret</script>"


class CaptureTests(unittest.TestCase):
    def test_reference_and_cross_second_gap(self):
        actual = analyze((base / "synthetic.log").read_text().splitlines(), 25)
        self.assertEqual(actual, json.loads((base / "demo.json").read_bytes()))
        a, b = actual["streams"]
        self.assertEqual((a["events"], a["warnings"], b["events"]), (7, 1, 5))
        self.assertEqual((a["peak_lines"], a["peak_ms"], actual["over"]), ([5, 9], 60, 1))
        self.assertEqual(module["report"](actual, True), (base / "demo.html").read_text(encoding="utf8"))

    def test_clock_reversal_and_oldest_flag(self):
        x = analyze([event(100), event(90), event(180, "ticks*"), event(205)], 25)
        s = x["streams"][0]
        self.assertEqual((s["breaks"], s["recent_ms"], s["over"]), (2, [25], 0))

    def test_event_categories_and_malformed_rows(self):
        x = analyze([event(1), "bad line", event(2, code=88), event(3, "other")], 1)
        self.assertEqual((len(x["streams"]), x["skipped"]), (3, 1))
        self.assertTrue(all(r["p95_ms"] is None for r in x["streams"]))
        for output in [module["report"](x, False), json.dumps(x)]:
            self.assertNotIn("secret", output)
        with self.assertRaises(ValueError):
            analyze(["bad line"], 10)

    def test_percentiles_and_equal_timestamps(self):
        data = analyze([event(0), *[event(t) for t in range(19)], event(30)], 5)
        s = data["streams"][0]
        self.assertEqual((s["p95_ms"], s["peak_ms"], s["gaps"]), (1, 12, 20))


if __name__ == "__main__":
    unittest.main(verbosity=2)
