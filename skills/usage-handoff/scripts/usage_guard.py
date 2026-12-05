#!/usr/bin/env python3
"""Read quota through Codex's authenticated app-server, without handling tokens."""

import argparse
import datetime as dt
import json
import math
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time


class UsageError(Exception):
    pass


def fetch_snapshot(codex="codex", timeout=40):
    try:
        proc = subprocess.Popen(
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
    messages = queue.Queue()

    def reader():
        for line in proc.stdout:
            try:
                messages.put(json.loads(line))
            except json.JSONDecodeError:
                continue
        messages.put(None)

    threading.Thread(target=reader, daemon=True).start()
    deadline = time.monotonic() + timeout

    def send(message):
        proc.stdin.write(json.dumps(message) + "\n")
        proc.stdin.flush()

    def receive(request_id):
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise UsageError("Usage request timed out; quota is unknown.")
            try:
                message = messages.get(timeout=remaining)
            except queue.Empty as exc:
                raise UsageError("Usage request timed out; quota is unknown.") from exc
            if message is None:
                raise UsageError("Codex app-server exited before returning usage.")
            if message.get("id") != request_id:
                continue
            if "error" in message:
                code = message["error"].get("code", "unknown")
                raise UsageError(
                    f"Usage RPC failed (code {code}). Check sign-in, network, and CLI version."
                )
            if "result" not in message:
                raise UsageError("Usage RPC returned no result.")
            return message["result"]

    try:
        send(
            {
                "id": 1,
                "method": "initialize",
                "params": {"clientInfo": {"name": "usage_guard", "version": "1.0.0"}},
            }
        )
        receive(1)
        send({"method": "initialized"})
        send({"id": 2, "method": "account/rateLimits/read"})
        return receive(2)
    except (BrokenPipeError, OSError) as exc:
        raise UsageError(
            "Lost connection to Codex app-server; quota is unknown."
        ) from exc
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()


def number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def normalize(payload, threshold=5, limit_id="codex", now=None):
    now = time.time() if now is None else now
    if not isinstance(payload, dict):
        raise UsageError("Usage response is not an object.")
    if "result" in payload:
        payload = payload["result"]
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
    windows = []
    for field in ("primary", "secondary"):
        raw = bucket.get(field)
        if raw is None:
            continue
        if not isinstance(raw, dict):
            raise UsageError("Malformed quota window.")
        used, duration, reset = (
            raw.get("usedPercent"),
            raw.get("windowDurationMins"),
            raw.get("resetsAt"),
        )
        if not number(used) or used < 0 or not number(duration) or duration <= 0:
            raise UsageError(
                "Quota percentage or window duration is missing or invalid."
            )
        if reset is not None and (not number(reset) or reset <= 0):
            raise UsageError("Quota reset timestamp is invalid.")
        kind = {300: "five_hour", 10080: "weekly"}.get(duration, "other")
        remaining = max(0, min(100, 100 - used))
        windows.append(
            {
                "field": field,
                "kind": kind,
                "duration_minutes": duration,
                "used_percent": used,
                "remaining_percent": remaining,
                "low": remaining <= threshold,
                "resets_at": reset,
                "resets_at_utc": dt.datetime.fromtimestamp(
                    reset, dt.timezone.utc
                ).isoformat()
                if reset
                else None,
                "seconds_until_reset": max(0, math.ceil(reset - now))
                if reset
                else None,
            }
        )
    if not windows:
        raise UsageError("Server returned no quota windows; quota is unknown.")
    low = [window for window in windows if window["low"]]
    unsupported_low = any(window["kind"] != "five_hour" for window in low)
    waitable = (
        bool(low)
        and not unsupported_low
        and all(window["resets_at"] and window["resets_at"] > now for window in low)
    )
    action = "handoff" if low else "continue"
    if low and waitable:
        action = "handoff_then_wait_if_requested"
    return {
        "status": "ok",
        "checked_at_utc": dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat(),
        "source": "codex_app_server",
        "limit_id": limit_id,
        "threshold_percent": threshold,
        "windows": windows,
        "handoff_required": bool(low),
        "action": action,
        "wait_until": max(window["resets_at"] for window in low) if waitable else None,
        "note": "Quota percentages are not an exact remaining-token budget.",
    }


def wait_for_reset(fetch, threshold, limit_id, max_wait, buffer_seconds=15):
    """Return only after a fresh snapshot is healthy, or a bounded stop condition."""
    deadline = time.monotonic() + max_wait
    while True:
        result = normalize(fetch(), threshold, limit_id)
        if not result["handoff_required"]:
            return result
        target = result["wait_until"]
        if target is None:
            result["wait_status"] = "stopped_weekly_other_or_missing_future_reset"
            return result
        delay = target + buffer_seconds - time.time()
        remaining = deadline - time.monotonic()
        if delay > remaining or remaining <= 0:
            result["wait_status"] = "stopped_max_wait"
            return result
        # Heartbeats let the invoking tool yield frequently; no inference requests are made.
        while delay > 0:
            print(
                json.dumps({"event": "waiting", "seconds_remaining": math.ceil(delay)}),
                file=sys.stderr,
                flush=True,
            )
            time.sleep(min(60, delay))
            delay = target + buffer_seconds - time.time()
        # Never infer a replenishment from the clock alone. Fetch again.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--codex", default=os.environ.get("USAGE_GUARD_CODEX_BIN", "codex")
    )
    parser.add_argument("--threshold", type=float, default=5)
    parser.add_argument("--limit-id", default="codex")
    parser.add_argument("--timeout", type=float, default=40)
    parser.add_argument(
        "--input",
        type=Path,
        help="Normalize a saved RPC response offline; never used with --wait",
    )
    parser.add_argument(
        "--wait",
        action="store_true",
        help="Wait for five-hour reset, then verify fresh usage; save a handoff first",
    )
    parser.add_argument("--max-wait-seconds", type=float, default=21600)
    args = parser.parse_args()
    if not math.isfinite(args.threshold) or not 0 <= args.threshold < 100:
        parser.error("--threshold must be between 0 and 100 (exclusive of 100)")
    if (
        not math.isfinite(args.timeout)
        or args.timeout <= 0
        or not math.isfinite(args.max_wait_seconds)
        or args.max_wait_seconds <= 0
    ):
        parser.error("timeouts must be finite and positive")
    if args.input and args.wait:
        parser.error("--wait requires live usage, not --input")
    try:
        fetch = lambda: fetch_snapshot(args.codex, args.timeout)
        if args.wait:
            result = wait_for_reset(
                fetch, args.threshold, args.limit_id, args.max_wait_seconds
            )
        else:
            payload = json.loads(args.input.read_text()) if args.input else fetch()
            result = normalize(payload, args.threshold, args.limit_id)
            if args.input:
                result["source"] = "offline_input"
        print(json.dumps(result, indent=2))
        return 2 if result["handoff_required"] else 0
    except (UsageError, OSError, ValueError, OverflowError) as exc:
        print(
            json.dumps(
                {"status": "unknown", "action": "report_unavailable", "error": str(exc)}
            )
        )
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"status": "interrupted", "action": "use_saved_handoff"}))
        return 130


if __name__ == "__main__":
    sys.exit(main())
