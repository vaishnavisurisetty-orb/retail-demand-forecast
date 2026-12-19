"""Compare two global XGBoost methods with the archived retail forecasts."""
import argparse
import json
from pathlib import Path

import numpy as np
import optuna
import pandas as pd
import xgboost as xgb

from features import HORIZONS, load_or_build

BASE_MODELS = ["Seasonal naive", "Weekday mean", "ARIMA"]
BASE_PARAMS = {"max_depth": 4, "eta": .08, "min_child_weight": 8, "subsample": .9,
               "colsample_bytree": .9, "reg_lambda": 5., "rounds": 70}
TUNING_ORIGINS = pd.to_datetime(["2011-01-02", "2011-01-16", "2011-01-30"])
SEED = 42


def archived_forecasts(root):
    phase1 = pd.read_csv(root / "01_forecasting/results/forecasts.csv", dtype={"sku": str}, parse_dates=["origin"])
    phase1 = phase1[phase1["model"].isin(BASE_MODELS)]
    grouped = []
    for h in HORIZONS:
        totals = phase1.loc[phase1.lead_day.le(h)].groupby(
            ["split", "sku", "origin", "model"], as_index=False,
        ).agg(actual=("actual", "sum"), forecast=("forecast", "sum"), fallback=("fallback", "max"))
        totals["period"] = totals.pop("split").map({"validation": "Aug–Sep calibration", "holdout": "Oct–Nov"})
        grouped.append(totals.assign(horizon=h, cohort="Original active"))
    early = pd.read_csv(root / "04_generalization/results/forecast_windows.csv", dtype={"sku": str}, parse_dates=["origin"])
    early["period"] = early["period"].replace({"Validation": "Jan–Feb calibration"})
    for h in HORIZONS:
        grouped.append(early[["sku", "origin", "model", "period", "cohort", "fallback",
                              f"forecast_{h}", f"actual_{h}"]].rename(columns={
                                  f"forecast_{h}": "forecast", f"actual_{h}": "actual",
                              }).assign(horizon=h))
    return pd.concat(grouped, ignore_index=True)


class GlobalForecast:
    def __init__(self, panel, threads):
        excluded = {"eligible_training", *(f"target_{h}" for h in HORIZONS)}
        self.feature_names = [column for column in panel if column not in excluded]
        self.matrix = panel[self.feature_names].to_numpy(dtype=np.float32)
        self.origins = panel.index.get_level_values("origin")
        self.training = panel["eligible_training"].to_numpy()
        self.targets = {h: panel[f"target_{h}"].to_numpy() for h in HORIZONS}
        self.panel = panel
        self.threads = threads

    def train_data(self, origin, horizon):
        # An observed target may only enter a refit after its final date is known.
        cutoff = origin - pd.Timedelta(days=int(horizon))
        mask = self.training & (self.origins <= cutoff) & np.isfinite(self.targets[horizon])
        if not mask.any():
            raise ValueError(f"No knowable targets through {origin} for horizon {horizon}.")
        return xgb.DMatrix(self.matrix[mask], label=self.targets[horizon][mask],
                           feature_names=self.feature_names, nthread=self.threads), mask.sum()

    def evaluation_data(self, origin, skus):
        index = pd.MultiIndex.from_product([[origin], skus], names=["origin", "sku"])
        positions = self.panel.index.get_indexer(index)
        if (positions < 0).any():
            raise ValueError("An archived evaluation SKU is missing from the feature panel.")
        features = self.matrix[positions]
        return xgb.DMatrix(features, feature_names=self.feature_names, nthread=self.threads), positions

    def fit(self, data, configuration):
        params = configuration.copy()
        rounds = params.pop("rounds")
        return xgb.train(params | {
            "tree_method": "hist", "objective": "reg:squarederror", "max_bin": 64,
            "nthread": self.threads, "seed": SEED, "verbosity": 0,
        }, data, num_boost_round=rounds)


def choose_params(forecaster, ids, trials, output):
    folds = []
    for origin in TUNING_ORIGINS:
        test, positions = forecaster.evaluation_data(origin, ids)
        for h in HORIZONS:
            train, rows = forecaster.train_data(origin, h)
            folds.append((origin, h, train, test, forecaster.targets[h][positions], int(rows)))

    def objective(trial):
        params = {
            "max_depth": trial.suggest_int("max_depth", 2, 5),
            "eta": trial.suggest_float("eta", .035, .16, log=True),
            "min_child_weight": trial.suggest_int("min_child_weight", 3, 35, log=True),
            "subsample": trial.suggest_float("subsample", .75, 1.),
            "colsample_bytree": trial.suggest_float("colsample_bytree", .65, 1.),
            "reg_lambda": trial.suggest_float("reg_lambda", 1., 30., log=True),
            "rounds": trial.suggest_int("rounds", 45, 100, step=5),
        }
        errors = {h: 0. for h in HORIZONS}
        denominators = errors.copy()
        for origin, h, train, test, actual, _ in folds:
            forecast = np.maximum(0, forecaster.fit(train, params).predict(test))
            errors[h] += np.abs(forecast - actual).sum()
            denominators[h] += actual.sum()
            trial.set_user_attr(f"{origin.date()}_{h}d_mae", float(np.abs(forecast - actual).mean()))
        return float(np.mean([100 * errors[h] / denominators[h] for h in HORIZONS]))

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=SEED, n_startup_trials=4))
    study.optimize(objective, n_trials=trials, callbacks=[
        lambda _, t: print(f"Optuna {t.number + 1}/{trials}: {t.value:.2f}% tuning WAPE objective", flush=True)
    ])
    study.trials_dataframe().to_csv(output / "optuna_trials.csv", index=False)
    pd.DataFrame([(o, h, n) for o, h, _, _, _, n in folds],
                 columns=["origin", "horizon", "training_rows"]).to_csv(output / "tuning_folds.csv", index=False)
    (output / "model_configs.json").write_text(json.dumps(
        {"default": BASE_PARAMS, "optimized": study.best_params, "optuna_objective_pct": study.best_value},
        indent=2) + "\n")
    return study.best_params


def aggregate(predictions, by):
    errors = predictions["forecast"] - predictions["actual"]
    tables = predictions.assign(error=errors, ae=errors.abs(), se=errors**2).groupby(
        by, dropna=False, as_index=False,
    ).agg(windows=("actual", "size"), actual_units=("actual", "sum"), abs_error=("ae", "sum"),
          ma_e=("ae", "mean"), ms_e=("se", "mean"), signed_error=("error", "sum"),
          fallback_windows=("fallback", "sum"))
    denominator = tables["actual_units"].replace(0, np.nan)
    tables["wape_pct"] = 100 * tables["abs_error"] / denominator
    tables["bias_pct"] = 100 * tables["signed_error"] / denominator
    tables["rmse"] = np.sqrt(tables.pop("ms_e"))
    return tables.rename(columns={"ma_e": "mae"})


def run(root, daily_file, workbook, cache, output, threads, trials):
    output.mkdir(parents=True, exist_ok=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    _, panel = load_or_build(daily_file, workbook, cache)
    fixed = archived_forecasts(root)
    alignment = fixed.merge(
        panel.reset_index()[["origin", "sku", "target_7", "target_14"]],
        on=["origin", "sku"], validate="many_to_one",
    )
    if len(alignment) != len(fixed) or any(
        not part.actual.eq(part[f"target_{h}"]).all() for h, part in alignment.groupby("horizon")
    ):
        raise ValueError("Archive actuals fail reconciliation with the direct targets.")
    forecaster = GlobalForecast(panel, threads)
    tune_ids = sorted(fixed.loc[fixed.period.eq("Jan–Feb calibration"), "sku"].unique())
    tuned = choose_params(forecaster, tune_ids, trials, output)

    new = []
    contribution_rows = []
    coverage = []
    cohorts = fixed[fixed.model.eq("ARIMA")].copy()
    for origin, batch in cohorts.groupby("origin", sort=True):
        for h, template in batch.groupby("horizon"):
            skus = template.sku.tolist()
            test, positions = forecaster.evaluation_data(origin, skus)
            trainings, count = forecaster.train_data(origin, h)
            coverage.append((origin, h, int(count)))
            for label, config in [("XGBoost", BASE_PARAMS), ("XGBoost + Optuna", tuned)]:
                model = forecaster.fit(trainings, config)
                prediction = model.predict(test)
                new.append(template.assign(model=label, forecast=np.maximum(0, prediction), fallback=False))
                if label == "XGBoost + Optuna" and h == 14 and not template["period"].str.endswith("calibration").any():
                    # XGBoost native exact TreeSHAP includes the expected margin in the last column.
                    contributions = model.predict(test, pred_contribs=True)
                    if not np.allclose(contributions.sum(axis=1), prediction, rtol=2e-4, atol=2e-3):
                        raise ValueError("TreeSHAP contributions fail raw prediction additivity.")
                    explanation = pd.DataFrame(contributions, columns=forecaster.feature_names + ["base_value"])
                    for key in ("sku", "origin", "period", "cohort"):
                        explanation[key] = template[key].to_numpy()
                    explanation["raw_forecast"] = prediction
                    explanation["clipped_forecast"] = np.maximum(0, prediction)
                    contribution_rows.append(explanation)
        print(f"Scored {origin.date()}.", flush=True)
    predictions = pd.concat([fixed, *new], ignore_index=True)
    segment = panel.reset_index()[["origin", "sku", "abc_revenue_tier", "xyz_variability_tier"]]
    segment["ABC"] = segment.pop("abc_revenue_tier").map({0: "A", 1: "B", 2: "C"})
    segment["XYZ"] = segment.pop("xyz_variability_tier").map({0: "X", 1: "Y", 2: "Z"})
    predictions = predictions.merge(segment, on=["origin", "sku"], validate="many_to_one")
    predictions["ABC_XYZ"] = predictions["ABC"] + predictions["XYZ"]
    keys = ["period", "cohort", "horizon", "model"]
    for name, data in {
        "predictions": predictions,
        "forecast_metrics": aggregate(predictions, keys),
        "segment_metrics": aggregate(predictions, keys + ["ABC_XYZ"]),
        "training_coverage": pd.DataFrame(coverage, columns=["origin", "horizon", "training_rows"]),
    }.items():
        data.to_csv(output / f"{name}.csv", index=False)
    local = pd.concat(contribution_rows, ignore_index=True)
    local.to_csv(output / "treeshap_local.csv", index=False)
    importance = local[forecaster.feature_names].abs().mean().sort_values(ascending=False).rename("mean_abs_shap")
    importance.to_csv(output / "treeshap_importance.csv", index_label="feature")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("daily_sales", type=Path)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--trials", type=int, default=8)
    args = parser.parse_args()
    run(Path(__file__).resolve().parents[1], args.daily_sales, args.workbook,
        args.cache, args.output, args.threads, args.trials)
