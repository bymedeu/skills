import importlib.util
import unittest
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1] / "skills/check-limits/scripts/check_limits.py"
)
spec = importlib.util.spec_from_file_location("check_limits", SCRIPT)
limits = importlib.util.module_from_spec(spec)
spec.loader.exec_module(limits)


def payload(used=70, weekly_used=10):
    return {
        "rateLimits": {
            "primary": {
                "usedPercent": used,
                "windowDurationMins": 300,
                "resetsAt": 2000,
            },
            "secondary": {
                "usedPercent": weekly_used,
                "windowDurationMins": 10080,
                "resetsAt": 900000,
            },
        }
    }


class CheckLimitsTests(unittest.TestCase):
    def test_remaining_threshold_is_inclusive(self):
        for used, reached in [(69.9, False), (70, True), (99, True)]:
            with self.subTest(used=used):
                report = limits.report(payload(used), target=30, now=1000)
                self.assertEqual(report["stop_condition"]["reached"], reached)
                self.assertNotIn("handoff_required", report)
                self.assertNotIn("wait_until", report)

    def test_no_threshold_only_reports_data_even_when_exhausted(self):
        report = limits.report(payload(100), now=1000)
        self.assertEqual(report["status"], "ok")
        self.assertIsNone(report["stop_condition"])
        self.assertEqual(report["windows"][0]["remaining_percent"], 0)
        self.assertNotIn("low", report["windows"][0])

    def test_weekly_target_does_not_use_five_hour_percentage(self):
        report = limits.report(payload(90, 20), target=30, window="weekly", now=1000)
        self.assertFalse(report["stop_condition"]["reached"])

    def test_missing_target_window_is_unknown(self):
        data = payload()
        del data["rateLimits"]["primary"]
        report = limits.report(data, target=30, now=1000)
        self.assertEqual(report["status"], "partial")
        self.assertIsNone(report["stop_condition"]["reached"])

    def test_missing_usage_is_not_an_available_budget(self):
        with self.assertRaises(limits.UsageError):
            limits.report({}, target=30)


if __name__ == "__main__":
    unittest.main()
