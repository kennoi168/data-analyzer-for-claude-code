---
description: Lightweight time-series forecasting preview on the designated date/target columns.
argument-hint: [--horizon <duration>] [--model prophet|arima|ets]
---

Requires `/set-date` and `/set-target` to be configured.

Default horizon: 30 days. Default model: auto-selected based on data characteristics (Prophet for strong seasonality, ARIMA for stationary series, ETS for short noisy series).

Output:
- Forecast chart with confidence intervals → `charts/<dataset>-time-forecast-<ts>.png`
- Detected structural breaks (with dates) → `logs/<dataset>-structural-breaks-<ts>.json`

`<dataset>` is the input file's stem.
- One-line summary of the trend
