# 0005 – LEAR benchmark: own implementation instead of epftoolbox

Status: Accepted (2026-12-14)

## Context
The model ladder includes LEAR, the linear benchmark from
[Lago et al. (2021)](https://doi.org/10.1016/j.apenergy.2021.116983), published in
[epftoolbox](https://github.com/jeslago/epftoolbox). The original plan used the toolbox as the
LEAR reference. Checked on 2026-12-14, it:
- does not install on Python 3.14, which this project uses (ADR 0002);
- requires TensorFlow and Keras, even for LEAR;
- is falling behind its dependencies: LEAR breaks with current scikit-learn
  ([#10](https://github.com/jeslago/epftoolbox/issues/10), open since 2022);
- has an unclear licence, Apache 2.0 or AGPL-3.0
  ([#35](https://github.com/jeslago/epftoolbox/issues/35));
- assumes 24 hourly prices per day, while this project's resolution is still open.

LEAR itself is small: one Lasso regression per hour of the day, built on scikit-learn.

## Decision
- **LEAR is implemented in this repo** with scikit-learn, as `human-core` work in Stage 2.
- **epftoolbox is neither a dependency nor copied.** The paper and its code are reference
  reading.
- **The implementation is checked against the paper's EPEX-DE results** (Tables 2 and 3).
- Metrics and statistical tests are not taken from epftoolbox either; they belong to the
  evaluation protocol.

## Alternatives considered
- A separate Python 3.13 environment: two environments to keep in sync, and a deep-learning
  stack for a linear model.
- A fork with the Python limit lifted: that stack in every CI run, and a fork to maintain.
- Copying the LEAR code: unclear licence, the bug comes along, and the scientific core would
  not be my own work.

## Consequences
- **+** One environment, and no TensorFlow next to the planned PyTorch.
- **+** Because it is built here LEAR is understood, and it can follow this project's inputs
  and resolution.
- **+** The paper's published numbers give a concrete correctness check.
- **−** More work than calling a library, though inputs and backtest are needed for every model
  anyway.
- **−** An exact match with the paper is not expected
  ([#15](https://github.com/jeslago/epftoolbox/issues/15)); the accepted difference is set
  before comparing.
