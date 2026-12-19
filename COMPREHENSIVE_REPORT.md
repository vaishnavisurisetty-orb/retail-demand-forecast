# Retail Demand Forecasting & Replenishment Analytics
**Independent portfolio project | December 2026 | Vaishnavi Surisetty**

**Final release status (16 December 2026):** all four phases reproduced from raw data by the project owner; portable Excel export generated and validated; source and audit documentation published.

## Executive summary
This project investigates a weekly retail purchase-planning decision: which sales forecast and inventory buffer can deliver adequate service without unnecessarily increasing stock? It combines SQL data preparation, rolling-origin Python forecasting, invoice-level error diagnosis, inventory simulation and Excel planning outputs. The study uses UCI Online Retail II, not the earlier 2025 forecasting dataset.

Three findings underpin the project:
- Validation-selected ARIMA reduced 14-day holdout WAPE from 65.79% to 53.38%, an 18.86% relative reduction across 20 SKUs and eight origins.
- Large-invoice weeks accounted for 28,744 of 34,536 gross ARIMA underforecast units (83.23%) across 160 SKU-weeks.
- In a separate June–July historical evaluation, a four-week weekday mean improved simulated unit fill by 7.02–11.17 percentage points versus seasonal naive for 12 active SKUs, with achieved closing-stock differences of 1.96–5.68%.

The results do not establish a universally superior forecasting model. The advantage of the weekday mean over ARIMA in the initial stock-matched comparison did not generalize. Sales are a proxy for demand; all service and inventory results are simulated.

## 1. Business problem and analytical design
A planner reviews orders every Monday using sales known through the prior Sunday. Forecasts cover seven and fourteen days, supporting weekly review plus supplier lead time. The decision is evaluated on forecast error, signed bias, fill rate, closing inventory and outstanding orders, rather than forecast accuracy alone.

| Phase | Research question | Evidence |
|---|---|---|
| 1 | Can a model outperform a simple weekly baseline? | Rolling forecasts and SKU-level metrics |
| 2 | What explains concentrated forecast misses? | Invoice-level reconciliation and SKU-week flags |
| 3 | Does the better forecast translate to better replenishment at similar stock? | Validation-calibrated buffers and stock-matched comparisons |
| 4 | Do policy findings hold in other historical periods and cohorts? | Two new periods and 24 selected SKUs |

## 2. Data engineering and quality
Source: Daqing Chen, [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository, CC BY 4.0. The transaction workbook covers December 2009 to December 2011 for a UK-based online retailer.

The pipeline retains positive UK merchandise sales, excludes cancellation invoices and nonpositive quantities/prices, and filters product codes to five digits with optional one- or two-letter suffixes. Identical eligible records are retained because the source has no unique transaction-line key. SQL aggregates sales by SKU and day; a complete date index fills missing sales dates with zero. Such zeros cannot distinguish stockouts, closures and genuinely absent demand.

| Data reconciliation | Count |
|---|---:|
| Raw transaction lines | 1,067,371 |
| Eligible lines | 955,851 |
| Excluded lines | 111,520 |

The first cohort comprises the top 20 SKUs by units sold over the 180 days ending at the first validation origin, requiring at least 60 selling days. This creates an active, high-volume sample, not a representative sample of the full catalogue. Data preparation scripts: 01_forecasting/prepare.py and prepare.sql; audit: results/data_audit.csv.

## 3. Forecasting methodology
Six validation Sundays (14 August–18 September 2011) precede eight holdout Sundays (2 October–20 November 2011). The final 14-day target ends 4 December. Every model is fit using observations through the relevant origin only. Later holdout origins may use newly observed sales, as in an operational rolling process. The model choice is locked on validation 14-day WAPE. Overlapping 14-day windows are not independent; seven-day target weeks do not overlap.

| Method | Specification |
|---|---|
| Seasonal naive | Same weekday in previous week |
| Weekday mean | Mean of four prior observations for the same weekday |
| ARIMA | (1,0,1) |
| SARIMA | (1,0,1) × (1,0,0,7) |
| Calendar SARIMAX | Seasonal specification plus annual sine/cosine regressors |

Fixed orders keep the benchmark interpretable. ADF and ACF/PACF are descriptive diagnostics on the portfolio and leading SKUs. Invalid/nonconverged fits fall back to seasonal naive and are flagged. In the archived run, calendar SARIMAX required one validation and one holdout fallback; the fresh Windows run recorded two validation and zero holdout fallbacks.

WAPE = sum of absolute differences between predicted and observed SKU-horizon totals / sum of observed totals. Signed bias = sum(predicted − observed) / sum(observed). Positive bias indicates overforecasting. This aggregation evaluates the ordering horizon rather than individual daily forecast errors. WAPE is volume-weighted; low-volume cohorts may be sensitive to single orders.

## 4. Phase 1: forecasting results (archived baseline)
| Model | 14-day holdout WAPE | Signed bias |
|---|---:|---:|
| Seasonal naive | 65.79% | +0.44% |
| Four-week weekday mean | 52.49% | −7.71% |
| ARIMA (validation-selected) | 53.38% | −11.72% |
| SARIMA | 52.37% | −11.20% |
| Calendar SARIMAX | 52.29% | −6.76% |

ARIMA improves WAPE by 12.41 percentage points, or 18.86% relative to baseline. Calendar SARIMAX has the lowest observed holdout WAPE, but choosing it retrospectively would invalidate the original model-selection comparison. The weekday mean is a competitive simple benchmark. Three SKUs account for 39.8% of ARIMA absolute 14-day holdout error.

The initial inventory simulation compares two models, two supplier lead times (3/7 days) and three buffers (0/25/50%), for 12 scenarios. With seven-day lead time and 25% buffer, seasonal naive achieves 80.27% simulated fill and 1,285 average closing units/SKU, versus ARIMA at 74.28% and 557 units/SKU. The lower stock commitment confounds service comparison: improved forecast accuracy does not guarantee improved fill rate.

## 5. Phase 2: forecast error diagnosis
The primary diagnosis uses eight nonoverlapping seven-day holdout windows for 20 SKUs (160 SKU-weeks). Invoice quantities are aggregated and reconciled to saved forecast actuals across 1,260 SKU-days. For each SKU, the historical 95th-percentile invoice size is estimated using invoices through 14 August 2011. A week is flagged when the largest invoice exceeds that historical threshold and represents at least 25% of that week's units.

| Finding | Result |
|---|---:|
| ARIMA underforecast SKU-weeks | 62/160 |
| Flagged invoice-heavy SKU-weeks | 41/160 |
| Flagged share of actual sales | 55% |
| Gross ARIMA shortfall in flagged weeks | 28,744/34,536 (83.23%) |
| Flagged shortfall share, 15% concentration threshold | 90.0% |
| Flagged shortfall share, 35% concentration threshold | 78.5% |

Gross shortfall sums positive actual-minus-forecast differences without offsetting overforecasts. SKU 22197 represents 17% of weekly holdout volume and contributes 9,736 units of net seven-day underforecast. Excluding it changes portfolio 14-day bias from −11.72% to +0.41%. SKU 84077's week starting 24 October has 5,328 observed units versus 916 forecast units, including one invoice of 4,800 units.

Seasonal naive has a different failure mode: 42 SKU-weeks preceded by flagged weeks account for 74.2% of gross overforecast units. Across 29 cases with flagged prior week and unflagged current week, it predicts 30,908 units versus 11,956 observed (+158.5% bias). Large invoices in the forecast week are only observable retrospectively; the flag is not a valid ex-ante forecast feature. Prior-week invoice concentration or timestamped committed orders are feasible hypotheses for later testing.

## 6. Phase 3: stock-matched replenishment comparison
The weekly order-up-to policy starts with trailing 14-day sales as opening stock, no open orders, fixed supplier lead time and no capacity constraints. Inventory position = on-hand + open orders. Target stock is rounded forecast demand over review period plus lead time multiplied by (1 + buffer). Order quantity = max(0, target − inventory position). Receipts arrive after lead time; served units are capped by available stock; unserved demand is lost in the simulation. Fill = served / observed units; average closing stock averages SKU-days, including zeros.

For each model, buffers are searched from 0% to 200% in one-point increments on validation only. Three target stocks are placed at 25%, 50%, 75% of the common attainable validation inventory interval. Choose the closest buffer, breaking ties toward the smaller buffer. Freeze settings for holdout evaluation. A match requires achieved closing-stock gap / pair-average stock ≤10%.

| Validation stock target (units/SKU) | Weekday mean stock | ARIMA stock | Weekday mean fill | ARIMA fill | Gain |
|---:|---:|---:|---:|---:|---:|
| 1,112 | 909 | 888 | 83.15% | 81.02% | +2.13 pp |
| 1,445 | 1,202 | 1,244 | 88.55% | 86.42% | +2.13 pp |
| 1,777 | 1,516 | 1,596 | 91.44% | 89.84% | +1.60 pp |

At seven-day lead time these comparisons have stock gaps of 2.44–5.12%. At the middle target the weekday mean serves 1,970 more units but has higher average inventory position (1,888 vs 1,861), despite lower closing stock. The three weekday-mean buffer settings are 66%, 101%, 136%; they are experimental grid settings, not production prescriptions.

Seasonal naive holds substantially more stock at same validation targets; one retrospectively identified cross-target match has weekday mean 91.44% fill at 1,516 units vs baseline 83.81% at 1,545 units. It is descriptive rather than a preselected comparison. Three-day lead time produces only one same-target weekday-mean/ARIMA match: 91.56% vs 88.16% fill with 8.35% stock gap. The original holdout was already examined in prior phases; a fresh evaluation is needed.

## 7. Phase 4: generalization
Cohorts are selected using the 180 days through 2 January 2011, requiring a sale in the final 28 days. Active cohort: 12 highest-volume items with ≥60 selling days (observed 76–145). Slower cohort: 12 evenly spaced volume selections among items with 15–45 selling days (observed 15–41). Calibrate on 3 January–13 February. Evaluate on 7 March–17 April and 6 June–17 July, each six weeks, with seven-day lead time.

The same common-support calibration and stock tolerance apply. Where three-way common support is absent, feasible pairs are determined on validation only. In the slower cohort, weekday mean/ARIMA overlap at 40.53–42.02 units/SKU; weekday mean/seasonal naive at 92.59–162.09; ARIMA/seasonal naive have no overlap within the buffer grid.

| Comparison | Comparable cases | Outcome |
|---|---:|---|
| Active, June–July: weekday mean vs baseline | 3/3 | +7.02–11.17 pp fill; stock gaps 1.96–5.68% |
| Slower, June–July: weekday mean vs baseline | 3/3 | +19.75–22.80 pp fill |
| Weekday mean vs ARIMA across both cohorts/periods | 1/12 | ARIMA +1.54 pp in matched case |
| March–April comparisons | None | No stock-matched ranking supported |

The sole weekday-mean/ARIMA match is the highest active June–July target: ARIMA fills 97.66% at 1,851 average closing units/SKU; weekday mean fills 96.12% at 1,750, with 5.59% stock gap. For active SKUs, weekday mean leads 14-day WAPE in both periods (46.54%, 64.39%) versus ARIMA (54.08%, 75.60%). For slower SKUs, rankings vary; six-week observed volumes are only 717 and 557 units. The Phase 3 weekday-mean advantage over ARIMA does not generalize.

## 8. Planner workflow and recommended next steps
Use the supplied Excel demand planning workbook to examine portfolio forecast accuracy, SKU exceptions and inventory/service trade-offs. The SKU 22197 walkthrough makes forecast mechanics concrete. Before deployment, obtain actual inventory availability, inbound orders, supplier lead-time variability, costs, promotions and order commitments. Define SKU-segment fill-rate targets with the planner; evaluate holding cost, ordering cost and lost-sales proxies alongside stock and fill. Pilot simple weekday mean versus baseline using fresh dates, with shadow ordering, exception overrides and rollback criteria. Investigate intermittent-demand methods and bulk-order-aware features only with time-valid inputs. These are proposed extensions, not completed outcomes.

## 9. Verification, reproducibility and limitations
### 9.1 Raw-data reproduction — completed
The initial release audit recomputed the archived claims, passed four regression tests and compiled Python sources. Subsequently the project owner reran data preparation and all four analytical phases on Windows from the original UCI workbook, using separate output directories. The console evidence was reviewed against archived findings; this was not a second assistant-executed raw-data run. All three CV claims reproduced at their reported precision.

| Metric | Fresh run |
|---|---:|
| Raw / eligible / excluded lines | 1,067,371 / 955,851 / 111,520 |
| Eligible SKUs / nonzero SKU-days | 4,696 / 503,188 |
| Seasonal naive 14-day WAPE | 65.7885918% |
| Validation-selected ARIMA 14-day WAPE | 53.3783896% |
| Relative WAPE reduction | 18.86% |
| Flagged gross shortfall / total gross shortfall | 28,744.37672 / 34,536.35165 units (83.23%) |
| Phase 3 seven-day matched fill gains | 1.60–2.13 pp |
| Phase 4 active June–July matched fill gains | 7.02–11.17 pp |
| Phase 4 active June–July closing-stock gaps | 1.96–5.68% |

The 12 original policy scenarios reproduced; Phase 4 negative findings also held (no March–April stock matches, only one of 12 weekday-mean/ARIMA matches, favoring ARIMA by 1.54 pp). Fresh calendar SARIMAX holdout WAPE was 52.0851% versus archived 52.29%; fresh Phase 4 ARIMA recorded zero fallbacks versus one archived. Small floating-point differences and initialization warnings were observed. The exact cause of optimizer differences is unverified; agreement is numerical at reported precision, not byte-for-byte. Fresh environment: Python 3.10.11, numpy 2.2.6, pandas 2.3.3, scipy 1.15.3, statsmodels 0.14.6, python-calamine 0.8.3, matplotlib 3.10.9. Original documented Python version: 3.12.

### 9.2 Portable Excel generation — completed
The standard Python [openpyxl generator](01_forecasting/build_workbook.py) replaces the original runtime-dependent export for the six-sheet planning workbook. It consumes the JSON snapshot from report_data.py. The owner executed it with openpyxl 3.1.5 against the fresh snapshot; automated reopening and validation passed for 598 source cells, six structured tables, frozen headers and a WAPE chart.

| Worksheet | Function |
|---|---|
| Forecast review | Holdout comparison and WAPE chart |
| Replenishment | Stock and service scenarios |
| SKU review | Exceptions and review actions |
| All forecast metrics | Validation and holdout details |
| Data audit | Source reconciliation |
| SKU cohort | Selection evidence |

The uploaded XLSX was checked for integrity and structure; rendered previews of Forecast review, SKU review and Data audit were reviewed. Other sheets were structurally inspected only. Functional recreation, not pixel-identical or formula-driven planning equivalence, is established. Original workbook and SKU walkthrough remain unchanged. The regenerated XLSX lives in the ignored local runs directory; the portable source is published.

### 9.3 Reproduction instructions and scope
Install root requirements, obtain the original UCI workbook separately and follow the stage READMEs in order, writing fresh outputs outside archived evidence. Generate the workbook with `python 01_forecasting/build_workbook.py runs/workbook_snapshot.json runs/Retail_Demand_Planning_Portable.xlsx` from the repository root. See [REPRODUCIBILITY_REPORT.md](REPRODUCIBILITY_REPORT.md) and [RELEASE_AUDIT.md](RELEASE_AUDIT.md) for detailed evidence and limitations. The original DNS blocker was resolved by the owner-side rerun. All required analytical and portability milestones are closed; deployment and further experiments remain optional.

### 9.4 Limitations

The single retailer, selected cohorts, fixed lead times, simulated lost sales, opening stock assumptions, overlapping accuracy windows and nonmatching stock comparisons limit external validity. Neither causality of large invoices nor realized operational savings can be inferred. The 2025 project metrics are distinct and must not be combined.

## 10. Evidence map
| Claim | Release package source |
|---|---|
| Transaction reconciliation | 01_forecasting/results/data_audit.csv |
| 14-day WAPE and relative improvement | 01_forecasting/results/forecasts.csv; forecast_metrics.csv |
| Invoice concentration and gross shortfall | 02_error_diagnosis/results/sku_week_detail.csv; portfolio_metrics.csv |
| Phase 3 locked comparisons | 03_policy_comparison/results/locked_policy_results.csv; pairwise_stock_matches.csv |
| Phase 4 stock-match and fill differences | 04_generalization/results/pairwise_stock_matches.csv; policy_results.csv |
| Release regression checks | tests/test_archived_results.py; RELEASE_AUDIT.md |
| Fresh raw-data reproduction | REPRODUCIBILITY_REPORT.md (owner-run console evidence) |
| Portable workbook | 01_forecasting/build_workbook.py; REPRODUCIBILITY_REPORT.md |

## Conclusion
The strongest contribution is the progression from forecast benchmarking to actionable inventory-policy evaluation and explicit testing of generalization. A simple forecasting method can outperform a more complex alternative in a specific service/stock comparison, yet rankings change with period and SKU cohort. Forecast error, realized stock exposure and service outcomes must be evaluated jointly.