"""Replay direct 14-day forecasts with validation-selected replenishment buffers."""
import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "03_policy_comparison"))
from compare import BUFFER_PCTS, LEAD_TIMES, REVIEW_DAYS, calibrate, replay

BOOSTED = ("XGBoost", "XGBoost + Optuna")
BASELINES = ("Seasonal naive", "Weekday mean", "ARIMA")
LEAD_TIME = max(LEAD_TIMES)
MATCH_LIMIT = .10
CALIBRATION = {
    "Oct–Nov": "Aug–Sep calibration",
    "March–April": "Jan–Feb calibration",
    "June–July": "Jan–Feb calibration",
}


def scenarios(batch, sales, fixed=None):
    days = pd.date_range(batch.origin.min() + pd.Timedelta(days=1),
                         batch.origin.max() + pd.Timedelta(days=REVIEW_DAYS))
    skus = sorted(batch["sku"].unique())
    opening = sales.reindex(pd.date_range(end=days[0] - pd.Timedelta(days=1), periods=14))[skus].sum()
    demand = sales.loc[days, skus]
    subsequent = pd.date_range(days[-1] + pd.Timedelta(days=1), periods=7)
    next_sales = sales.loc[subsequent, skus].sum().to_numpy()
    for model, predictions in batch.groupby("model"):
        buffers = BUFFER_PCTS if fixed is None else fixed.loc[fixed["model"].eq(model), "buffer_pct"].unique()
        if not len(buffers):
            continue
        targets = predictions.pivot(index="origin", columns="sku", values="forecast").reindex(columns=skus)
        actual = predictions.pivot(index="origin", columns="sku", values="actual").reindex(columns=skus)
        if not np.array_equal(actual.to_numpy(), demand.to_numpy().reshape(-1, 7, len(skus)).sum(axis=1)):
            raise ValueError("Simulation actuals disagree with archived seven-day targets.")
        if not np.isfinite(targets.to_numpy()).all() or targets.shape[0] * REVIEW_DAYS != len(days):
            raise ValueError("Missing or noncontiguous simulation forecasts.")
        stats = replay(demand.to_numpy(), opening.to_numpy(dtype=np.int64), targets.to_numpy(),
                       LEAD_TIME, buffers, next_week_sales=next_sales)
        yield stats.assign(model=model, lead_time_days=LEAD_TIME,
                           demand_days=len(days), stockout_sku_day_pct=100 * stats.sku_days_with_unserved_units / demand.size)


def run(predictions_path, daily_path, output):
    predictions = pd.read_csv(predictions_path, dtype={"sku": str}, parse_dates=["origin"])
    sku_ids = set(predictions["sku"])
    daily = pd.read_csv(daily_path, dtype={"sku": str}, parse_dates=["day"])
    dates = pd.date_range(daily.day.min(), daily.day.max())
    sales = (daily[daily.sku.isin(sku_ids)].pivot(index="day", columns="sku", values="units")
             .reindex(dates).fillna(0).astype(int))
    weeks = predictions[predictions["horizon"].eq(7)]
    targets = predictions[predictions["horizon"].eq(14)].drop(columns="actual").merge(
        weeks[["period", "cohort", "sku", "origin", "model", "actual"]],
        on=["period", "cohort", "sku", "origin", "model"], validate="one_to_one",
    )
    grids = {}
    locked_sets = {}
    support = []
    for (period, cohort), batch in targets[targets.period.str.endswith("calibration")].groupby(["period", "cohort"]):
        grid = pd.concat(scenarios(batch, sales), ignore_index=True)
        grids[period, cohort] = grid
        for boosted in BOOSTED:
            for baseline in BASELINES:
                pair = grid[grid.model.isin([boosted, baseline])]
                limits = pair.groupby("model")["avg_closing_units_per_sku"].agg(["min", "max"])
                lower, upper = limits["min"].max(), limits["max"].min()
                support.append((period, cohort, boosted, baseline, lower, upper, upper > lower))
                if upper > lower:
                    locked_sets[period, cohort, boosted, baseline] = calibrate(pair)
    pd.DataFrame(support, columns=["calibration_period", "cohort", "xgboost_model", "baseline",
                                   "common_min", "common_max", "overlap"]).to_csv(output / "policy_support.csv", index=False)
    pd.concat([grid.assign(period=period, cohort=cohort) for (period, cohort), grid in grids.items()],
              ignore_index=True).to_csv(output / "policy_validation_grid.csv", index=False)
    results = []
    pairs = []
    for (period, cohort), batch in targets[~targets.period.str.endswith("calibration")].groupby(["period", "cohort"]):
        selected = [(key, choice) for key, choice in locked_sets.items()
                    if key[:2] == (CALIBRATION[period], cohort)]
        if not selected:
            continue
        planned = pd.concat([choice for _, choice in selected])
        evaluation = pd.concat(scenarios(batch, sales, planned), ignore_index=True)
        for (calibration, __, boosted, baseline), choice in selected:
            subset = choice.rename(columns=lambda c: f"validation_{c}" if c not in
                                  ["model", "buffer_pct", "budget_level", "target_units_per_sku"] else c)
            held = evaluation[evaluation.model.isin([boosted, baseline])]
            scored = subset.merge(held, on=["model", "buffer_pct"], validate="many_to_one")
            if len(scored) != len(choice):
                raise ValueError("Missing a locked evaluation configuration.")
            results.append(scored.assign(period=period, cohort=cohort,
                                         calibration_period=calibration, xgboost_model=boosted, baseline=baseline))
            for budget, group in scored.groupby("budget_level"):
                models = group.set_index("model")
                x, b = models.loc[boosted], models.loc[baseline]
                gap = abs(x.avg_closing_units_per_sku - b.avg_closing_units_per_sku) / (
                    (x.avg_closing_units_per_sku + b.avg_closing_units_per_sku) / 2
                )
                pairs.append((period, cohort, boosted, baseline, budget, x.avg_closing_units_per_sku,
                              b.avg_closing_units_per_sku, 100 * gap, gap <= MATCH_LIMIT,
                              x.fill_rate_pct, b.fill_rate_pct, x.fill_rate_pct - b.fill_rate_pct))
    pd.concat(results, ignore_index=True).to_csv(output / "policy_results.csv", index=False)
    comparisons = pd.DataFrame(pairs, columns=[
        "period", "cohort", "xgboost_model", "baseline", "budget_level", "xgb_closing_stock",
        "baseline_closing_stock", "stock_gap_pct", "within_10pct_stock", "xgb_fill_pct",
        "baseline_fill_pct", "xgb_minus_baseline_fill_pp",
    ])
    comparisons.to_csv(output / "policy_pairs.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("daily_sales", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.predictions, args.daily_sales, args.output)
