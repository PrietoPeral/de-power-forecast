# de-power-forecast

[![CI](https://github.com/PrietoPeral/de-power-forecast/actions/workflows/ci.yml/badge.svg)](https://github.com/PrietoPeral/de-power-forecast/actions/workflows/ci.yml)

Day-ahead electricity price forecasting for the German power market (bidding zone DE-LU):
a live, out-of-sample test of whether complex models actually beat simple baselines.

## About

How do different algorithms for energy price forecasting work?
This repository illustrates a number of energy algorithms and benchmarks them against real ENTSO-E data.

It is also a learning project, about electricity price forecasting and about building
software with an AI coding agent ([Claude Code](https://claude.com/claude-code)). The
scientific core (models, backtest, evaluation) is written by me; agents write
infrastructure, explain and review. Every pull request states who wrote what.
[How this is built](docs/development-process.md) describes the process.

## Status

| Stage | Goal | Status |
| --- | --- | --- |
| 0 – Foundations | Tooling, workflow, agent setup, documentation | In progress |
| 1 – MVP | ENTSO-E data into DuckDB, naive forecast, simple dashboard | Planned |
| 2 – Models | SARIMAX, LEAR, LightGBM; rolling-origin backtest over at least 12 months | Planned |
| 3 – Live | Unattended daily run, detection of notable events, running scoreboard | Planned |
| 4 – TFT | Temporal Fusion Transformer, with interpretability | Planned |

Details per stage: [milestones](https://github.com/PrietoPeral/de-power-forecast/milestones).

## Setup

Requires [uv](https://docs.astral.sh/uv/) (it installs the right Python version itself).

```bash
git clone https://github.com/PrietoPeral/de-power-forecast.git
cd de-power-forecast
uv sync                      # create .venv and install exact versions from uv.lock
uv run pre-commit install    # enable the commit-time checks
cp .env.example .env         # then add your own ENTSO-E API token
```

## Development checks

```bash
uv run pre-commit run --all-files   # lint, format, file hygiene
uv run ty check                     # type check
uv run pytest                       # tests
```

## How this is built

- [Development process](docs/development-process.md): division of labour, workflow,
  guardrails, lessons learned
- [Decision records](docs/decisions/): why things are the way they are
- [Evaluation protocol](docs/methodology/evaluation-protocol.md): the rules every model is judged by

## License

Code: [MIT](LICENSE). No market data is distributed with this repository; fetch it with your
own ENTSO-E token, subject to the ENTSO-E Transparency Platform terms of use.
