# Usage helper

The handoff and continuous-work skills include an identical, independently installable `scripts/usage_guard.py`.

`check-limits` instead bundles a read-only `scripts/check_limits.py`. Run it without options for agent-facing JSON, or with `--stop-at-remaining 30 --window five_hour` to evaluate a task's stop condition. `--window weekly` targets the weekly window. It exits 0 for valid data, including a reached threshold; inspect `stop_condition.reached`. A missing target window yields `status: partial` and `reached: null`. It never writes handoffs, waits, or adds user-visible status messages by itself.

From either skill directory:

```sh
python3 scripts/usage_guard.py
python3 scripts/usage_guard.py --threshold 7 --limit-id codex
# Save a handoff before waiting:
python3 scripts/usage_guard.py --wait --max-wait-seconds 21600
```

| Exit code | Meaning |
| --- | --- |
| `0` | Reported windows are above threshold |
| `2` | Handoff required; inspect `wait_status` if waiting stopped |
| `1` | Usage unavailable or invalid |
| `130` | Interrupted |

The helper starts `codex app-server`, completes initialization, and requests `account/rateLimits/read`. It starts no model conversation and does not send an inference request. It does not create or populate a handoff: the agent must do that with the task's context.

`CODEX_HOME` selects the runtime's configuration/sign-in directory. `USAGE_GUARD_CODEX_BIN` selects a Codex executable. `--input response.json` normalizes a saved RPC response offline and cannot be combined with `--wait`. Offline data is labeled `source: offline_input` and is not live quota.

Waiting sleeps in chunks of at most 60 seconds with stderr heartbeats. Run it in an execution tool that yields while the process runs. It fetches fresh quota after the server's reset timestamp plus 15 seconds. The default total wait budget is six hours, including subsequent reset cycles. Weekly/other low windows, unknown usage, missing/stale resets, and a reset beyond the wait budget stop the workflow. A host may terminate the process or task; the handoff remains the recovery path.

Choose the metered bucket applicable to the task. The default is `codex`; a healthy bucket does not establish that all buckets are healthy. Missing windows must be reported as unavailable. Percentages are not an exact remaining-token budget.
