# 0004 – AI-assisted development setup

Status: Accepted (2026-12-07)

## Context
The project is built together with Claude Code, an AI coding agent. Learning is the main goal, so the
human has to understand all of the code and write the scientific core. The repo
should state honestly what was AI-written. The agent forgets everything between sessions
and follows written instructions only most of the time, so rules that must always hold
cannot rely on instructions alone.

## Decision
- **A short, tool-agnostic briefing in `AGENTS.md`** (about 20 lines): commands, layout, and
  the non-negotiable rules (UTC, no leakage, no secrets, `human-core`, no git writes).
  Style rules are left out because ruff enforces them; architecture is left out because the
  code shows it.
- **Rules that must always hold are enforced by the tool, not stated as advice.**
  `.claude/settings.json` lets the agent run the checks and read-only git/gh commands, makes
  every git or gh write ask for approval, and denies reading `.env`. Every rule exists twice,
  for the Bash tool and for the PowerShell tool, because on Windows the agent runs commands
  through both and a `Bash(...)` rule does not cover PowerShell. A PostToolUse hook runs
  ruff on every Python file the agent edits and reports unfixable problems back to it. The
  ruleset on `main` (ADR 0003) is the final, server-side backstop.
- **Division of labour:** issues labelled `human-core` are implemented by the human; the
  agent explains, proposes tests and reviews. Every PR states the AI involvement.
- **Agent memory holds personal working preferences only;** facts about the project live in
  the repo, where every reader and every agent can see them.
- **Personal agent configuration** (which skills and plugins are active) stays out of the
  public repo: in the git-ignored `.claude/settings.local.json`, and for plugins installed
  through the Claude app, in the app's own settings (the local file does not reach those).
  Unrelated private context should not load here.
- **Skills, subagents and MCP servers are added when a concrete need appears.**

## Alternatives considered
- A long `CLAUDE.md` with architecture and style guides: costs context in every session and
  tends not to improve results; most of it is enforced or visible elsewhere.
- Rules written only in the briefing: the agent usually follows them, but not reliably.
- No disclosure of AI involvement: simpler, but hides exactly what this repo is meant to show.

## Consequences
- **+** Anyone using Claude Code in this repo gets the same rules and checks.
- **+** The repo is an honest record of what was written by whom.
- **−** Every git or gh write needs a manual approval.
- **−** Permission rules match command text, so variants (e.g. `git -C . push`) can slip through.
  The ruleset on `main` covers the worst case; a PreToolUse git-guard hook is planned
  (written by the human, [issue #7](https://github.com/PrietoPeral/de-power-forecast/issues/7)).
