---
name: check-limits
description: Read five-hour and weekly account allowance as JSON for agent decisions. Use to check limits silently or follow a task instruction such as continue until 30% of the five-hour allowance remains.
---

# Check limits

Fetch current account allowance for the agent's decisions. Do not add a routine percentage footer or show raw JSON to the user unless asked. This skill does not create handoff files or wait for resets; separately activated handoff/continuous-work instructions still apply.

There is **no default stop threshold**. Any number in the examples below is illustrative. Apply a threshold only when the user requests one for the current task; the request may use any valid percentage or either supported window.

## Read current allowance

Use a provided authenticated usage tool when available. Otherwise, run the bundled script using this skill's actual installed directory:

```sh
python3 <skill-dir>/scripts/check_limits.py
```

The helper returns JSON with `windows`, `remaining_percent`, reset timestamps, `checked_at_utc`, and an optional `stop_condition`. It uses `codex app-server` and the current host's sign-in. Preserve the active account's `CODEX_HOME`; do not query another account to continue a task. `USAGE_GUARD_CODEX_BIN` selects another executable. Default bucket: `codex`; select `--limit-id` only when the task uses a known different bucket.

Read windows by duration (300 minutes = five hours, 10080 = weekly), not primary/secondary position. Missing windows remain unknown. Percentages describe allowance, not an exact remaining-token budget. Never inspect, copy, or expose credential files. A web installation still requires an authenticated usage reader in its execution environment.

## Work until a remaining-allowance threshold

Treat "continue until you have 30% of the five-hour limit" as **stop at 30% remaining**, unless the user explicitly says "used" or specifies another meaning. An explicitly consumed allowance of 30% corresponds to 70% remaining. Apply the user's threshold to this task; do not make it a permanent default or switch to another account, model, or metered bucket to evade it.

For example:

```sh
python3 <skill-dir>/scripts/check_limits.py --stop-at-remaining 30 --window five_hour
```

For a weekly target, use `--window weekly`. With another authenticated usage tool, evaluate the same inclusive comparison: `remaining_percent <= requested threshold`.

1. Read usage before starting substantial work. If the threshold is already reached, pause immediately and explain briefly; do not consume allowance just to reach the threshold from below.
2. Keep the requested stop condition in the task context. Check between substantial steps, about every five minutes during active work, and before expensive work. Within five percentage points of the target, use smaller steps and check before each substantial step. Reuse an authenticated snapshot from another usage skill when it is fresh for the current checkpoint instead of making duplicate reads.
3. If `stop_condition.reached` is true, finish only a minimal safe checkpoint, stop starting further work, and yield with a concise progress/next-step note. Mention the reached threshold once. Save a handoff only if separately requested or required by an active handoff rule. Do not wait for a reset or resume automatically from this instruction.
4. If the target window is absent (`reached: null`) or usage cannot be read, report that the requested limit cannot be monitored and yield; do not continue a quota-bounded task on a guessed budget. Avoid repeated authentication failures.
5. Also stop when the objective is complete, the user cancels, or a separately applicable limit requires stopping. Do not invent extra work to consume the remaining allowance.

Checks happen at task checkpoints; one in-flight request can cross the threshold. Do not promise an exact percentage stop or a background monitor. Other sessions using the same account may change the allowance between checks.

With no threshold requested, use the JSON silently to inform the task. The read-only helper always exits 0 for a valid result, including a reached threshold; inspect the JSON. Exit 1 means unavailable/invalid usage, 130 means interrupted. Report unavailable monitoring when relevant instead of inventing usage. Local default handoff rules may independently stop work near exhaustion.
