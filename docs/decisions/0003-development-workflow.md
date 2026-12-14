# 0003 – Development workflow setup

Status: Accepted (2026-12-14)

## Context
Project development needs a workflow, both for working in teams and for organizing more
complex projects.

The question remains: why does a solo project need a workflow? The answer has two parts.
Firstly, the aim is to learn the workflow, to be able to integrate better into development
teams later. Secondly, coworking with AI assistants needs a clear workflow and project
organisation, both to be able to use AI most effectively and to still understand what is
going on.

## Decision
A change is only integrated by opening a pull request on an issue. `git push` directly to
`main` gets rejected due to a ruleset on `main`. Changes are integrated following this
workflow:

1. An issue describing why the change is done.
2. Create a new branch on which the changes are committed.
3. Create a pull request using the GitHub workflow.
4. Run CI on a clean Linux machine (makes sure the code can run on a fresh machine); only
   CI-checked code gets added.
5. Review the PR (both human and AI assistant).
6. Squash merge into the `main` branch (`main` gets one orderly commit, so unordered stages
   and commits are sorted into orderly additions on `main`).

## Alternatives considered
- No workflow at all (commit directly to `main`): probably enough just for this project,
  but no learning happening; no review point, no documentation of why a decision was made.
- Requiring an approving review: not possible for solo projects.
- Merge commit or rebase merge: individual commits would be integrated into `main` or branch
  history would be kept; untidy commits might not provide much useful information compared
  to well-documented PRs.
- Dependabot and issue forms: added later if needed.

## Consequences
- Future work **has** to use this workflow.
- **+** `git push` to `main` gets rejected.
- **−** Every change, even a typo, needs an issue, a branch, a PR etc., following the whole
  chain.
- **−** There is no shortcut, for example in case of an emergency and/or urgent fix.

## Comments
This ADR content was 100% human-created; the wording is entirely human, only the formatting
was done by machine.
