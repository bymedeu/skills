#!/usr/bin/env python3
"""Read account limits and evaluate an optional remaining-allowance stop condition."""

import argparse
import datetime as dt
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time


class UsageError(Exception):
    pass


class RpcSession:
    def __init__(self, codex, timeout):
        try:
            self.proc = subprocess.Popen(
                [codex, "app-server", "--stdio"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
        except OSError as exc:
            raise UsageError(
                "Cannot start Codex. Install it and sign in with ChatGPT on this host."
            ) from exc
        self.messages = queue.Queue()
        self.deadline = time.monotonic() + timeout
        threading.Thread(target=self.read_output, daemon=True).start()

    def read_output(self):
        for line in self.proc.stdout:
            try:
                self.messages.put(json.loads(line))
            except json.JSONDecodeError:
                continue
        self.messages.put(None)

    def send(self, message):
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()

    def receive(self, request_id):
        while True:
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise UsageError("Usage request timed out; quota is unknown.")
            try:
                message = self.messages.get(timeout=remaining)
            except queue.Empty as exc:
                raise UsageError("Usage request timed out; quota is unknown.") from exc
            if message is None:
                raise UsageError("Codex app-server exited before returning usage.")
            if message.get("id") != request_id:
                continue
            return self.result(message)

    @staticmethod
    def result(message):
        if "error" in message:
            code = message["error"].get("code", "unknown")
            raise UsageError(
                f"Usage RPC failed (code {code}). Check sign-in, network, and CLI version."
            )
        if "result" not in message:
            raise UsageError("Usage RPC returned no result.")
        return message["result"]

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        if self.proc.poll() is None:
            self.proc.terminate()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()


def fetch_snapshot(codex="codex", timeout=40):
    session = RpcSession(codex, timeout)
    try:
        session.send(
            {
                "id": 1,
                "method": "initialize",
                "params": {"clientInfo": {"name": "check_limits", "version": "1.0.0"}},
            }
        )
        session.receive(1)
        session.send({"method": "initialized"})
        session.send({"id": 2, "method": "account/rateLimits/read"})
        return session.receive(2)
    except (BrokenPipeError, OSError) as exc:
        raise UsageError(
            "Lost connection to Codex app-server; quota is unknown."
        ) from exc
    finally:
        session.close()


def number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def select_bucket(payload, limit_id):
    if not isinstance(payload, dict):
        raise UsageError("Usage response is not an object.")
    payload = payload.get("result", payload)
    if not isinstance(payload, dict):
        raise UsageError("Usage result is not an object.")
    buckets = payload.get("rateLimitsByLimitId") or {}
    bucket = buckets.get(limit_id) if isinstance(buckets, dict) else None
    if bucket is None:
        legacy = payload.get("rateLimits")
        if isinstance(legacy, dict) and (legacy.get("limitId") or "codex") == limit_id:
            bucket = legacy
    if not isinstance(bucket, dict):
        raise UsageError(
            f"No quota data for bucket {limit_id!r}; do not assume allowance is available."
        )
    return bucket


def validate_window(raw):
    if not isinstance(raw, dict):
        raise UsageError("Malformed quota window.")
    used, duration, reset = (
        raw.get("usedPercent"),
        raw.get("windowDurationMins"),
        raw.get("resetsAt"),
    )
    if not number(used) or used < 0 or not number(duration) or duration <= 0:
        raise UsageError("Quota percentage or window duration is missing or invalid.")
    if reset is not None and (not number(reset) or reset <= 0):
        raise UsageError("Quota reset timestamp is invalid.")
    return used, duration, reset


def normalize_window(raw, field, threshold, now):
    used, duration, reset = validate_window(raw)
    remaining = max(0, min(100, 100 - used))
    reset_utc = (
        dt.datetime.fromtimestamp(reset, dt.timezone.utc).isoformat() if reset else None
    )
    return {
        "field": field,
        "kind": {300: "five_hour", 10080: "weekly"}.get(duration, "other"),
        "duration_minutes": duration,
        "used_percent": used,
        "remaining_percent": remaining,
        "low": remaining <= threshold,
        "resets_at": reset,
        "resets_at_utc": reset_utc,
        "seconds_until_reset": max(0, math.ceil(reset - now)) if reset else None,
    }


def stop_condition(windows, target, window):
    if target is None:
        return None
    matching = [item for item in windows if item["kind"] == window]
    return {
        "window": window,
        "stop_at_remaining_percent": target,
        "reached": any(item["remaining_percent"] <= target for item in matching)
        if matching
        else None,
    }


def report(payload, limit_id="codex", target=None, window="five_hour", now=None):
    now = time.time() if now is None else now
    bucket = select_bucket(payload, limit_id)
    windows = []
    for field in ("primary", "secondary"):
        if bucket.get(field) is None:
            continue
        item = normalize_window(bucket[field], field, 0, now)
        del item["low"]
        windows.append(item)
    if not windows:
        raise UsageError("Server returned no quota windows; quota is unknown.")
    condition = stop_condition(windows, target, window)
    return {
        "status": "partial"
        if condition is not None and condition["reached"] is None
        else "ok",
        "source": "codex_app_server",
        "checked_at_utc": dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat(),
        "limit_id": limit_id,
        "windows": windows,
        "stop_condition": condition,
        "note": "Remaining allowance is not an exact token budget. Check between work steps.",
    }


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--codex", default=os.environ.get("USAGE_GUARD_CODEX_BIN", "codex")
    )
    parser.add_argument("--limit-id", default="codex")
    parser.add_argument("--timeout", type=float, default=40)
    parser.add_argument("--stop-at-remaining", type=float)
    parser.add_argument(
        "--window", choices=["five_hour", "weekly"], default="five_hour"
    )
    args = parser.parse_args()
    if not number(args.timeout) or args.timeout <= 0:
        parser.error("--timeout must be finite and positive")
    if args.stop_at_remaining is not None and (
        not number(args.stop_at_remaining) or not 0 <= args.stop_at_remaining <= 100
    ):
        parser.error("--stop-at-remaining must be between 0 and 100")
    return args


def main():
    args = parse_args()
    try:
        payload = fetch_snapshot(args.codex, args.timeout)
        result = report(payload, args.limit_id, args.stop_at_remaining, args.window)
        print(json.dumps(result, indent=2))
        return 0
    except (UsageError, OSError, ValueError, OverflowError) as exc:
        print(json.dumps({"status": "unknown", "error": str(exc)}))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"status": "interrupted"}))
        return 130


if __name__ == "__main__":
    sys.exit(main())
