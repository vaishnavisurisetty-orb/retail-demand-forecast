# Release audit — 16 December 2026

## Verified in release environment
- All 50 original files recovered from the source ZIP; all Python modules compile.
- Four automated archived-result tests passed: recomputed forecast WAPE from daily forecasts aggregated to SKU/origin, invoice-flag shortfall share, stock-matched fill-rate differences and source-line reconciliation.
- No raw data included. Added root dependency manifest and ignore rules.

## Evidence map
| Claim | Source |
|---|---|
| 1,067,371 transaction lines | 01_forecasting/results/data_audit.csv |
| 18.86% relative 14-day WAPE reduction | 01_forecasting/results/forecasts.csv and forecast_metrics.csv |
| 83.23% seven-day ARIMA gross shortfall in flagged SKU-weeks | 02_error_diagnosis/results/sku_week_detail.csv |
| 7.02–11.17 pp fill improvement, stock gaps 1.96–5.68% | 04_generalization/results/pairwise_stock_matches.csv |

## Outstanding checks
- Full raw-data rerun blocked by DNS resolution failure for archive.ics.uci.edu. Archived output verification is not a fresh model fit or inventory replay.
- Original workbook regeneration depends on ChatGPT spreadsheet runtime; bundled workbook snapshots retained unchanged.
- Remote repository creation and push not performed; available GitHub connector lacks repository creation.
- Do not represent archived checks as independent raw-data validation. Do not infer actual lost sales, achieved business fill rates, or transfer to another retailer from the simulation.


## Subsequent closure — 16 December 2026
The historical blockers above are superseded by the verified source publication and successful owner-run raw-data reproduction documented in REPRODUCIBILITY_REPORT.md. All three CV claims reproduced at stated precision. Portable workbook code added; user-side execution and visual review still pending.


## Final portable workbook validation — 16 December 2026
Owner installed openpyxl 3.1.5 and executed the portable generator against the fresh raw-data-run JSON snapshot. Console validation passed: six sheets, 598 source cells, six tables, freeze panes and forecast chart. The uploaded XLSX was independently opened and checked for ZIP integrity, all six table ranges, freeze panes, chart presence and representative data; rendered previews of Forecast review, SKU review and Data audit inspected. Other sheets structurally inspected, not visually rendered. Functional recreation accepted; no pixel-identical or formula-driven planning claim. Data audit values are text in the source snapshot, not numeric formula inputs. Original workbook preserved. No outstanding required analytical or portability work; future extensions optional. All CV metrics remain unchanged. Workbook generated locally in ignored runs directory; not committed as a new binary snapshot.
