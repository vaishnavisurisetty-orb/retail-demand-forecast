# XGBoost backtest results

Plain XGBoost achieved the lowest 14-day error on all three active-SKU evaluations. Optuna improved XGBoost on the two slower-moving 14-day cohorts, where errors remained above 100% WAPE. Performance and simulation claims below refer to previously archived evaluation windows of one retailer.

## 14-day WAPE

| Evaluation | Cohort | Seasonal naive | Weekday mean | ARIMA | XGBoost | XGBoost + Optuna |
|---|---|---:|---:|---:|---:|---:|
| March–April | 12 active | 71.97% | 46.54% | 54.08% | **45.81%** | 46.91% |
| June–July | 12 active | 69.40% | 64.39% | 75.60% | **49.72%** | 50.42% |
| October–November | 20 active | 65.79% | 52.49% | 53.38% | **51.35%** | 52.69% |
| March–April | 12 slower-moving | 116.97% | 114.76% | 107.90% | 107.26% | **103.88%** |
| June–July | 12 slower-moving | 135.79% | 223.25% | 163.01% | 138.93% | **129.56%** |

The largest active-cohort improvement against the strongest baseline was in June–July: **64.39% to 49.72% WAPE**. On the original October–November cohort, plain XGBoost also won at seven days (**57.41% WAPE vs. 61.34% for ARIMA**). At 14 days its bias was **+1.69%**, versus **−11.72%** for ARIMA. The October–November ARIMA MAE/RMSE were 607.27/1,063.47 units per 14-day SKU window, versus 584.17/928.10 for plain XGBoost.

## Replenishment at comparable stock

In the June–July active cohort, one validation-selected upper-target comparison reached **97.26% simulated fill** with XGBoost and **93.84%** with the weekday mean. The **3.42 percentage point** improvement corresponded to **861 more units served**. The average closing stock was 1,344 versus 1,339 units per SKU, a 0.35% gap relative to their average. Average inventory position was 1,763 versus 1,753 units per SKU. SKU-days with unserved units fell from 31 to 11 in this comparison.

Only **16 of 90** replay comparisons landed within 10% of achieved closing stock. Plain XGBoost lost by **0.67 points** to ARIMA in the single comparable June–July active-cohort pair between those two models. None of the October–November comparisons had a stock match within 10%. The results support the June–July weekday-baseline comparison and leave the broader service ranking open.

## Tuning, scale, and explanations

- The reconciled feature panel contains **455,512 weekly SKU-origin rows** over **4,696 source SKUs**. Expanding fits used **129,102–258,062 eligible training rows** per horizon and origin. The October–November final seven-day fit used data from **4,167 distinct eligible SKUs**.
- The seeded Optuna run evaluated eight configurations across three January origins and two horizons. Its best equal-weight tuning WAPE was **79.51%**. The plain configuration performed better on all three active 14-day evaluations.
- The largest mean absolute exact TreeSHAP contributions among the tuned 14-day evaluation forecasts were the **28-day sales mean** (193.06 units), **180-day sales volume** (152.83), and **14-day sales median** (71.26). These are predictors used by the model. The local file also includes the expected value and raw versus clipped forecast.
- The independent seven- and fourteen-day regressors produced a seven-day total above the fourteen-day total in **23 of 712** evaluated/calibration SKU-origin rows for plain XGBoost and **9 of 712** for tuned XGBoost. The replenishment replay uses only the fourteen-day prediction. A production release would need coherent horizons and fresh evaluation.
- Model and policy verification recomputed **7,120** forecasts’ aggregate metrics, checked **448** local TreeSHAP explanations and their additivity, confirmed **180** locked policy cases and **90** pairwise stock checks, and executed the four original regression tests plus two new temporal tests.

## Review files

- [Forecast accuracy](results/forecast_metrics.csv), [ABC–XYZ breakdown](results/segment_metrics.csv), and [WAPE chart](results/Forecast_WAPE_by_Cohort.png)
- [Optuna trials](results/optuna_trials.csv), [locked settings](results/model_configs.json), and [TreeSHAP importance](results/treeshap_importance.csv)
- [Policy simulation](results/policy_results.csv) and [stock-matched comparisons](results/policy_pairs.csv)
- [Reproduction instructions](README.md)
