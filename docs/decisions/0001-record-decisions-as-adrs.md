# 0001 – Record decisions as ADRs

Status: Accepted (2026-12-07)

## Context
This is a learning project, published so that others can follow not only the code but the
reasoning behind it. Many decisions are made in conversation, with an AI assistant or with
myself, and are lost unless written down next to the code they shape.

## Decision
Significant decisions are recorded as short Architecture Decision Records (ADRs) in
`docs/decisions/`, following Michael Nygard's format: Context, Decision, Alternatives
considered, Consequences. Files are numbered in order (`NNNN-short-title.md`) and never
renumbered.

An accepted ADR is not edited. When a decision changes, a new ADR replaces it and the old
one's status line becomes "Superseded by NNNN"; nothing else in it changes.

An ADR is written when a decision is hard to reverse or likely to be questioned by a reader.
Smaller choices are explained in comments next to the configuration they affect.

## Alternatives considered
- Reasoning only in commit messages and PRs: scattered and hard to find later.
- A heavier template (e.g. MADR with pros/cons per option): more structure than this
  project needs.

## Consequences
- **+** The folder shows how the reasoning evolved, including decisions that were reversed.
- **+** Readers can check why something is built the way it is without reading the whole history.
- **−** Each significant decision costs a few minutes of writing.
