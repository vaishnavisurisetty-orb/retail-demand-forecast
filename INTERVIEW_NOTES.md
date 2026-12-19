# Interview preparation

**Why WAPE?** Aggregate absolute error relative to total actual units avoids per-observation division by zero; high-volume SKUs can dominate the metric.

**Why ARIMA when other models won on holdout?** ARIMA was chosen using validation only. Changing the selection after seeing holdout scores would bias evaluation.

**What caused forecast misses?** 83.23% of ARIMA seven-day gross shortfall was in weeks flagged for unusually large invoices. This is an association, not causal proof; purchase-order information might help if available before forecast origin.

**Why evaluate inventory separately?** Better point forecasts need not produce better service. Compare fill rate at similar achieved inventory, with buffers calibrated on prior periods. Unmatched stock comparisons are confounded.

**What generalized?** Weekday mean beat seasonal naive in three matched active-SKU scenarios in June–July. March–April did not achieve the required stock match. These are historical slices of one dataset, not independent retailers.

**What would a production pilot require?** Actual on-hand balances, stockouts, supplier lead times, open orders, costs, forecast overrides and an agreed service target; shadow-test before live deployment.

## Phase 5: XGBoost

**What prevented leakage?** Features ended at Sunday close. A training label was only admitted after all seven or fourteen sales days had passed. Optuna used January folds. Inventory buffers were calibrated on prior periods and fixed for the replay.

**What did tuning change?** The tuned model improved the two slower-moving 14-day groups. Plain XGBoost had lower 14-day WAPE on all three active cohorts. The best June–July active result moved WAPE from 64.39% to 49.72% versus the four-week weekday mean.

**How did forecast accuracy translate to operations?** In one June–July stock-matched scenario, plain XGBoost filled 97.26% of units versus 93.84% for the weekday mean, at a 0.35% closing-stock gap. It lost the one comparable ARIMA pair by 0.67 percentage points. Few policies achieved comparable inventory across the holdouts.

**What did SHAP reveal?** The previous 28-day sales mean, 180-day sales volume and prior 14-day sales median had the largest average contributions to the tuned model's forecasts. The values explain predictions in forecast units.
