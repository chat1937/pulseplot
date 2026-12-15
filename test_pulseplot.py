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


class BufferBoundaryTests(unittest.TestCase):
    def stream71(self, result):
        return next(r for r in result["streams"] if r["stream"] == "app.123 / ticks / 71")

    def test_marker_on_another_code_excludes_false_peak(self):
        result = analyze([event(0), event(20, "ticks*", 72), event(60), event(80)], 25)
        row = self.stream71(result)
        self.assertEqual((result["events"], result["over"], row["breaks"]), (4, 0, 1))
        self.assertEqual((row["recent_ms"], row["peak_lines"], row["p95_ms"]), ([20], [3, 4], 20))

    def test_unmarked_interleaving_preserves_real_gap(self):
        row = self.stream71(analyze([event(0), event(20, code=72), event(60)], 25))
        self.assertEqual((row["over"], row["breaks"], row["peak_ms"]), (1, 0, 60))

    def test_clock_reversal_between_other_codes_breaks_continuity(self):
        result = analyze([event(0), event(100, code=72), event(50, code=73), event(60)], 25)
        row = self.stream71(result)
        self.assertEqual((row["breaks"], row["gaps"], row["peak_ms"]), (1, 0, None))
        self.assertEqual(result["over"], 0)

    def test_markers_stay_local_to_buffer_and_pid(self):
        elsewhere = event(20, "ticks*").replace("app.123", "app.456")
        row = self.stream71(analyze([event(0), event(10, "io*"), elsewhere, event(60)], 25))
        self.assertEqual((row["breaks"], row["over"], row["peak_lines"]), (0, 1, [1, 4]))

    def test_two_markers_cut_one_pair_of_sparse_events(self):
        rows = [event(0, "ticks*"), event(20, "ticks*", 72), event(40, "ticks*", 72),
                event(60), event(80)]
        result = analyze(rows, 25)
        self.assertEqual(result["over"], 0)
        self.assertEqual([r["breaks"] for r in result["streams"]], [1, 1])
        self.assertEqual(self.stream71(result)["recent_ms"], [20])


if __name__ == "__main__":
    unittest.main(verbosity=2)
