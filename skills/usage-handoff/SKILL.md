---
name: usage-handoff
description: Check five-hour and weekly account allowance and save a resumable handoff at 5% remaining. Use when asked to monitor quota, protect work near a usage limit, or check remaining usage.
---

# Usage and handoff

When activated for a task, check at the start, between substantial phases, and before starting expensive work. During active work, aim for a check about every five minutes; near 10% remaining, check between smaller steps. These are agent checkpoints, not a background monitor or a guarantee of intercepting a limit during one long request.

## Read usage

Use a provided authenticated usage tool if available. Otherwise run the bundled script using its actual skill directory (replace `<skill-dir>` below):

```sh
python3 <skill-dir>/scripts/usage_guard.py
```

It uses `codex app-server` and the current host's Codex sign-in, respects `CODEX_HOME`, and never reads or exports credential files. `USAGE_GUARD_CODEX_BIN` selects another Codex executable. Exit codes: 0 = above threshold, 2 = handoff needed, 1 = usage unavailable. A live result is `source: codex_app_server`; an offline fixture is not current usage.

Identify five-hour and weekly windows by durations of 300 and 10080 minutes, not their primary/secondary position. Default to the `codex` bucket; use `--limit-id` if the task is known to use a different metered bucket. Never combine unrelated buckets or claim account-wide safety from one bucket. Report the checked time, remaining percentages, reset times in the user's timezone, and missing windows explicitly. Do not equate allowance percentages with a remaining token count.

If the CLI, authentication, network, or rate-limit data is unavailable, state that monitoring is unavailable. Do not hunt through credential files, invent usage, or loop on authentication errors. This skill does not grant access to ChatGPT's sign-in. Work mode needs a signed-in local Codex runtime or an authenticated usage tool exposed to the agent.

## At or below 5% remaining

Apply the inclusive threshold to either returned window (and conservatively to any other returned window). A user-specified threshold overrides 5% via `--threshold`. Finish only the minimum safe checkpoint of an in-progress operation, then stop starting substantial work and save the handoff immediately.

Write `handoff.md` in the active project, or the user's chosen destination. Read an existing file first and preserve unrelated content; update this task's section or append a dated section. If the project is not writable or no file destination fits, write the complete handoff in chat. For ephemeral/cloud storage, include the handoff in chat or provide an accessible file link too. Follow existing project guidance; do not commit or publish the handoff without authorization.

Capture enough for a fresh agent to resume:

- User objective, acceptance criteria, constraints, and granted authorizations.
- Completed work and current state, including project path, branch/worktree when relevant, changed files, and existing user edits.
- Validation actually performed and its results; unresolved failures or uncertainty.
- Next concrete steps, useful commands, pending approvals, and running processes/jobs that must not be duplicated.
- Timestamp and quota snapshot, reset times, and the reason for stopping.

Exclude secrets. Preserve unsaved work where feasible and do not claim a file was created unless the write succeeded. End with a short resume instruction. If the user has requested continuous work, follow the activated continuous-usage instructions after saving; otherwise present the handoff and yield. Weekly allowance does not refill at the five-hour reset.
