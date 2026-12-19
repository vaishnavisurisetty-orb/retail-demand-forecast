# Global XGBoost for retail demand forecasting

December 2026 extension to [Retail Demand Forecasting & Replenishment Analytics](../README.md). It adds direct seven- and fourteen-day forecasting, Optuna tuning, exact TreeSHAP, and a replenishment replay for both new models. Results use historical recorded sales as a proxy for demand. All service and inventory figures come from simulation.

## Data and features

The input is the [UCI Online Retail II](https://doi.org/10.24432/C5CG6D) workbook (Daqing Chen, CC BY 4.0) and the Phase 1 prepared daily sales. Phase 1 has 1,067,371 source lines and 955,851 eligible lines for 4,696 SKUs. Phase 5 rebuilds invoice-SKU-day totals with the same filters and reconciles daily quantities against the prepared panel. Price and invoice features use raw historical transactions. Raw files, environments and generated feature caches are excluded from Git.

| Group | Inputs available at Sunday close |
|---|---|
| Recent sales | Lags 1/7/14/28 (lag 1 is Sunday, one day before the forecast begins); 7/14/28-day rolling mean, median and population standard deviation |
| Intermittency | 28-day zero-sales share, days since last sale and SKU age |
| Demand and price history | Units and selling days over 180 days; average quantity per invoice, order count, bulk share and unit-weighted price over 28 days |
| Segmentation | ABC based on the SKU's position in the trailing 180-day revenue distribution (80%/95% cutoffs). XYZ uses the 56-day daily coefficient of variation (0.5/1.0 cutoffs). Tiers are recalculated at each origin. |
| Calendar | Forecast start month, ISO week, and annual sine/cosine. All forecasts start on Monday, so start weekday and start weekend flags are constant. |

A SKU-invoice is marked bulk at **24 units or more**, a fixed modeling assumption. Absent invoice data yields missing price and invoice-size statistics for XGBoost to handle. A SKU-origin row is eligible for training after 28 days of observed SKU age and five selling days over the preceding 180 days. Evaluation retains every archived SKU-window, including rows that fail the training rule.

## Backtest and TreeSHAP

Two global regressors, one per horizon, predict the total units from Monday through the end of the horizon. A refit uses an expanding training history. The latest admissible training origin is refit date minus horizon length, so every target is complete. Forecasts are clipped at zero for scoring and inventory replay. Seven- and fourteen-day horizons are modeled separately.

Optuna used eight seeded trials across refits on 2, 16 and 30 January 2011. It minimized the equal-weight mean of the two horizon WAPEs across the archived 24-SKU January cohort. The chosen parameters were frozen before the three evaluation periods. The October–November benchmark uses the archived 20 active SKUs. March–April and June–July use the archived cohorts of 12 active and 12 slower-moving SKUs. Seasonal naive, ARIMA and the four-week weekday mean use predictions from earlier project phases. New models use the identical origins, SKUs, horizons and actuals. These windows were previously analyzed in this project and this is a retrospective model comparison.

WAPE uses the sum of absolute errors on SKU-origin totals divided by sum of actual units. MAE and RMSE are in units per SKU-origin. Positive bias means overforecast. Reported ABC–XYZ metrics retain sample size and total actual units. Consecutive 14-day windows overlap.

Exact TreeSHAP uses XGBoost's native feature contributions on the tuned model's 14-day evaluation forecasts. The script verifies that the base value plus contributions sum to the **raw** forecast, before clipping. Global importance is mean absolute contribution in forecast units. Contributions explain model output and are observational.

## Replenishment

A 14-day prediction supplies the seven-day review plus seven-day supplier lead time. The existing replay starts each period with the prior 14 days’ sales as stock, assumes fixed lead time and no backorders, and treats unserved units as lost. Model-pair buffers are chosen using three targets inside their common validation stock range on a 0–200% grid. Settings are fixed for evaluation. Similar stock requires a closing stock difference of no more than 10% of the pair mean. Comparisons outside that band are recorded with their actual stock differences. Average inventory position includes orders in transit. The excess-stock diagnostic is positive units remaining at period end above the following seven days of observed sales, calculated by SKU and averaged. It uses future observed sales for retrospective measurement only and does not measure write-offs.

## Reproduce

Install [the stage dependencies](requirements.txt) under Python 3.12. Run the following from the repository root with a fresh results directory. See [Phase 1](../01_forecasting/README.md) for preparing sales from the UCI workbook.

```bash
python -m pip install -r 05_xgboost/requirements.txt
python -m unittest discover -s tests -v
python -m unittest discover -s 05_xgboost -v
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 python 05_xgboost/run.py \
  /path/to/daily_sales.csv /path/to/online_retail_II.xlsx runs/phase5 \
  --cache runs/phase5-inputs/features.parquet --threads 4 --trials 8
python 05_xgboost/policy.py runs/phase5/predictions.csv /path/to/daily_sales.csv runs/phase5
python 05_xgboost/plot.py runs/phase5
python 05_xgboost/verify_results.py runs/phase5
```

The feature cache is keyed by source-file and feature-code hashes. Inputs and outputs belong in separate folders. A run emits per-window predictions, forecast metrics, segment metrics, trial records, TreeSHAP contributions, and locked policy results.

See [backtest and replenishment findings](RESULTS.md) for the archived run. Large per-window and validation-grid CSVs are stored as gzip archives in Git.
