# Development process

How work happens in this repo today. This page changes when the practice changes; the
reasons behind it are in the [decision records](decisions/), which never change.

## Division of labour

| Who | Writes | Examples |
| --- | --- | --- |
| Me | The scientific core: everything labelled `human-core` | Models, backtest, leakage rules, evaluation protocol, model explainers |
| AI agent (Claude Code) | Infrastructure, after I confirm each decision | Project setup, CI, ingestion plumbing, dashboard wiring |
| Both | Review | The agent reviews my code; I review and merge everything |

On `human-core` issues the agent explains concepts, proposes tests and reviews, but does not
write the implementation. Every pull request has an **AI involvement** section saying who
wrote what, and a **What I learned** section.

## The workflow

Every change, however small, takes the same path ([ADR 0003](decisions/0003-development-workflow.md)):

1. **Issue:** why the change is needed and when it is done, in a stage milestone.
2. **Branch** named after the issue, e.g. `feat/12-entsoe-prices`.
3. **Commits:** messy is fine; they are squashed later.
4. **Pull request** using the template, titled `type(area): summary` (Conventional Commits).
5. **CI** runs the checks on a clean Linux machine. Red means fix on the branch and push again.
6. **Review:** I read the diff ("Files changed") and fill in what I learned.
7. **Squash-merge:** the PR becomes one commit on `main`; the branch is deleted.

## Guardrails

Three layers, each catching what the one before can miss:

| Layer | What it does | Configured in |
| --- | --- | --- |
| Local checks | pre-commit runs ruff and file-hygiene checks on every commit; a hook runs ruff on every Python file the agent edits | `.pre-commit-config.yaml`, `.claude/settings.json`, `.claude/hooks/` |
| Agent permissions | The agent may run checks and read-only git/gh freely; every git or gh write needs my approval; `.env` is never read. Each rule covers both shell tools (Bash and PowerShell) | `.claude/settings.json` |
| GitHub | CI must be green and changes must come through a PR; no force pushes to `main`, for anyone | `.github/workflows/ci.yml`, ruleset on `main` |

Permission rules match command text, so unusual variants can slip past them. That is why
the GitHub layer exists, and why a git-guard hook is planned
([issue #7](https://github.com/PrietoPeral/de-power-forecast/issues/7)).

## Working with the agent

- **Plan first:** each issue starts in plan mode. For infrastructure the agent proposes a
  plan; for `human-core` work it writes a learning brief (concepts, pitfalls, test cases).
- **Output style:** *Learning* for `human-core` sessions (the agent leaves parts for me to
  write), *Explanatory* for infrastructure.
- **Briefing:** [`AGENTS.md`](../AGENTS.md), kept to about 20 lines on purpose
  ([ADR 0004](decisions/0004-ai-assisted-development-setup.md)).
- **Context hygiene:** only the skills and tools this project needs are active; my personal
  configuration stays out of the repo.
- **Memory:** the agent's own notes hold my working preferences only; project facts live
  here in the repo.
- **New capabilities** (skills, subagents, MCP servers) are added when a concrete need
  appears, not up front.

## Lessons learned

Notable moments where something went wrong or was caught. Newest first.

| Date | What happened | How it was caught | What changed |
| --- | --- | --- | --- |
| 2026-12-10 | The agent's permission rules were written only for its Bash tool; on Windows it also runs commands through a PowerShell tool, where a `git push` would not have asked for approval | Checking the Claude Code docs during the review before applying the rules | Every rule exists for both tools; the git-guard hook must match both |
| 2026-12-07 | A setup script waiting for Enter before merging suggested a command to open the PR; typed into that prompt and confirmed, it would have counted as "merge" | I asked why the command did not run | Scripts say "click the link, type nothing here" at merge prompts |
| 2026-12-07 | A setup script could not be re-run after I stopped it halfway: it tried to create a branch that already existed | Stopping the script to check a file I was unsure about | Script steps check what already exists, so a stopped script can be restarted |
| 2026-12-07 | The agent's first hook ran the formatter before the linter's fixes, leaving a blank line where an import was removed | Testing the hook with sample input before using it | Fix first, then format; hooks are tested before they are trusted |
| 2026-12-07 | The agent's setup scripts kept running after a failed `git push`, because PowerShell only stops on its own errors | The agent re-reading its scripts before handing them over | Scripts also stop when git, gh or uv fail |
| 2026-12-07 | The rewritten README stayed UTF-16: the agent's file tool kept the old encoding | The build failed with "not valid UTF-8" | Converted at byte level; output is checked, not assumed |
| 2026-12-07 | The agent proposed Python 3.12 from habit; no library required it | Checking every planned library against PyPI | Python 3.14, verified ([ADR 0002](decisions/0002-python-toolchain.md)) |
