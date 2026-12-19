# Retail Demand Forecasting & Replenishment Analytics

Independent portfolio rebuild, December 2026. The April–May 2025 project used 90 days of sales and recorded 3.01% MAPE and 5.07% sMAPE on its own held-out set. This project uses a different dataset, time split and error definition.

## Planning decision

Every Monday, a retail planner reviews purchase quantities for active SKUs. This prototype forecasts the next 7 and 14 days from the prior Sunday close, compares forecasting methods, and evaluates how a weekly order-up-to policy changes unit fill rate and average closing inventory under fixed lead times. The Excel workbook shows forecast performance, stock-versus-service trade-offs and SKUs that merit review.

## Data and method

- **Source.** Daqing Chen (2012), [Online Retail II](https://doi.org/10.24432/C5CG6D), UCI Machine Learning Repository, CC BY 4.0. The workbook records UK-based online retail transactions from December 2009 to December 2011. The project uses positive UK merchandise sales as a proxy for demand. It excludes cancellations, nonpositive quantities/prices and codes outside a five-digit merchandise pattern with optional one- or two-letter suffixes. It retains identical eligible lines because there is no unique transaction-line key. Raw data stays outside this bundle.
- **Cohort.** Top 20 SKUs by units sold over the 180 days ending at the first validation origin, with at least 60 nonzero days in that window. Dates without an eligible sale are zero-filled. This represents active high-volume items. The source lacks launch, availability, promotion, supplier and inventory records, so a zero can also reflect unavailability or shop closure.
- **Evaluation.** Six rolling Sunday validation origins and eight held-out Sunday origins. Every fit uses data through its own origin. The validation target window ends by the first holdout origin. As a planner would do, later holdout forecasts refit using actual sales that had arrived by that date. Selection is fixed using validation 14-day WAPE, with no model or policy tuning on holdout. Consecutive 14-day target windows overlap. Portfolio WAPE is the sum of absolute errors on per-SKU horizon totals divided by the sum of actual horizon totals. Signed bias uses forecast minus actual over the same denominator. Seven-day metrics use the same origins without overlapping target weeks.
- **Models.** Same weekday last week, mean of the last four same weekdays, ARIMA(1,0,1), SARIMA(1,0,1)×(1,0,0,7), and the same seasonal specification with annual sine/cosine terms known at forecast time. Non-converged or invalid model fits fall back to seasonal naive and are flagged. Fixed model orders keep this first benchmark simple. ADF and ACF/PACF outputs are descriptive checks on the cohort total and top three SKUs before evaluation.
- **Inventory simulation.** Weekly review with 3- and 7-day fixed lead times and buffers of 0%, 25% or 50% of forecast demand over review period plus lead time. Starting stock is each SKU's trailing 14 days of sales for all policies. At each review, order quantity is the positive difference between the rounded target stock and inventory position (on-hand plus open orders). Simulated sales cannot exceed stock, and unserved units are lost. The simulation has no real stock levels, supplier constraints, service targets or costs. Ending stock uses a SKU-day average, including zeros. Treat scenario results as an illustration of the trade-off on historical sales.

## Results and decision

| Held-out 14-day model | WAPE | Signed bias |
|---|---:|---:|
| Seasonal naive | 65.79% | +0.44% |
| Four-week weekday mean | 52.49% | −7.71% |
| ARIMA, selected on validation | 53.38% | −11.72% |
| SARIMA | 52.37% | −11.20% |
| Calendar SARIMAX | 52.29% | −6.76% |

The SQL pipeline aggregated 955,851 eligible sales lines from 1,067,371 source lines. The validation origins ran from 14 August through 18 September 2011. The holdout origins ran from 2 October through 20 November 2011, with 14-day targets ending on 4 December. ARIMA improved 14-day WAPE by 12.41 percentage points (18.9% relative) versus seasonal naive. The four-week weekday mean was competitive on holdout. Across the calendar SARIMAX runs, one validation fit and one held-out fit used the fallback. The three largest ARIMA SKU error contributors accounted for 39.8% of absolute error on the 14-day holdout windows. Investigate these SKUs before deciding whether calendar signals or a different forecast would help.

At a seven-day supplier lead time and 25% stock buffer, the baseline simulation filled 80.27% of units with 1,285 units per SKU in average closing stock. ARIMA filled 74.28% of units with 557 units per SKU. Forecast accuracy alone would have missed the service loss. A next iteration should compare policies at similar inventory exposure and cover additional calendar periods and SKU segments. Set the minimum fill rate with the planner before choosing a buffer.

### Draft résumé bullets

**Retail Demand Forecasting & Replenishment Analytics | Independent Project | Dec 2026**

- Built a SQL and Python pipeline on 1.07M retail transaction lines and benchmarked five forecasting methods over eight holdout windows for 20 SKUs. Reduced 14-day WAPE from 65.79% to 53.38% versus seasonal naive.
- Simulated 12 replenishment scenarios across two forecasting methods, two supplier lead times and three stock buffers. Built an Excel review of unit fill rate, average inventory, forecast bias and SKU exceptions.

## Reproduce

Tested on Python 3.12. From this folder on Linux or macOS:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p data runs
curl -L 'https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip' -o data/retail.zip
unzip -o data/retail.zip -d data
python prepare.py data/online_retail_II.xlsx runs/prepared
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python forecast.py runs/prepared/daily_sales.csv runs/results --workers 4
python diagnostics.py runs/prepared/daily_sales.csv runs/results
python report_data.py runs/prepared runs/results runs/workbook_snapshot.json
```

The Excel export script takes the snapshot JSON and writes a workbook when run with Node.js and the ChatGPT spreadsheet runtime. The workbook bundled with the results is a snapshot of this run.

The data download used in the run has SHA-256 `572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb`. The included result CSVs and workbook can be opened without downloading the raw data. `forecasts.csv` carries the daily actual and predicted units for every horizon, SKU, model and origin.

## How this fits target roles

| Role | Evidence in this project | Next evidence to add for a specific application |
|---|---|---|
| Demand Planning / Supply Chain Analyst | Baseline benchmarking, rolling validation, bias, SKU exceptions, service-versus-inventory scenarios | Evaluate across more SKU cohorts and seasons, then add intermittent-demand methods and compare at matched inventory. |
| Business Analyst / Operations Analytics | SQL extraction and data audit, a reproducible Python workflow, KPI definitions and an Excel workbook with filters | Turn exceptions into a recurring report and add an explicit reconciliation for source units and forecast outputs. |
| Supply Chain Product / Program | Weekly planner workflow, order decision, guardrail metrics and an offline policy comparison | Specify data and override requirements, pilot acceptance criteria, owner and rollback conditions. Use actual on-hand and supplier data for a shadow pilot. |

JD references used for scope: [Amazon Business Analyst, Innovation Lab](https://www.amazon.jobs/en/jobs/10581406/business-analyst-innovation-lab), [Unilever Sr. Executive Demand Planning](https://unilever.wd3.myworkdayjobs.com/en-US/Unilever_Experienced_Professionals/job/Delhi-Regional-Office/Sr-Executive-Demand-Planning_R-1189318-1), and [Zepto Product Manager I, Supply Chain](https://in.linkedin.com/jobs/view/product-manager-at-zepto-4495480646).


## Portable workbook export
After generating the JSON snapshot, install `openpyxl>=3.1,<4` and run `python build_workbook.py runs/workbook_snapshot.json runs/Retail_Demand_Planning_Portable.xlsx` (paths relative to this folder, or absolute paths). This standard Python alternative preserves six snapshot-backed sheets, filters, tables, freeze panes and a WAPE chart. It checks every table cell after reopening; it is a functional recreation, not pixel-identical to the old runtime export. The separate SKU walkthrough workbook is unchanged.


## Final portable workbook validation — 16 December 2026
Owner installed openpyxl 3.1.5 and executed the portable generator against the fresh raw-data-run JSON snapshot. Console validation passed: six sheets, 598 source cells, six tables, freeze panes and forecast chart. The uploaded XLSX was independently opened and checked for ZIP integrity, all six table ranges, freeze panes, chart presence and representative data; rendered previews of Forecast review, SKU review and Data audit inspected. Other sheets structurally inspected, not visually rendered. Functional recreation accepted; no pixel-identical or formula-driven planning claim. Data audit values are text in the source snapshot, not numeric formula inputs. Original workbook preserved. No outstanding required analytical or portability work; future extensions optional. All CV metrics remain unchanged. Workbook generated locally in ignored runs directory; not committed as a new binary snapshot.
