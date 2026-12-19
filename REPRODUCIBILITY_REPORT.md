# Raw-data reproduction audit — 16 December 2026

User executed all stages locally on Windows from release 9a0a235d1dce1caea3166d9788b4fc81be92a43b, using the original UCI Online Retail II workbook and separate ignored runs directories. Evidence: user-supplied console transcripts reviewed in the project chat; not a second independent rerun by the assistant. Archived outputs retained.

| Check | Fresh result | Conclusion |
|---|---|---|
| Data preparation | 1,067,371 raw; 955,851 eligible; 111,520 excluded; 4,696 SKUs; 503,188 nonzero SKU-days | Counts reproduced |
| 14-day baseline WAPE | 65.7885918% | Match |
| 14-day validation-selected ARIMA WAPE | 53.3783896% | 18.86% relative reduction, CV claim reproduced |
| Weekday mean / SARIMA / calendar SARIMAX WAPE | 52.4949595 / 52.3707935 / 52.0851450% | Calendar SARIMAX differs from archived 52.29% |
| Invoice reconciliation | 1,260 SKU-days; 160 SKU-weeks; 41 flagged | Match |
| Gross ARIMA shortfall | 34,536.35165 units | Match at reported precision |
| Flagged shortfall | 28,744.37672 units, 83.23% | CV claim reproduced |
| Phase 3 | 12 original scenarios reproduced; three 7-day matched weekday mean advantages 2.13322, 2.12782, 1.60397 pp; stock gaps 2.43705, 3.42069, 5.11508% | Match |
| Phase 4 active June–July | 11.17023, 8.60501, 7.02458 pp; stock gaps 1.96067, 3.30614, 5.67621% | CV claim reproduced |
| Phase 4 slower June–July | 19.74865, 21.36445, 22.80072 pp | Match |
| Phase 4 negative findings | No March–April matches; one weekday mean/ARIMA match out of 12, ARIMA +1.54072 pp | Match |

Fresh environment: Python 3.10.11, numpy 2.2.6, pandas 2.3.3, scipy 1.15.3, statsmodels 0.14.6, python-calamine 0.8.3, matplotlib 3.10.9. Original documentation cites Python 3.12. Fresh calendar SARIMAX fallbacks: two validation, zero holdout; archive one each. Fresh Phase 4 ARIMA fallback counts zero, archive one evaluation fallback. Initialization warnings occurred but execution completed. Small ARIMA floating-point differences and differing optimizer fallback behavior are observed; exact underlying cause not established. Numerical agreement of reported conclusions, not byte-for-byte equivalence.

PowerShell rendered UTF-8 en dashes incorrectly in the terminal; CSV labels remain readable with Get-Content -Encoding UTF8. No substantive numerical discrepancy in CV claims.

All results remain historical sales-proxy and simulated policy outcomes, not realized commercial impact. Portable workbook validation is separate.


## Final portable workbook validation — 16 December 2026
Owner installed openpyxl 3.1.5 and executed the portable generator against the fresh raw-data-run JSON snapshot. Console validation passed: six sheets, 598 source cells, six tables, freeze panes and forecast chart. The uploaded XLSX was independently opened and checked for ZIP integrity, all six table ranges, freeze panes, chart presence and representative data; rendered previews of Forecast review, SKU review and Data audit inspected. Other sheets structurally inspected, not visually rendered. Functional recreation accepted; no pixel-identical or formula-driven planning claim. Data audit values are text in the source snapshot, not numeric formula inputs. Original workbook preserved. No outstanding required analytical or portability work; future extensions optional. All CV metrics remain unchanged. Workbook generated locally in ignored runs directory; not committed as a new binary snapshot.
