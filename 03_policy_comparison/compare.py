"""Calibrate replenishment buffers on validation, then replay locked policies."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


MODELS = ["Seasonal naive", "Weekday mean", "ARIMA"]
LEAD_TIMES = [3, 7]
REVIEW_DAYS = 7
BUFFER_PCTS = np.arange(0, 201, 1)
BUDGET_QUANTILES = [0.25, 0.5, 0.75]
MATCH_TOLERANCE = 0.10


def replay(demand, initial_stock, forecasts, lead_time, buffer_pcts, *, next_week_sales=None):
    """One buffer per simulation row and one SKU per column."""
    stock = np.broadcast_to(initial_stock, (len(buffer_pcts), len(initial_stock))).copy()
    arrivals = np.zeros((len(demand) + lead_time, *stock.shape), dtype=np.int64)
    outstanding = np.zeros_like(stock)
    inventory_sum = np.zeros_like(stock)
    inventory_position_sum = np.zeros_like(stock)
    served = np.zeros_like(stock)
    shortfall_days = np.zeros_like(stock)
    for day, actual in enumerate(demand):
        stock += arrivals[day]
        outstanding -= arrivals[day]
        if day % REVIEW_DAYS == 0:
            target = np.ceil(forecasts[day // REVIEW_DAYS] * (1 + buffer_pcts[:, None] / 100))
            order = np.maximum(0, target - stock - outstanding).astype(np.int64)
            arrivals[day + lead_time] = order
            outstanding += order
        shipped = np.minimum(stock, actual)
        stock -= shipped
        served += shipped
        shortfall_days += shipped < actual
        inventory_sum += stock
        inventory_position_sum += stock + outstanding
    sold = demand.sum(axis=0)
    if not np.array_equal(stock + served, initial_stock + arrivals[:len(demand)].sum(axis=0)):
        raise ValueError("Inventory movement failed reconciliation.")
    if np.any(served > sold) or np.any(stock < 0) or np.any(outstanding < 0):
        raise ValueError("Simulated inventory state is invalid.")
    sku_days = demand.size
    result = pd.DataFrame({
        "buffer_pct": buffer_pcts,
        "demand_proxy_units": sold.sum(),
        "served_units": served.sum(axis=1),
        "unserved_units": sold.sum() - served.sum(axis=1),
        "fill_rate_pct": 100 * served.sum(axis=1) / sold.sum(),
        "avg_closing_units_per_sku": inventory_sum.sum(axis=1) / sku_days,
        "avg_inventory_position_per_sku": inventory_position_sum.sum(axis=1) / sku_days,
        "sku_days_with_unserved_units": shortfall_days.sum(axis=1),
        "ending_inbound_units_per_sku": outstanding.mean(axis=1),
    })
    if next_week_sales is not None:
        result["ending_stock_units_per_sku"] = stock.mean(axis=1)
        result["ending_excess_over_next_week_sales_units_per_sku"] = (
            np.maximum(0, stock - next_week_sales).mean(axis=1)
        )
    return result


def get_cases(forecasts, sales, buffers=BUFFER_PCTS):
    cases = []
    for split, batch in forecasts.groupby("split", sort=False):
        origins = pd.DatetimeIndex(batch["origin"].drop_duplicates().sort_values())
        first_day = origins[0] + pd.Timedelta(days=1)
        days = pd.date_range(first_day, periods=REVIEW_DAYS * len(origins))
        if list(days[::REVIEW_DAYS] - pd.Timedelta(days=1)) != list(origins):
            raise ValueError(f"Expected contiguous weekly origins for {split}.")
        prior = pd.date_range(end=origins[0], periods=14)
        initial = sales.loc[prior].sum().to_numpy(dtype=np.int64)
        demand = sales.loc[days].to_numpy(dtype=np.int64)
        for model in MODELS:
            for lead_time in LEAD_TIMES:
                eligible = batch[(batch["model"] == model) & (batch["lead_day"] <= REVIEW_DAYS + lead_time)]
                totals = eligible.groupby(["origin", "sku"])["forecast"].sum().unstack("sku")
                horizon = totals.reindex(index=origins, columns=sales.columns).to_numpy()
                if not np.isfinite(horizon).all() or (horizon < 0).any():
                    raise ValueError(f"Invalid forecast totals for {split}, {model}, {lead_time}.")
                result = replay(demand, initial, horizon, lead_time, buffers)
                cases.append(result.assign(
                    split=split, model=model, lead_time_days=lead_time,
                    start=days[0], end=days[-1],
                ))
    return pd.concat(cases, ignore_index=True)


def calibrate(validation):
    # Select all common budget levels using results from the validation split only.
    chosen = []
    for lead_time, group in validation.groupby("lead_time_days"):
        ranges = group.groupby("model")["avg_closing_units_per_sku"].agg(["min", "max"])
        low, high = ranges["min"].max(), ranges["max"].min()
        if high <= low:
            raise ValueError(f"No common validation inventory support for lead time {lead_time}.")
        for index, fraction in enumerate(BUDGET_QUANTILES, start=1):
            budget = low + (high - low) * fraction
            for _, method in group.groupby("model"):
                gap = (method["avg_closing_units_per_sku"] - budget).abs()
                ranked = method.assign(budget_gap=gap).sort_values(["budget_gap", "buffer_pct"])
                chosen.append(ranked.iloc[0].drop(labels="budget_gap").to_dict() | {
                    "budget_level": index, "target_units_per_sku": budget,
                    "validation_common_min": low, "validation_common_max": high,
                })
    return pd.DataFrame(chosen)


def matched_pairs(locked):
    pairs = []
    for (lead, budget), group in locked.groupby(["lead_time_days", "budget_level"]):
        group = group.set_index("model")
        for index, model_a in enumerate(MODELS):
            for model_b in MODELS[index + 1:]:
                a, b = group.loc[model_a], group.loc[model_b]
                avg_a, avg_b = a.holdout_avg_closing_units_per_sku, b.holdout_avg_closing_units_per_sku
                gap = abs(avg_b - avg_a) / ((avg_a + avg_b) / 2)
                pairs.append({
                    "lead_time_days": lead, "budget_level": budget, "model_a": model_a, "model_b": model_b,
                    "stock_a": avg_a, "stock_b": avg_b, "stock_gap_pct": 100 * gap,
                    "fill_a_pct": a.holdout_fill_rate_pct, "fill_b_pct": b.holdout_fill_rate_pct,
                    "fill_b_minus_a_pp": b.holdout_fill_rate_pct - a.holdout_fill_rate_pct,
                    "within_10pct_stock": gap <= MATCH_TOLERANCE,
                })
    return pd.DataFrame(pairs)


def run(forecast_path, daily_path, original_policy, output):
    output.mkdir(parents=True, exist_ok=True)
    forecasts = pd.read_csv(forecast_path, dtype={"sku": str}, parse_dates=["origin", "day"])
    forecasts = forecasts[forecasts["model"].isin(MODELS)]
    daily = pd.read_csv(daily_path, dtype={"sku": str}, parse_dates=["day"])
    dates = pd.date_range(forecasts["origin"].min() - pd.Timedelta(days=13), forecasts["day"].max())
    sales = daily[daily["sku"].isin(forecasts["sku"])].pivot(index="day", columns="sku", values="units")
    sales = sales.reindex(dates).fillna(0).astype(np.int64)
    observed = forecasts[["day", "sku", "actual"]].drop_duplicates()
    expected = sales.stack().rename("reconstructed").rename_axis(["day", "sku"]).reset_index()
    checked = observed.merge(expected, on=["day", "sku"], how="left", validate="one_to_one")
    if not checked["actual"].eq(checked["reconstructed"]).all():
        raise ValueError("Daily sales differ from the forecast run's observed values.")

    validation = get_cases(forecasts[forecasts["split"].eq("validation")], sales)
    calibration = calibrate(validation)
    # Lock validation selections before the holdout is evaluated. The full holdout
    # grid is also exported for a separately labeled retrospective curve.
    holdout = get_cases(forecasts[forecasts["split"].eq("holdout")], sales)
    keys = ["lead_time_days", "model", "buffer_pct"]
    locked = calibration.merge(holdout.drop(columns="split").rename(
        columns={column: f"holdout_{column}" for column in holdout.columns if column not in keys + ["split"]},
    ), on=keys, validate="many_to_one")
    previous = pd.read_csv(original_policy)
    parity = holdout.merge(previous, on=keys, validate="one_to_one")
    if len(parity) != len(previous):
        raise ValueError("Missing prior scenarios for the reproduction check.")
    checks = [
        ("avg_closing_units_per_sku", "avg_end_of_day_units_per_sku"),
        ("served_units_x", "served_units_y"), ("fill_rate_pct_x", "fill_rate_pct_y"),
        ("sku_days_with_unserved_units_x", "sku_days_with_unserved_units_y"),
    ]
    if not all(np.allclose(parity[a], parity[b]) for a, b in checks):
        raise ValueError("New replay did not match the original held-out simulation.")
    for name, table in {
        "validation_grid": validation, "holdout_grid_descriptive": holdout,
        "locked_policy_results": locked, "pairwise_stock_matches": matched_pairs(locked),
    }.items():
        table.to_csv(output / f"{name}.csv", index=False)
    print(f"Reproduced all {len(parity)} original policy scenarios.")
    print(locked[["lead_time_days", "budget_level", "target_units_per_sku", "model", "buffer_pct",
                   "avg_closing_units_per_sku", "holdout_avg_closing_units_per_sku", "holdout_fill_rate_pct",
                   "holdout_avg_inventory_position_per_sku"]].round(2).to_string(index=False))
    print(matched_pairs(locked).round(2).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecasts", type=Path)
    parser.add_argument("daily_sales", type=Path)
    parser.add_argument("original_policy", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.forecasts, args.daily_sales, args.original_policy, args.output)
