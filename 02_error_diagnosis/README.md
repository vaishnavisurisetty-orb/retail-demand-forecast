# Retail forecast error diagnosis

**Portfolio rebuild · Step 2 · December 2026**

ARIMA’s aggregate underforecast was concentrated in particular SKUs and weeks. Large invoices coincided with most of its missed units, while the seasonal-naive baseline tended to repeat large prior-week invoices even when the next week had no comparable invoice.

## Where ARIMA missed

| Measure | Finding |
|---|---:|
| 14-day bias across the full cohort | −11.72% |
| 14-day bias excluding SKU 22197 | +0.41% |
| 7-day bias across the full cohort | −13.26% |
| 7-day bias excluding SKU 22197 | −3.31% |
| Underforecast weeks for SKU 22197 | 7 of 8 |
| SKU-weeks with an ARIMA underforecast | 62 of 160 |

SKU 22197 contributed 9,736 units of net underforecast at seven days and represented 17% of held-out weekly sales volume. Other SKU errors offset one another at the portfolio level. The largest single weekly miss was SKU 84077 for the week starting 24 October 2011. ARIMA forecast 916 units, observed sales were 5,328 units, and one invoice contained 4,800 units.

## How often large invoices appeared in error weeks

I flagged a SKU-week when its largest invoice was above that SKU’s historical 95th-percentile invoice size and represented at least 25% of that week’s unit sales. The 95th percentile used invoices dated through the first validation origin, 14 August 2011. The 25% cutoff is an analyst-selected diagnostic threshold.

- **ARIMA.** The 41 flagged SKU-weeks represented 55% of actual sales volume and **83.2% of gross underforecast units** (28,744 of 34,536). At concentration cutoffs of 15% and 35%, the flagged shares of gross underforecast were 90.0% and 78.5%. Gross underforecast sums missed units in underforecast windows without offsetting them against overforecast windows.
- **Seasonal naive.** The 42 SKU-weeks preceded by a flagged week accounted for **74.2% of gross overforecast units**, and represented 33% of sales volume in the forecast weeks. When the prior week was flagged and the forecast week was unflagged, the baseline projected 30,908 units versus 11,956 sold, or **+158.5% bias** across those 29 SKU-weeks.
- **Portfolio weeks.** ARIMA’s largest weekly underforecast biases were −37.3% for the week starting 24 October and −36.4% for the week starting 7 November. Bias was positive in three of eight weeks.

These are retrospective associations. A large invoice in the forecast week is observable after the forecasting decision and serves only as an error diagnosis. The retail dataset provides recorded sales and no inventory history, so the analysis uses sales as a proxy for demand.

## Implication for replenishment testing

Compare the existing forecasts at similar stock levels using buffers calibrated on validation data. Report fill rate, closing inventory, and SKU-level shortfalls together, with a separate retrospective view for invoice-heavy weeks. Treat a bulk-order-aware forecast as a candidate for a fresh evaluation period. A prior-week invoice is observable at ordering time, and committed future orders could be used if timestamped commitments become available.

## Reproduce and verify

Run the script from the audit bundle using the Phase 1 forecasts and the original [UCI Online Retail II workbook](https://doi.org/10.24432/C5CG6D) by Daqing Chen, CC BY 4.0.

```bash
python diagnose.py /path/to/forecasts.csv /path/to/forecast_metrics.csv /path/to/online_retail_II.xlsx results
python summarize_run.py
```

Use the original project’s Python dependencies. The script reconciles invoice-level totals to saved forecast actuals over 1,260 SKU-days and checks the reported WAPE and bias against the original run. The primary diagnostic uses 20 SKUs across eight nonoverlapping seven-day windows starting 3 October through 21 November 2011. The 14-day figures use the same eight origins, with overlapping target windows. The CSVs retain the aggregate totals and SKU-week evidence for ARIMA, seasonal naive and the four-week weekday mean.
