# Evaluation protocol

This file shows an overview of how the different algorithms should be executed and benchmarks such that sensible results are generated. The rules are fixed before any results exist; later changes get a date and a reason.

## Target
- evaluation resolution is 15 minutes
- target is the DE-LU day-ahead price for delivery day d. 15 minute prices exist from delivery day 1 October 2025; clock change days have 92 or 100 quarter hours.

## Information set
- data cutoff is d-1 at 12:00 Brussels time (day-ahead gate closure), i.e. UTC 11:00 in winter and UTC 10:00 in summer.
- publication time of data: Any data can only be included if it has been published by UTC 11:00 or 10:00 at d-1 respectively. **Open:** One needs to find out how this was/is handled by e.g. ENTSO-E
- all prices of d-1 can be used, since their auction ran on d-2.
- data gets corrected later-on. This cannot really be avoided unless the original data or changelogs are available. **Open:** needs to be tested.

## Backtest
- 15 Minute data only exists since october 2025. Test data is therefore limited. Training and test periods exist for both the hourly period (before October 2025) and the 15 minute period. 15 minute: training October 2025 to September 2026, running test from October 2026 on.
- **Open:** dates for the hourly training and test periods.
- rolling origin: for each day d the model is trained on data up to the cutoff, forecasts d and then moves on one day.
- **Open:** training window (expanding or fixed length) and retraining frequency.
- settings leakage by fitting model and assumptions to data. By evaluating results and therefore tuning models, the output has an influence on the input. Tuning therefore only uses the training periods, never test results.

## Comparison
- percentage errors are not possible due to blowup at close to or zero prices.
- evaluation is done against a naive model: same quarter hour of d-1 for Tuesday to Friday, of d-7 for Monday, Saturday and Sunday.
- errors are compared as `rL_p = L_p(model) / L_p(naive)` with `L_p = (mean |e|^p)^(1/p)`: p = 1 (rMAE) is the headline, p = 2 (rRMSE) shows if large errors (spikes) are punished further.
- each model states which loss it is trained on.
- **Open:** significance test (after reading Diebold-Mariano).
