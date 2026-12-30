# CuencaLab CL

**ES** · Benchmark reproducible de pronóstico retrospectivo de caudal diario para CAMELS-CL. Incluye datos oficiales, CLI, API HTTP mínima y dashboard interactivo. Es un experimento histórico; no produce alertas operativas ni afirma el estado hídrico actual.

**EN** · Reproducible retrospective daily streamflow forecasting benchmark for CAMELS-CL. Includes the official data archives, CLI, small HTTP API, and interactive dashboard. This is a historical experiment; it does not issue operational alerts or assess current water conditions.

## Quickstart

Requires Python 3.10+; runtime and tests use only the standard library.

```bash
python -m unittest discover -s tests -v
python -m cuencalab.cli evaluate --out demo_results.json
python -m cuencalab.cli serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765`. `GET /api/results` returns the benchmark JSON. For fresh official downloads, run:

```bash
curl -L -o data/streamflow.zip 'https://store.pangaea.de/Publications/Alvarez-Garreton-etal_2018/2_CAMELScl_streamflow_m3s.zip'
curl -L -o data/attributes.zip 'https://store.pangaea.de/Publications/Alvarez-Garreton-etal_2018/1_CAMELScl_attributes.zip'
sha256sum -c data/SHA256SUMS.txt
```

The bundled archives were downloaded from these URLs and hashes are recorded in `data/SHA256SUMS.txt`. No API key or paid service is used.

## Benchmark protocol

- Fixed eligibility period: 1990-01-01 to 2016-12-31, 9,862 calendar days.
- Basin selection: using training-period observations only, keep basins with at least 90% non-missing daily streamflow; sort eligible gauge IDs lexically and select the first six. Test-period availability and values do not affect cohort selection.
- Chronological split: first 70% train (cut at 2008-11-25), next 15% validation (unused for tuning), final 15% test (starts 2012-12-13). No shuffling.
- Forecast origins are every seven days. Score the mean of each observed next-seven-day block against the constant seven-day prediction from each method. Require 30 consecutive past daily values for regression context; no imputation. Incomplete target blocks or contexts are excluded and counted in coverage/missingness.
- Persistence: previous observed day, held constant for seven days.
- Climatology: mean training-period flow for training dates within ±15 calendar days of the forecast start day-of-year; fallback to training mean if the bin is empty.
- Regression: ridge-stabilized linear least squares fit using only train-period origins. Inputs: previous-day flow, trailing 7-day and 30-day means, and start-date annual sine/cosine. Target: future 7-day mean flow. Predictions are clamped at zero.
- Reported MAE is in m³/s. Skill vs persistence is `1 - MAE(model)/MAE(persistence)`. Q10 is the 10th percentile of non-missing training observations per basin, not a warning threshold. Coverage is scored weekly windows / scheduled test windows.

`demo_results.json` is a reproducible output for the bundled official archives. It is a retrospective result, not a current forecast. Different input archives may change outputs; their hashes travel with the result.

## Entry points

```bash
python -m cuencalab.cli evaluate --stream data/streamflow.zip --attributes data/attributes.zip --out demo_results.json
python -m cuencalab.cli serve --host 0.0.0.0 --port 8765
```

The dashboard is served from `cuencalab/static/`; the API currently serves the saved evaluation JSON. Run `evaluate` after replacing data. The Python API is `cuencalab.benchmark.load_data`, `select_basins`, and `evaluate`.

## Licenses

Original code is MIT (`LICENSE`). CAMELS-CL has its own CC BY 4.0 terms, attribution, and citation in [`DATA_LICENSES.md`](DATA_LICENSES.md); those data terms are separate from the code license.

## Limitations

This small cohort and this particular chronological holdout do not establish general performance across all 516 CAMELS-CL catchments, future climate regimes, or operational settings. Flow-only models omit meteorological forecast inputs, reservoir operations, and real-time quality control. Missing records lower coverage and can bias the scored subset. The weekly aggregate may hide basin-level variation. No current conditions, risk, or operational actions can be inferred.

---

## English

CuencaLab CL is a reproducible **retrospective** daily streamflow forecasting benchmark for CAMELS-CL. It bundles official data archives, a CLI, JSON HTTP API, and interactive dashboard. It does not issue operational alerts or describe current water conditions.

### Quickstart

Requires Python 3.10+. Runtime and tests use only the standard library.

```bash
python -m unittest discover -s tests -v
python -m cuencalab.cli evaluate --out demo_results.json
python -m cuencalab.cli serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765`; `GET /api/results` returns the saved JSON. Official archive URLs and SHA256 verification are documented above. No API key or paid service is used.

### Protocol and limits

The fixed period is 1990-01-01 to 2016-12-31. Select the first six gauge IDs lexically among basins with at least 90% non-missing training-period values (183 eligible basins). Chronological split: first 70% train (through 2008-11-25), next 15% validation (unused for tuning), final 15% test (from 2012-12-13). Forecast origins are seven days apart. Score each observed next-seven-day mean against a seven-day constant prediction. Missing contexts/targets are excluded without imputation and reported through coverage.

Baselines are previous-day persistence and a training-only seasonal mean (day-of-year ±15 days). Linear regression uses only training-period streamflow: previous-day value, trailing 7- and 30-day means, and annual sine/cosine date features; target is the next seven-day mean. MAE is in m³/s; skill vs persistence is `1 - MAE(model)/MAE(persistence)`. Each basin's q10 is a training-only descriptive statistic, not an alert threshold.

This six-basin cohort and one historical holdout do not establish general performance across all 516 catchments, future regimes, or operations. Missing records reduce coverage and may bias the scored subset. Models omit weather forecasts, reservoir operations, and real-time quality control. Code is MIT (`LICENSE`); CAMELS-CL data is separately licensed CC BY 4.0 and cited in `DATA_LICENSES.md`.
