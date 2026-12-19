# Retail Demand Forecasting & Replenishment Analytics

This bundle documents the December 2026 rebuild and its XGBoost extension.

| Folder | Contents |
|---|---|
| `01_forecasting/` | SQL preparation, Python forecasting and inventory simulation, diagnostics, workbook builder, dependencies, and benchmark outputs |
| `02_error_diagnosis/` | Invoice analysis code, reconciliation scripts, and SKU-week results |
| `03_policy_comparison/` | Buffer calibration, stock-matched replenishment comparison, chart, and results |
| `04_generalization/` | Evaluation across two historical periods and two SKU cohorts, chart, and results |
| `05_xgboost/` | Global XGBoost, Optuna tuning, TreeSHAP, rolling-origin forecasts, and replenishment benchmarks |
| `walkthrough/` | Excel example for SKU 22197 |

Start with `01_forecasting/README.md` for the UCI Online Retail II source, data preparation, and Python environment. Install the dependencies in `01_forecasting/requirements.txt`; the chart scripts additionally use Matplotlib. The later stage READMEs give invocation examples using the prepared daily sales and the Phase 1 results. Run each command from its stage folder or supply absolute file paths. The supplied CSVs, charts, and Excel files can be reviewed immediately. The raw UCI workbook is downloaded separately. The Phase 1 workbook export uses the ChatGPT spreadsheet runtime as documented in that stage.

This portfolio snapshot includes the analysis code, reproducibility instructions, and derived results. Obtain the original dataset separately using the Phase 1 instructions.

## Release highlights

- Validation-selected ARIMA reduced 14-day holdout WAPE from 65.79% to 53.38% (18.86% relative), on 20 SKUs and eight origins. Other models beat ARIMA on holdout; selection was not retroactively changed.
- 83.23% of seven-day ARIMA gross shortfall occurred in SKU-weeks flagged for unusually large invoices (160 SKU-weeks).
- In June–July, a four-week weekday mean improved simulated unit fill by 7.02–11.17 percentage points versus seasonal naive for 12 active SKUs, with achieved stock differences of 1.96–5.68% across three calibrated targets.

## Setup and verification

From the repository root, with Python 3.12:

```bash
python -m venv .venv
# Activate the environment for your platform.
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

The four archived-result tests recompute the CV evidence without the raw dataset. For full model reproduction, follow the stage READMEs in order; use fresh output folders rather than overwriting archived evidence. The original Excel builder requires the ChatGPT spreadsheet runtime; the supplied XLSX files are usable snapshots. Raw sales are a demand proxy, and fill rates are simulated, not realized. See `RELEASE_AUDIT.md` for the scope of verification.


## Reproduction update — 16 December 2026
All four phases rerun by the project owner from raw data on Windows; see [REPRODUCIBILITY_REPORT.md](REPRODUCIBILITY_REPORT.md) for verified claims and numerical differences. Portable workbook builder: install root requirements, then run `python 01_forecasting/build_workbook.py runs/workbook_snapshot.json runs/Retail_Demand_Planning_Portable.xlsx`. The script validates all snapshot cells, table ranges, freeze panes and chart presence. Original workbook is preserved; visual equivalence is not asserted.


## Final portable workbook validation — 16 December 2026
Owner installed openpyxl 3.1.5 and executed the portable generator against the fresh raw-data-run JSON snapshot. Console validation passed: six sheets, 598 source cells, six tables, freeze panes and forecast chart. The uploaded XLSX was independently opened and checked for ZIP integrity, all six table ranges, freeze panes, chart presence and representative data; rendered previews of Forecast review, SKU review and Data audit inspected. Other sheets structurally inspected, not visually rendered. Functional recreation accepted; no pixel-identical or formula-driven planning claim. Data audit values are text in the source snapshot, not numeric formula inputs. Original workbook preserved. No outstanding required analytical or portability work; future extensions optional. All CV metrics remain unchanged. Workbook generated locally in ignored runs directory; not committed as a new binary snapshot.

## Phase 5 · Global XGBoost

The [XGBoost extension](05_xgboost/README.md) compares direct 7- and 14-day boosted forecasts with three archived baselines and replays validation-calibrated inventory policies. See the [benchmark findings](05_xgboost/RESULTS.md) for supported results and scope.
