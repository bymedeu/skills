# Usage helper

Both skills include an identical, independently installable `scripts/usage_guard.py`.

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
