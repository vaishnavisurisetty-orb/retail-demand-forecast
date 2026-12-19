"""Print comparison tables from a completed evaluation."""
from pathlib import Path
import pandas as pd

root = Path(__file__).parent / "results"
cohorts = pd.read_csv(root / "cohorts.csv", dtype={"sku": str})
scores = pd.read_csv(root / "policy_results.csv")
pairs = pd.read_csv(root / "pairwise_stock_matches.csv")
accuracy = pd.read_csv(root / "forecast_accuracy.csv")

print("Cohort profile")
print(cohorts.groupby("cohort")[["selection_units", "selling_days"]].agg(["min","median","max"]))
print("Locked policies at mid target")
print(scores[scores["budget_level"].eq(2)][[
    "evaluation_period","cohort","model","buffer_pct","target_units_per_sku",
    "avg_closing_units_per_sku","holdout_avg_closing_units_per_sku",
    "holdout_avg_inventory_position_per_sku","holdout_demand_proxy_units",
    "holdout_fill_rate_pct","holdout_sku_days_with_unserved_units",
]].round(2).to_string(index=False))
print("Matched pairs")
print(pairs[pairs["within_10pct_stock"]].round(2).to_string(index=False))
print("Weekday mean and ARIMA comparisons")
print(pairs[pairs["model_a"].eq("Weekday mean")].round(2).to_string(index=False))
print("Forecast accuracy, 14-day evaluation")
print(accuracy[(accuracy["horizon"].eq(14)) & accuracy["period"].ne("Validation")].round(2).to_string(index=False))
