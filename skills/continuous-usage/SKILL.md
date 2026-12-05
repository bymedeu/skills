---
name: continuous-usage
description: For explicitly requested continuous work, checkpoint near 5% remaining and wait for a five-hour allowance reset before resuming the same task.
---

# Continue across a five-hour reset

Use this workflow only when the user requests continuous work or explicitly asks to wait through usage resets. Activation does not authorize unrelated tasks, deployments, spending, or bypassing limits. Work toward the existing objective; stop when it is complete or the user cancels.

Check usage at the start and between substantial phases (about every five minutes while working, more often below 10%). Run this skill's bundled reader:

```sh
python3 <skill-dir>/scripts/usage_guard.py
```

`<skill-dir>` is this skill's actual installed directory. The script uses the current host's Codex ChatGPT sign-in and `CODEX_HOME`; `USAGE_GUARD_CODEX_BIN` can select an executable. A provided authenticated usage tool can replace it. Missing authentication or data means usage is unknown, not zero or full. Report unavailable monitoring and stop this waiting workflow instead of retrying indefinitely. Do not inspect or export tokens.

At or below 5% remaining in either window, save a handoff **before waiting**. Write `handoff.md` in the active project, preserving existing unrelated content, or post the full handoff in chat if files are unavailable. Include the objective, constraints/authorization, progress, changed files and branch, validation, next steps, running jobs, and checked quota/reset timestamps. Exclude secrets. In ephemeral storage, also make the handoff available in chat. If `usage-handoff` is available, its detailed handoff guidance applies; this skill also works on its own.

Read returned window durations, not primary/secondary labels: 300 minutes = five hours, 10080 = weekly. Select the bucket applicable to the task (default `codex`, overridable with `--limit-id`). Report missing windows. Percentages do not imply an exact remaining token budget.

## Wait and resume

1. If the weekly window, or another window, is at or below 5%, save the handoff and yield with its reset time. Do not wait a week by default. A five-hour reset cannot resolve it.
2. If only the five-hour window is low and it has a future reset timestamp, tell the user the reset time and saved handoff location. Start the following helper in a yielding/background-capable execution tool:

   ```sh
   python3 <skill-dir>/scripts/usage_guard.py --wait
   ```

   Pass any threshold/bucket overrides consistently. Default wait budget is six hours, configurable using `--max-wait-seconds`. The process sleeps in chunks of at most 60 seconds with stderr heartbeats; it makes no inference requests and fetches fresh quota after the reset plus 15 seconds. Use short tool yields and poll pending processes at intervals no longer than 60 seconds, respecting the host's supported execution lifecycle and keeping the user informed without repeatedly checking the usage endpoint. Use native interruptible wait tools instead if no background process is available. Do not busy-poll or repeatedly send model requests solely to keep a session alive. The host may still bill any actual agent turns.
3. Resume only after a **fresh** read shows every reported window above the threshold. A clock timestamp alone is insufficient. If waiting returns exit 2, inspect `wait_status`: stop on exhausted weekly/other windows, a missing/stale reset, or maximum wait exceeded. Exit 1 means usage unavailable; preserve the handoff and yield. Do not restart a failed wait in an unbounded retry loop.
4. On resume, read the handoff, inspect changed project state and running jobs, then continue the same authorized task. Refresh the handoff if another low-usage checkpoint is reached.

An explicit stop/pause from the user overrides continuous mode: interrupt the helper and leave the handoff. Never initiate new work after cancellation.

Skills cannot guarantee background execution, wake-up, or continuation after the app closes, the host suspends, or the server refuses agent turns at quota exhaustion. If the runtime cannot maintain a wait and resume this turn, state that limitation, provide the reset time and resume instruction, and yield with the saved handoff. Do not claim a timer is running unless a supported process or timer was actually started. Do not schedule recurring tasks unless separately requested.
