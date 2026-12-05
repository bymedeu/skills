import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[1] / "skills/usage-handoff/scripts/usage_guard.py"
)
spec = importlib.util.spec_from_file_location("usage_guard", SCRIPT)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def snapshot(used=40, weekly=20, reset=1200):
    return {
        "rateLimits": {
            "limitId": "codex",
            "primary": {
                "usedPercent": used,
                "windowDurationMins": 300,
                "resetsAt": reset,
            },
            "secondary": {
                "usedPercent": weekly,
                "windowDurationMins": 10080,
                "resetsAt": 900000,
            },
        }
    }


class NormalizationTests(unittest.TestCase):
    def test_inclusive_threshold(self):
        for used, expected in [(94.9, False), (95, True), (100, True), (105, True)]:
            with self.subTest(used=used):
                result = guard.normalize(snapshot(used), now=1000)
                self.assertEqual(result["handoff_required"], expected)
                self.assertGreaterEqual(result["windows"][0]["remaining_percent"], 0)

    def test_weekly_blocks_five_hour_wait(self):
        result = guard.normalize(snapshot(96, 95), now=1000)
        self.assertEqual(result["action"], "handoff")
        self.assertIsNone(result["wait_until"])

    def test_duration_not_position(self):
        payload = snapshot(96)
        bucket = payload["rateLimits"]
        bucket["primary"], bucket["secondary"] = bucket["secondary"], bucket["primary"]
        result = guard.normalize(payload, now=1000)
        self.assertEqual(result["windows"][0]["kind"], "weekly")
        self.assertEqual(result["wait_until"], 1200)

    def test_missing_stale_and_other_reset_do_not_wait(self):
        for reset in [None, 900]:
            result = guard.normalize(snapshot(96, reset=reset), now=1000)
            self.assertIsNone(result["wait_until"])
        payload = snapshot(96)
        payload["rateLimits"]["primary"]["windowDurationMins"] = 60
        self.assertIsNone(guard.normalize(payload, now=1000)["wait_until"])

    def test_multi_bucket_and_result_wrapper(self):
        payload = {
            "result": {
                "rateLimitsByLimitId": {
                    "codex": snapshot()["rateLimits"],
                    "codex_other": snapshot(99)["rateLimits"],
                }
            }
        }
        self.assertFalse(guard.normalize(payload, now=1000)["handoff_required"])
        self.assertTrue(
            guard.normalize(payload, limit_id="codex_other", now=1000)[
                "handoff_required"
            ]
        )
        with self.assertRaises(guard.UsageError):
            guard.normalize(payload, limit_id="missing")

    def test_invalid_and_missing_data_fail_closed(self):
        for payload in [None, {}, {"rateLimits": {}}, {"result": []}]:
            with self.subTest(payload=payload), self.assertRaises(guard.UsageError):
                guard.normalize(payload)
        for value in [None, True, "95", float("nan"), float("inf"), -1]:
            with self.subTest(value=value), self.assertRaises(guard.UsageError):
                guard.normalize(snapshot(value))

    def test_missing_weekly_is_not_fabricated(self):
        payload = snapshot()
        del payload["rateLimits"]["secondary"]
        result = guard.normalize(payload, now=1000)
        self.assertEqual(len(result["windows"]), 1)


class WaitTests(unittest.TestCase):
    def run_wait(self, responses, max_wait=1000):
        clock = [1000.0]
        sleeps = []

        def sleep(seconds):
            sleeps.append(seconds)
            clock[0] += seconds

        with (
            patch.object(guard.time, "time", side_effect=lambda: clock[0]),
            patch.object(guard.time, "monotonic", side_effect=lambda: clock[0]),
            patch.object(guard.time, "sleep", side_effect=sleep),
            patch("sys.stderr"),
            patch.object(guard, "fetch_snapshot", side_effect=responses) as fetch,
        ):
            result = guard.wait_for_reset(fetch, 5, "codex", max_wait)
        return result, sleeps, fetch.call_count

    def test_wait_then_verify(self):
        result, sleeps, calls = self.run_wait([snapshot(96), snapshot(0)])
        self.assertFalse(result["handoff_required"])
        self.assertEqual(calls, 2)
        self.assertEqual(sum(sleeps), 215)
        self.assertLessEqual(max(sleeps), 60)

    def test_weekly_and_max_wait_stop_without_sleep(self):
        for payload, budget in [(snapshot(96, 98), 1000), (snapshot(96), 10)]:
            result, sleeps, calls = self.run_wait([payload], budget)
            self.assertTrue(result["handoff_required"])
            self.assertEqual(sleeps, [])
            self.assertEqual(calls, 1)

    def test_still_low_after_reset_does_not_resume(self):
        result, _, calls = self.run_wait([snapshot(96), snapshot(96)])
        self.assertTrue(result["handoff_required"])
        self.assertEqual(calls, 2)
        self.assertIn("wait_status", result)


class RpcTests(unittest.TestCase):
    def fake_server(self, code, timeout=3):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "codex"
            executable.write_text("#!/usr/bin/env python3\n" + code)
            executable.chmod(0o700)
            return guard.fetch_snapshot(str(executable), timeout)

    def test_handshake_and_notification_handling(self):
        code = """import sys, json
def read(): return json.loads(sys.stdin.readline())
assert read()["method"] == "initialize"
print(json.dumps({"id": 1, "result": {}}), flush=True)
assert read()["method"] == "initialized"
assert read()["method"] == "account/rateLimits/read"
print(json.dumps({"method": "unrelated/notification"}), flush=True)
print(json.dumps({"id": 2, "result": {"rateLimits": {"primary": {"usedPercent": 96, "windowDurationMins": 300, "resetsAt": 1200}}}}), flush=True)
"""
        result = guard.normalize(self.fake_server(code), now=1000)
        self.assertTrue(result["handoff_required"])

    def test_rpc_error_does_not_expose_server_message(self):
        code = """import sys, json
sys.stdin.readline()
print(json.dumps({"id": 1, "error": {"code": -32000, "message": "SECRET"}}), flush=True)
"""
        with self.assertRaises(guard.UsageError) as raised:
            self.fake_server(code)
        self.assertNotIn("SECRET", str(raised.exception))

    def test_timeout_and_early_exit(self):
        for code in ["import time; time.sleep(20)", "pass"]:
            with self.subTest(code=code), self.assertRaises(guard.UsageError):
                self.fake_server(code, timeout=0.1)


if __name__ == "__main__":
    unittest.main()
