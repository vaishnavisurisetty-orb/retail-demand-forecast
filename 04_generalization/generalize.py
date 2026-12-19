"""Test locked replenishment policies across two unscored periods and cohorts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from statsmodels.tools.sm_exceptions import ConvergenceWarning
from statsmodels.tsa.statespace.sarimax import SARIMAX

from compare import BUFFER_PCTS, MODELS, REVIEW_DAYS, calibrate, matched_pairs, replay

COHORT_END = pd.Timestamp("2011-01-02")
LEAD_TIME = 7
HORIZON = LEAD_TIME + REVIEW_DAYS
COHORT_SIZE = 12
PERIODS = {
    "Validation": ("2011-01-03", "2011-02-13"),
    "March–April": ("2011-03-07", "2011-04-17"),
    "June–July": ("2011-06-06", "2011-07-17"),
}


def select_skus(daily):
    history = daily[daily["day"].between(COHORT_END - pd.Timedelta(days=179), COHORT_END)]
    profile = history.groupby("sku", as_index=False).agg(
        selection_units=("units", "sum"), selling_days=("day", "nunique"), last_sale=("day", "max"),
    )
    recent = profile["last_sale"].ge(COHORT_END - pd.Timedelta(days=27))
    fast = (profile[recent & profile["selling_days"].ge(60)]
            .sort_values(["selection_units", "sku"], ascending=[False, True]).head(COHORT_SIZE))
    # Sample across the slower cohort's historical unit distribution to avoid
    # choosing just the largest sellers within that group.
    slow = (profile[recent & profile["selling_days"].between(15, 45)]
            .sort_values(["selection_units", "sku"]))
    if len(fast) != COHORT_SIZE or len(slow) < COHORT_SIZE * 2:
        raise ValueError("Insufficient eligible SKUs for the planned cohorts.")
    positions = np.floor((np.arange(COHORT_SIZE) + 0.5) * len(slow) / COHORT_SIZE).astype(int)
    cohort = pd.concat([fast.assign(cohort="Active"),
                        slow.iloc[positions].assign(cohort="Slower-moving")], ignore_index=True)
    cohort["selection_end"] = COHORT_END
    return cohort


def predict_three(history):
    seasonal = np.resize(history[-7:], HORIZON)
    weekday = np.resize(history[-28:].reshape(4, 7).mean(axis=0), HORIZON)
    fallback = True
    arima = seasonal
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            result = SARIMAX(history, order=(1, 0, 1), trend="c").fit(disp=False, maxiter=100)
        estimate = np.asarray(result.forecast(HORIZON))
        if result.mle_retvals["converged"] and np.isfinite(estimate).all():
            arima = np.maximum(0, estimate)
            fallback = False
    except (ValueError, np.linalg.LinAlgError, FloatingPointError):
        pass
    return (seasonal, weekday, arima), fallback


def forecast_sku(job):
    sku, sales, origins = job
    rows = []
    for origin in origins:
        history = sales.loc[:origin].to_numpy(dtype=float)
        if len(history) < 28:
            raise ValueError("Forecast requires at least 28 prior days.")
        forecasts, fallback = predict_three(history)
        for model, daily in zip(MODELS, forecasts):
            rows.append((sku, origin, model, daily[:7].sum(), daily.sum(), model == "ARIMA" and fallback))
    return rows


def assert_phase_one_forecasts(original, daily):
    original = pd.read_csv(original, dtype={"sku": str}, parse_dates=["origin", "day"])
    reference = original[original["model"].isin(MODELS) & original["sku"].eq("22197")
                         & original["origin"].isin(pd.to_datetime(["2011-10-02", "2011-11-20"]))]
    if len(reference) != 2 * HORIZON * len(MODELS):
        raise ValueError("Missing Phase 1 reference forecasts.")
    history = (daily[daily["sku"].eq("22197")].set_index("day")["units"]
               .reindex(pd.date_range(daily["day"].min(), reference["origin"].max()), fill_value=0))
    for origin, batch in reference.groupby("origin"):
        forecasts, _ = predict_three(history.loc[:origin].to_numpy(dtype=float))
        for model, estimate in zip(MODELS, forecasts):
            want = batch[batch["model"].eq(model)].sort_values("lead_day")["forecast"]
            if not np.allclose(estimate, want, rtol=1e-7, atol=1e-7):
                raise ValueError(f"Disagrees with Phase 1 {model} forecast at {origin.date()}.")


def score_period(label, cohort, sales, combinations, pool):
    start_text, end_text = PERIODS[label]
    days = pd.date_range(start_text, end_text)
    origins = days[::REVIEW_DAYS] - pd.Timedelta(days=1)
    initial_days = pd.date_range(end=origins[0], periods=14)
    forecasts = pd.DataFrame(
        [row for group in pool.map(forecast_sku, [(sku, sales[sku], origins) for sku in sales]) for row in group],
        columns=["sku", "origin", "model", "forecast_7", "forecast_14", "fallback"],
    )
    metric_rows = []
    policies = []
    for group, members in cohort.groupby("cohort"):
        skus = members["sku"].tolist()
        demand = sales.loc[days, skus].to_numpy()
        initial = sales.loc[initial_days, skus].sum().to_numpy(dtype=np.int64)
        for model in MODELS:
            f = forecasts[forecasts["model"].eq(model) & forecasts["sku"].isin(skus)].copy()
            f["actual_7"] = [sales.loc[origin + pd.Timedelta(days=1):origin + pd.Timedelta(days=7), sku].sum()
                             for sku, origin in zip(f["sku"], f["origin"])]
            f["actual_14"] = [sales.loc[origin + pd.Timedelta(days=1):origin + pd.Timedelta(days=14), sku].sum()
                              for sku, origin in zip(f["sku"], f["origin"])]
            metric_rows.append(f.assign(period=label, cohort=group))
            target = f.pivot(index="origin", columns="sku", values="forecast_14").reindex(
                index=origins, columns=skus,
            ).to_numpy()
            buffers = BUFFER_PCTS if combinations is None else np.sort(
                combinations.loc[combinations["cohort"].eq(group)
                                 & combinations["model"].eq(model), "buffer_pct"].unique(),
            )
            policies.append(replay(demand, initial, target, LEAD_TIME, buffers).assign(
                model=model, cohort=group, period=label, lead_time_days=LEAD_TIME,
            ))
    return pd.concat(policies, ignore_index=True), pd.concat(metric_rows, ignore_index=True)


def calibration_sets(grid):
    selections = []
    support = []
    for cohort, group in grid.groupby("cohort"):
        ranges = group.groupby("model")["avg_closing_units_per_sku"].agg(["min", "max"])
        candidates = [tuple(MODELS), *combinations(MODELS, 2)]
        for methods in candidates:
            label = " / ".join(methods)
            low = ranges.loc[list(methods), "min"].max()
            high = ranges.loc[list(methods), "max"].min()
            applicable = high > low
            support.append({
                "cohort": cohort, "methods": label, "common_min": low, "common_max": high,
                "positive_overlap": applicable,
            })
        all_three = support[-len(candidates)]["positive_overlap"]
        for methods in candidates:
            if (len(methods) == 3) != all_three:
                continue
            bounds = ranges.loc[list(methods)]
            if bounds["max"].min() <= bounds["min"].max():
                continue
            label = " / ".join(methods)
            selections.append(calibrate(group[group["model"].isin(methods)]).assign(
                cohort=cohort, calibration_group=label,
            ))
    return pd.concat(selections, ignore_index=True), pd.DataFrame(support)


def summarize_forecasts(detail):
    rows = []
    for horizon in (7, 14):
        actual = f"actual_{horizon}"
        error = detail[f"forecast_{horizon}"] - detail[actual]
        stats = detail.assign(signed=error, absolute=error.abs()).groupby(
            ["period", "cohort", "model"], as_index=False,
        ).agg(actual=(actual, "sum"), signed=("signed", "sum"),
              absolute=("absolute", "sum"), fallbacks=("fallback", "sum"), windows=("sku", "size"))
        stats["bias_pct"] = 100 * stats["signed"] / stats["actual"]
        stats["wape_pct"] = 100 * stats["absolute"] / stats["actual"]
        rows.append(stats.assign(horizon=horizon))
    return pd.concat(rows, ignore_index=True)


def run(prepared, original, output, workers):
    daily = pd.read_csv(prepared, dtype={"sku": str}, parse_dates=["day"])
    assert_phase_one_forecasts(original, daily)
    cohort = select_skus(daily)
    dates = pd.date_range(daily["day"].min(), daily["day"].max())
    sales = (daily[daily["sku"].isin(cohort["sku"])].pivot(index="day", columns="sku", values="units")
             .reindex(dates).fillna(0).astype(np.int64))
    output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        grid, val_detail = score_period("Validation", cohort, sales, None, pool)
        grid.to_csv(output / "validation_grid.csv", index=False)
        print(grid.groupby(["cohort","model"])["avg_closing_units_per_sku"].agg(["min","max"]).to_string(), flush=True)
        locked, support = calibration_sets(grid)
        support.to_csv(output / "validation_support.csv", index=False)
        locked.to_csv(output / "locked_validation_buffers.csv", index=False)
        print("Locked validation buffers for both cohorts before scoring the evaluation periods.", flush=True)
        evaluated = []
        pairwise = []
        all_details = [val_detail]
        keys = ["model", "cohort", "lead_time_days", "buffer_pct"]
        for label in ("March–April", "June–July"):
            policy, detail = score_period(label, cohort, sales, locked, pool)
            merged = locked.merge(
                policy.drop(columns="period").rename(columns={
                    key: f"holdout_{key}" for key in policy.columns if key not in keys + ["period"]
                }),
                on=keys, validate="many_to_one",
            ).assign(evaluation_period=label)
            if len(merged) != len(locked) or not (
                merged["holdout_served_units"] + merged["holdout_unserved_units"]
            ).eq(merged["holdout_demand_proxy_units"]).all():
                raise ValueError("Evaluation policies are incomplete or did not reconcile.")
            evaluated.append(merged)
            all_details.append(detail)
            for (name, calibration_group), group in merged.groupby(["cohort", "calibration_group"]):
                comparisons = matched_pairs(group, models=group["model"].unique())
                pairwise.append(comparisons.assign(cohort=name, calibration_group=calibration_group,
                                                   evaluation_period=label))
            print(f"Completed {label}.", flush=True)

    details = pd.concat(all_details, ignore_index=True)
    for name, table in {
        "cohorts": cohort, "validation_grid": grid, "policy_results": pd.concat(evaluated, ignore_index=True),
        "pairwise_stock_matches": pd.concat(pairwise, ignore_index=True), "forecast_windows": details,
        "forecast_accuracy": summarize_forecasts(details),
    }.items():
        table.to_csv(output / f"{name}.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("daily_sales", type=Path)
    parser.add_argument("phase_one_forecasts", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("--workers", type=int, default=7)
    args = parser.parse_args()
    run(args.daily_sales, args.phase_one_forecasts, args.results, args.workers)
