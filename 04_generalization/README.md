# Replenishment results across new periods and SKU cohorts

**Retail demand forecasting project · Step 4 · December 2026**

The four-week weekday mean beat seasonal naive in all six comparable June–July scenarios. Its Step 3 advantage over ARIMA did not carry over. The two models achieved similar closing stock in only one of twelve new comparisons, and ARIMA had the higher fill rate in that case.

## What held up

| Comparison at a seven-day supplier lead time | Stock-matched results | Fill-rate difference |
|---|---:|---:|
| Weekday mean vs. seasonal naive, active SKUs, June–July | 3 of 3 targets | Weekday mean +7.02 to +11.17 percentage points |
| Weekday mean vs. seasonal naive, slower-moving SKUs, June–July | 3 of 3 targets | Weekday mean +19.75 to +22.80 percentage points |
| Weekday mean vs. ARIMA, both cohorts and both periods | 1 of 12 targets | ARIMA +1.54 percentage points in the matched case |

The one weekday-mean/ARIMA match was the highest active-SKU target in June–July. ARIMA filled **97.66%** with **1,851** average closing units per SKU. The weekday mean filled **96.12%** with **1,750** units. The stock gap was **5.59%** of the pair average. Across all three active-SKU June–July targets, the weekday mean also had higher fill than seasonal naive at achieved stock gaps of **1.96–5.68%**.

None of the March–April comparisons achieved the 10% stock match. For the slower-moving SKUs, ARIMA and the weekday mean calibrated to similar stock in January–February, but diverged in both evaluation periods. Their fill-rate differences are therefore confounded by stock levels. At the middle target in March–April, for example, ARIMA held **51.94** average units per SKU and filled **84.66%**, while the weekday mean held **22.91** and filled **42.26%**.

## When model rankings change

The weekday mean had the lowest 14-day WAPE for active SKUs in both evaluation periods, at **46.54%** in March–April and **64.39%** in June–July. ARIMA scored **54.08%** and **75.60%**, respectively. Its higher June–July fill rate in the matched scenario came with higher closing stock. This is why both forecast error and achieved stock matter when interpreting service outcomes.

For slower-moving SKUs, no point-forecast method led on 14-day WAPE in both periods. Observed sales in each six-week simulation totaled **717** and **557** units across the 12 slower-moving SKUs. Error percentages are sensitive to individual orders at that volume. The larger June–July service gaps versus seasonal naive are specific to this cohort, period, and simulated policy settings.

## Design and scope

- **Periods.** Calibrated buffers on 3 January–13 February 2011. Evaluated inventory and unit fill on 7 March–17 April and 6 June–17 July 2011. Each evaluation lasts six weeks. These periods were previously unscored historical slices of the same UCI dataset. The experiment does not establish transfer to another retailer or independent data source.
- **Cohorts.** Selected 24 SKUs using the 180 days ending 2 January 2011. Both cohorts required a sale in the final 28 days. The 12 highest-volume SKUs among those with at least 60 selling days form the active cohort. The slower cohort comprises 12 evenly spaced selections by historical volume among SKUs with 15–45 selling days. Observed selection histories ranged from **76–145** selling days for active SKUs and **15–41** for slower-moving SKUs.
- **Calibration.** Used the same weekly order-up-to simulation and 0–200% buffer grid as Step 3, with a seven-day supplier lead time. For each comparable model set, placed three targets at 25%, 50% and 75% of the common validation inventory range. Where a three-way range existed, every model used the same targets. The slower cohort had no three-way range. Weekday mean and ARIMA overlapped at **40.53–42.02 units/SKU** and weekday mean and seasonal naive at **92.59–162.09**. ARIMA and seasonal naive had no overlap within the grid. Feasible pairs were determined using validation only.
- **Holdout.** Fixed the selected buffers before evaluation. A stock match requires an achieved average closing inventory difference of at most 10% of the pair mean. Actual sales serve as a proxy for demand. Opening stock equals the preceding 14 days of sales, with no orders in transit at each period start. The historical rolling forecast models use data through each origin. The 14-day accuracy windows overlap, while the six seven-day simulation weeks do not.
- **Verification.** The new forecast implementation reproduced the three original Phase 1 model outputs for SKU 22197 at two origins. The replay checks daily stock conservation and reconciles served and unserved units. There was one ARIMA fallback to seasonal naive in the two evaluation periods, in the slower cohort in June–July.

Source data: [Daqing Chen, Online Retail II, UCI Machine Learning Repository, CC BY 4.0](https://doi.org/10.24432/C5CG6D).

## Reproduce

Use Phase 1’s prepared daily sales, archived forecasts, and Python dependencies. Matplotlib is required for the chart.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python generalize.py /path/to/daily_sales.csv /path/to/forecasts.csv results
python summarize.py
python plot.py results/policy_results.csv results/Stock_and_Fill_by_Cohort.png
```

The bundle includes the cohort definitions, validation support ranges, locked settings, forecast windows, accuracy metrics, individual policy results, stock-match comparisons, and chart.
