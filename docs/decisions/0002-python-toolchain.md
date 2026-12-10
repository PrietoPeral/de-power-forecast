# 0002 – Python toolchain: 3.14, uv, src layout, ruff, ty, pytest

Status: Accepted (2026-12-07)

## Context
The model ladder needs PyTorch, pytorch-forecasting or darts, LightGBM, statsmodels and
entsoe-py. Development happens on Windows and Linux, and CI runs on Linux; the environment
must be identical everywhere. An earlier plan assumed Python 3.12 without checking whether
anything required it.

## Decision
- **Python 3.14.** Checked against PyPI on 2026-12-07: every planned library supports it, and
  the full stack (110 packages) resolves. 3.14 is supported until October 2030.
- **uv** manages the Python version, the virtual environment and the lock file. `uv.lock` is
  committed; `uv sync` rebuilds the exact environment on any machine.
- **src layout** (`src/de_power_forecast/`), so tests import the installed package and catch
  packaging mistakes.
- **ruff** for linting and formatting: defaults plus import order (I), likely bugs (B), modern
  syntax (UP), simplifications (SIM), timezone-naive datetimes (DTZ), numpy pitfalls (NPY),
  pytest style (PT) and ruff's own rules (RUF). DTZ turns "store everything in UTC" into a
  check. Naming (N) and pandas-vet (PD) are left out: they flag conventional scientific code
  such as `X_train` and `df`.
- **ty** for type checking, non-strict: it checks code that has type hints without demanding
  them everywhere.
- **pytest** for tests, written where bugs would be silent: leakage, DST handling, data
  contracts, metrics. No network access in tests, no coverage target.
- **Dependencies are added with the change that needs them**, not up front.

## Alternatives considered
- conda: its strength (non-Python binaries) is not needed here; environment files don't pin
  exact versions by default. pip + venv: no lock file. poetry: slower, doesn't install Python.
- black + flake8 + isort: three tools where ruff is one. mypy: established, but slower than ty.

## Consequences
+ One command reproduces the environment on Windows, Linux and CI.
+ Code style never needs discussion; the formatter decides.
− epftoolbox (requires Python ≤ 3.13 and TensorFlow) cannot be a dependency; see ADR 0005.
− ty is younger than mypy; if it misses important cases, switching is a small change.
