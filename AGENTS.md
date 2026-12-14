# AGENTS.md

Day-ahead electricity price forecasting for Germany (DE-LU). Learning project:
correctness and clarity over speed.

## Commands
- `uv sync`: install
- `uv run pre-commit run --all-files`: lint, format, file hygiene
- `uv run ty check`: types
- `uv run pytest`: tests

## Layout
- `src/de_power_forecast/`: package
- `tests/`: pytest, no network calls (use recorded fixtures)
- `docs/methodology/evaluation-protocol.md`: source of truth for leakage rules

## Rules
- Store timestamps in UTC; convert to Europe/Berlin only for display.
- No leakage: a forecast for day D uses only information available before D-1 12:00 Brussels time.
- Never read, print or commit secrets (`.env`).
- Issues labelled `human-core`: the human writes the implementation. Explain, propose
  tests, review; do not write the implementation.
- Do not run git or gh commands that change state; propose them for the human to run.
