# Activation and account setup

## Availability, invocation, and persistence

| What you want | What to configure |
| --- | --- |
| Make the workflow available to an agent | Install the skill in a discovery location or in that account's supported Skills surface |
| Use it for this task | Say `Use $check-limits`, `Use $usage-handoff`, or `Use $continuous-usage` |
| Stop work at a chosen remaining allowance | With check-limits active, say "continue until 30% of the five-hour allowance remains" |
| Let the agent select it when relevant | Keep implicit invocation enabled (the default) |
| Require handoff checks for multi-step local Codex tasks | Append the README's instruction snippet to global `AGENTS.md` |
| Require it only in one project | Append the snippet to that project's `AGENTS.md` |
| Enforce checks around every request | Requires a separately implemented host/runtime integration; these skills do not provide one |

Skill metadata is available for selection, and full instructions are loaded when selected. `allow_implicit_invocation: true` permits automatic selection; it does not mean always running. No daemon is installed.

## Main and secondary accounts on one computer

Skill code can be identical for both accounts. Credentials and quota are separate. The helper inherits the `CODEX_HOME` of the process that launches it; it does not infer an account from the open browser tab.

Use the installation prompt in the main profile. If managing separate CLI homes manually, explicitly select the appropriate directory when installing and running. For example, with a new main profile directory of your choice:

```sh
CODEX_HOME="$HOME/.codex-main" codex login
CODEX_HOME="$HOME/.codex-main" codex
```

Complete the browser sign-in with the intended main account. Install the skills in that session and place default guidance in that profile's `AGENTS.md`. Do not replace an existing main profile or copy authentication files between accounts. If you already have a main profile, use its existing directory instead of creating another.

For a direct diagnostic from the cloned repository:

```sh
CODEX_HOME="$HOME/.codex-main" python3 skills/usage-handoff/scripts/usage_guard.py
```

Confirm the runtime sign-in separately before trusting the percentages. The output intentionally omits account identifiers and credentials.

## ChatGPT Work on another account/device

Where supported, use **Plugins → Skills → Add → Upload from your computer** (or the plugin uploader presented by your app) on the main account to import `skills-plugin.zip` from the latest release for all three skills, or `check-limits-plugin.zip` for only the silent limit-checking skill. These include plugin manifests. The individual raw skill ZIPs do not satisfy plugin archive uploaders. Account and workspace settings control availability. If your account has no upload surface, a GitHub URL by itself does not install an account-level skill.

The Work execution environment must also expose an authenticated usage reader or be able to run the bundled script against a signed-in Codex runtime. Uploading the skill does not create that capability. Do not paste account access tokens into chat, the skill, or GitHub to bridge this gap.

Add the README's monitoring guidance to supported persistent/custom instructions for that surface. If a cloud task cannot access local files or your local Codex home, it cannot use your local setup automatically. In that case the skill reports monitoring unavailable and can still write a handoff when you explicitly request one, but cannot truthfully trigger it from an unknown quota.

## Default monitoring versus continuous work

Default handoff monitoring saves progress and yields when low. It does not imply authorization to wait, schedule a task, switch accounts, purchase credits, or continue unrelated work.

Continuous mode is requested per task. It saves progress before sleeping and checks live usage before resuming. Low weekly allowance stops it. If the app or host cannot preserve the running task, use the saved handoff to resume manually after the reset.

## Official documentation

- [Skill discovery and invocation](https://learn.chatgpt.com/docs/build-skills)
- [Global and project AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Authentication](https://learn.chatgpt.com/docs/auth)
- [ChatGPT skill installation and workspace availability](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)
