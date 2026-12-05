# Skills

[![Tests](https://github.com/bymedeu/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/bymedeu/skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A small collection of [Agent Skills](https://agentskills.io) for repeatable agent workflows. Each skill is self-contained, with instructions and supporting scripts where needed.

## Available skills

| Skill | Purpose |
| --- | --- |
| [check-limits](skills/check-limits) | Read account allowance silently as JSON for the agent; follow task budgets such as "continue until 30% of the five-hour allowance remains." |
| [usage-handoff](skills/usage-handoff) | Check five-hour and weekly account allowance; save `handoff.md` or a chat handoff at **5% remaining or below**. |
| [continuous-usage](skills/continuous-usage) | When explicitly requested, save a handoff, wait for a five-hour reset, verify fresh quota, and resume the same task. |

These skills target ChatGPT-backed Codex runtimes. Low weekly allowance causes a handoff and stop under the handoff/continuous workflows; a five-hour reset cannot replenish the weekly window.

## Install

In the Codex account/profile where you want these skills, ask:

```text
Use $skill-installer to install these skills:
https://github.com/bymedeu/skills/tree/main/skills/check-limits
https://github.com/bymedeu/skills/tree/main/skills/usage-handoff
https://github.com/bymedeu/skills/tree/main/skills/continuous-usage
```

New skills should be discovered automatically; restart Codex if they do not appear. Installation does not start a monitor or a continuous-work session.

For a fresh manual local installation:

```sh
gh repo clone bymedeu/skills
mkdir -p "$HOME/.agents/skills"
cp -R skills/skills/check-limits "$HOME/.agents/skills/"
cp -R skills/skills/usage-handoff "$HOME/.agents/skills/"
cp -R skills/skills/continuous-usage "$HOME/.agents/skills/"
```

Inspect existing folders before updating them. `~/.agents/skills` is the documented user-level discovery location. For profile-specific installation, use Skill Installer in that profile; its destination is `$CODEX_HOME/skills` (or `~/.codex/skills` if unset). For one project only, put skill folders in that project's `.agents/skills/`. Avoid duplicate installations with the same skill names.

### ChatGPT Work and another account

On eligible accounts, use **Plugins → Skills → Add → Upload from your computer** (or the plugin archive uploader shown by your app), then upload **[skills-plugin.zip](https://github.com/bymedeu/skills/releases/latest/download/skills-plugin.zip)** for all three skills, or **[check-limits-plugin.zip](https://github.com/bymedeu/skills/releases/latest/download/check-limits-plugin.zip)** for only the silent limit-checking skill. Both use `skills/<name>/SKILL.md` with portable and Codex compatibility manifests. Availability depends on your account and workspace. Install separately on your main account; local installation does not establish an account-level ChatGPT installation.

The individual `usage-handoff.zip` and `continuous-usage.zip` files are raw standalone skill archives. Do not use them in an uploader that asks for plugin content or `.codex-plugin/plugin.json`; use `skills-plugin.zip` there.

The Work environment still needs a reachable, signed-in Codex runtime or an authenticated usage tool exposed to the agent. Uploading a skill does not grant account usage access. Code can be reused across accounts; credentials and quota remain separate. See [account setup and activation](docs/activation.md).

## Use

Give the agent a quota-bounded task:

```text
Continue this task until you have 30% of the five-hour allowance remaining.
```

With `check-limits` installed and selected, this means stop at **30% remaining or below**. It reads JSON silently, checks between work steps, and does not add routine usage footers. A request to stop at 30% **used** means 70% remaining instead. An in-flight request may cross the threshold, so this is not an exact percentage guarantee.

To make silent checks a local default, add this to global `AGENTS.md`:

```md
Load check-limits for multi-step tasks and when I ask about limits or give a
remaining-allowance target. Read quota silently for agent decisions; do not show
routine usage updates. If I say "continue until you have 30% of the five-hour
limit", stop at 30% remaining or below. Reuse fresh quota reads from other skills.
```

Protect progress during a task:

```text
Use $usage-handoff while implementing this feature.
```

Authorize waiting across a reset:

```text
Use $continuous-usage to keep working on this task. Save a handoff at 5% remaining,
wait for the five-hour reset, and resume after checking fresh usage.
```

### Enable handoff monitoring by default

Append the following to your global Codex guidance, `${CODEX_HOME:-$HOME/.codex}/AGENTS.md`, preserving existing instructions:

```md
## Usage handoff

For every multi-step task, load and follow the installed usage-handoff skill.
Check allowance at the start, between substantial phases, and before expensive work.
At 5% remaining or below in either reported window, save handoff.md in the active
project, or write the complete handoff in chat, then yield.
If usage cannot be read, report monitoring unavailable; do not invent a quota.
Only wait through a reset when I explicitly request continuous work, using
continuous-usage. Otherwise, stop after the handoff.
```

If global `AGENTS.override.md` exists, it takes precedence over global `AGENTS.md`. Use a project `AGENTS.md` to limit the default to one project. For ChatGPT Work, put equivalent guidance in that surface's supported persistent/custom instructions after installing the skill.

Automatic skill selection is allowed by default. It is not an always-running process or a guarantee of invocation. Persistent instructions request the workflow on each relevant task; they do not intercept every model request.

## Requirements and behavior

- Python 3.9+ and a recent Codex CLI signed in with ChatGPT on the execution host, or an equivalent authenticated usage tool.
- Network access from that environment to the Codex backend. A sandbox may require the host's normal authorized network mechanism.
- For waiting: a runtime that can preserve a yielding/background process. Skills cannot guarantee wake-up after the app closes or continuation after the host stops a task.

The bundled helper calls the documented `account/rateLimits/read` app-server method. Codex manages authentication and refresh; the helper does not read authentication files or export tokens. A usage check does not send an inference request.

Windows are identified by their duration, not primary/secondary position: 300 minutes for five hours, 10080 for a week. Missing windows remain unknown. The default metered bucket is `codex`; other buckets can be selected explicitly. Remaining allowance is `100 - usedPercent`, **not an exact remaining-token budget**.

The agent checks at task checkpoints and writes the handoff using its task context. A single large request can exhaust allowance between checks. Continuous mode saves progress before sleeping and verifies fresh quota afterward. It stops on low weekly allowance, unavailable usage, missing/stale reset times, or wait-budget exhaustion. Actual agent turns during waiting may still consume allowance.

See [helper reference](docs/helper.md) for commands, exit codes, and wait behavior.

## Development

```sh
python3 -m unittest discover -s tests -v
python3 scripts/build_dist.py
```

Tests simulate quota responses, the RPC protocol, and reset waiting. They do not use live account access. Release archives contain code and instructions only. Keep the two helper copies identical so each skill is independently installable. Contributions should include a focused behavioral test for quota or waiting changes.

Never commit credentials, personal usage snapshots, or task handoffs.

## References and license

Layout informed by [Anthropic's skills repository](https://github.com/anthropics/skills) and [OpenAI's skills catalog](https://github.com/openai/skills). OpenAI's catalog now points to its [plugins repository](https://github.com/openai/plugins) for new distribution examples. The instructions and helper code here are original.

- [Build skills](https://learn.chatgpt.com/docs/build-skills)
- [Global and project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)
- [Codex app-server protocol](https://learn.chatgpt.com/docs/app-server)

[MIT](LICENSE) © 2026 bymedeu.
