# Replenishment policy comparison

**Retail demand forecasting project · Step 3 · December 2026**

At a seven-day supplier lead time, the **four-week weekday mean** delivered **1.60–2.13 percentage points more unit fill** than ARIMA across all three validation targets. Their achieved holdout closing stock differed by **2.44–5.12%**. The weekday mean is the strongest candidate for a fresh evaluation in this setup.

## Seven-day supplier lead time

Each inventory target is the same across models on validation. Numbers in the stock and fill columns are achieved on holdout. A pair is classified as comparable when its achieved average closing stock differs by at most 10% of the pair mean.

| Target stock on validation (units/SKU) | Weekday mean holdout stock | ARIMA holdout stock | Weekday mean fill | ARIMA fill | Fill gain |
|---:|---:|---:|---:|---:|---:|
| 1,112 | 909 | 888 | 83.15% | 81.02% | +2.13 pp |
| 1,445 | 1,202 | 1,244 | 88.55% | 86.42% | +2.13 pp |
| 1,777 | 1,516 | 1,596 | 91.44% | 89.84% | +1.60 pp |

At the middle target, the weekday mean served **1,970 more units** in the simulation with approximately **42 fewer closing units per SKU** on average. Its average inventory position, which also includes goods on order, was **1,888 units per SKU** versus **1,861** for ARIMA. The service improvement therefore came with about **28 more units per SKU** in total inventory position at this target.

## Seasonal naive and three-day sensitivity

At seven days, seasonal naive held **51–52% more stock as a share of the pair average** than the weekday mean at equivalent validation targets. The resulting service rates reflect different stock commitments. One descriptive comparison across different validation targets produced close realized stocks. The weekday mean’s highest target delivered **91.44% fill with 1,516 units per SKU**, and seasonal naive’s lowest target delivered **83.81% with 1,545 units per SKU**. Both buffers were set before holdout. This pair was identified retrospectively based on its achieved inventory.

At three days, only one same-target weekday-mean/ARIMA pair met the 10% tolerance. The weekday mean delivered **91.56% fill at 1,430 units per SKU** versus **88.16% at 1,315** for ARIMA. The weekday mean carried **8.35% more stock as a share of the pair average**. That makes the seven-day comparison stronger.

## How the comparison works

- **Data.** 20 active SKUs from [UCI Online Retail II](https://doi.org/10.24432/C5CG6D), Daqing Chen, CC BY 4.0. The six validation weeks covered 15 August–25 September 2011. The eight holdout weeks covered 3 October–27 November 2011.
- **Simulation.** Each model placed weekly orders using forecasts over the review period plus supplier lead time. Simulations start each split with the same 14 days of trailing sales as stock and no open orders. Orders arrive after a fixed lead time. Inventory position includes on-hand stock and open orders. Unserved units are lost. The underlying data contains sales, so sales stand in for demand and all stock and service outcomes are simulated.
- **Calibration.** The three budget targets are at 25%, 50%, and 75% through the inventory range all three models could achieve on validation. For each model and target, the fixed stock buffer closest to the target was chosen from 0–200% in one-point steps, with ties going to the smaller buffer. These are grid values for a controlled comparison. The fitted buffers are **66%, 101%, and 136%** for the weekday mean at seven days. Treat them as experiment settings rather than production recommendations.
- **Evaluation.** Buffers were fixed before scoring the holdout. The saved holdout had already been examined in earlier project steps. The results support a candidate for fresh validation. The exported full holdout grid is descriptive and was not used to select the locked cases.
- **Verification.** Transaction totals reconcile to the existing backtest inputs. The new simulation reproduced served units, fill rate, average closing stock, and SKU-days with unserved units for all 12 original scenarios. Stock movement was checked on each simulation run.

## Reproduce

Use the regenerated Phase 1 artifacts and Python dependencies. The chart script also uses Matplotlib.

```bash
python compare.py /path/to/forecasts.csv /path/to/prepared/daily_sales.csv /path/to/policy_simulation.csv results
python plot.py results/locked_policy_results.csv results/Holdout_Stock_and_Fill_Rate.png
```

The locked results and pairwise stock-match CSVs contain the numbers used in this report. The chart plots achieved holdout stock and fill rate for all locked cases.
