# de-power-forecast

[![CI](https://github.com/PrietoPeral/de-power-forecast/actions/workflows/ci.yml/badge.svg)](https://github.com/PrietoPeral/de-power-forecast/actions/workflows/ci.yml)

Day-ahead electricity price forecasting for the German power market (bidding zone DE-LU):
a live, out-of-sample test of whether complex models actually beat simple baselines.

```mermaid
flowchart LR
    A[ENTSO-E<br>Transparency Platform] --> B[Ingest]
    B --> C[(DuckDB)]
    C --> D[Models]
    D --> E[Rolling-origin<br>backtest]
    E --> F[Dashboard]
```

## About

This repository implements price forecasting models, from a naive baseline to deep learning, explains how each one works, and benchmarks them on real ENTSO-E data.

It is also a learning project, about electricity price forecasting and about building
software with an AI coding agent ([Claude Code](https://claude.com/claude-code)). The
scientific core (models, backtest, evaluation) is written by me; agents write
infrastructure, explain and review. Every pull request states who wrote what.
[How this is built](docs/development-process.md) describes the process.

## Status

| Stage | Goal | Status |
| --- | --- | --- |
| 0 – Foundations | Tooling, workflow, agent setup, documentation | Done |
| 1 – MVP | ENTSO-E data into DuckDB, naive forecast, simple dashboard | In progress |
| 2 – Models | SARIMAX, LEAR, LightGBM; rolling-origin backtest over at least 12 months | Planned |
| 3 – Live | Unattended daily run, detection of notable events, running scoreboard | Planned |
| 4 – TFT | Temporal Fusion Transformer, with interpretability | Planned |

Details per stage: [milestones](https://github.com/PrietoPeral/de-power-forecast/milestones).

## Data

All inputs come from the [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/):
DE-LU day-ahead prices (15-minute resolution since 1 October 2025), later load and
wind/solar forecasts. No data is committed; fetch it with your own token (see [Setup](#setup)).
Which data a forecast may use is fixed in the
[evaluation protocol](docs/methodology/evaluation-protocol.md).

## Methods and results

Models, from simple to complex: naive, SARIMAX, LEAR, LightGBM, Temporal Fusion Transformer.
Each is scored on the same rolling-origin backtest. The headline metric is rMAE, the MAE
relative to the naive forecast (below 1 beats naive); rRMSE shows how spikes are handled.
The results table follows the first backtest (Stage 2).

## Setup

Requires [uv](https://docs.astral.sh/uv/) (it installs the right Python version itself).

```bash
git clone https://github.com/PrietoPeral/de-power-forecast.git
cd de-power-forecast
uv sync                      # create .venv and install exact versions from uv.lock
uv run pre-commit install    # enable the commit-time checks
cp .env.example .env         # then add your own ENTSO-E API token
```

Fetch day-ahead prices into `data/de_power.duckdb`, month by month. The first run starts at
1 Oct 2025; later runs continue from the first missing day, at the latest a week before the
last stored day. Only new or changed prices are added, so re-running is safe. Periods
ENTSO-E lacks are reported, never filled in.

```bash
uv run --env-file .env python -m de_power_forecast.update
uv run --env-file .env python -m de_power_forecast.update --start 2025-10-01  # full re-check
```

Look at the stored prices in a local dashboard (open the URL it prints):

```bash
uv run streamlit run src/de_power_forecast/dashboard.py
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
