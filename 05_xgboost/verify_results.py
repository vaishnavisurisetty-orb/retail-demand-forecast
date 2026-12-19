"""Independently check archived Phase 5 forecasts, attribution, and policy totals."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def verify(path):
    def load(name):
        for suffix in (".csv", ".csv.gz"):
            source = path / f"{name}{suffix}"
            if source.is_file():
                return pd.read_csv(source, dtype={"sku": str})
        raise FileNotFoundError(name)

    forecasts = load("predictions")
    keys = ["period", "cohort", "sku", "origin", "horizon"]
    assert forecasts.groupby(keys)["model"].nunique().eq(5).all()
    assert forecasts.groupby(keys)["actual"].nunique().eq(1).all()
    assert not forecasts.duplicated(keys + ["model"]).any()
    assert forecasts["forecast"].ge(0).all()
    metrics = load("forecast_metrics")
    for row in metrics.itertuples(index=False):
        relevant = forecasts[
            forecasts.period.eq(row.period) & forecasts.cohort.eq(row.cohort)
            & forecasts.horizon.eq(row.horizon) & forecasts.model.eq(row.model)
        ]
        errors = relevant.forecast - relevant.actual
        assert row.windows == len(relevant) and row.actual_units == relevant.actual.sum()
        np.testing.assert_allclose(
            [row.mae, row.rmse, row.wape_pct, row.bias_pct],
            [errors.abs().mean(), np.sqrt((errors**2).mean()),
             100 * errors.abs().sum() / row.actual_units, 100 * errors.sum() / row.actual_units],
        )

    shap = load("treeshap_local")
    features = load("treeshap_importance").feature.to_list()
    sums = shap[features].sum(axis=1) + shap.base_value
    np.testing.assert_allclose(sums, shap.raw_forecast, rtol=2e-4, atol=2e-3)
    np.testing.assert_allclose(shap.clipped_forecast, shap.raw_forecast.clip(lower=0))
    holdout = forecasts[(forecasts["model"].eq("XGBoost + Optuna")) & forecasts.horizon.eq(14)
                        & ~forecasts.period.str.endswith("calibration")]
    compared = shap.merge(holdout, on=["period", "cohort", "origin", "sku"], validate="one_to_one")
    assert len(compared) == len(shap) == len(holdout)
    np.testing.assert_allclose(compared.clipped_forecast, compared.forecast)

    grid = load("policy_validation_grid")
    cases = load("policy_results")
    for row in cases.itertuples(index=False):
        buffers = grid[grid.period.eq(row.calibration_period) & grid.cohort.eq(row.cohort)
                       & grid.model.eq(row.model)].copy()
        buffers["distance"] = (buffers.avg_closing_units_per_sku - row.target_units_per_sku).abs()
        expected = buffers.sort_values(["distance", "buffer_pct"]).iloc[0]
        assert row.buffer_pct == expected.buffer_pct
    assert (cases.served_units + cases.unserved_units).eq(cases.demand_proxy_units).all()
    np.testing.assert_allclose(cases.fill_rate_pct, 100 * cases.served_units / cases.demand_proxy_units)
    pairs = load("policy_pairs")
    gaps = 100 * (pairs.xgb_closing_stock - pairs.baseline_closing_stock).abs() / (
        (pairs.xgb_closing_stock + pairs.baseline_closing_stock) / 2
    )
    np.testing.assert_allclose(gaps, pairs.stock_gap_pct)
    assert pairs.within_10pct_stock.eq(gaps.le(10)).all()
    print(f"Verified {len(forecasts):,} predictions, {len(shap):,} TreeSHAP rows, "
          f"{len(cases):,} locked policy cases, and {len(pairs):,} stock comparisons.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    verify(parser.parse_args().results)
