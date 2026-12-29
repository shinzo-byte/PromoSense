# Prediction validation

## Chronological validation

Training cutoffs are earlier than validation cutoffs, which are earlier than test cutoffs. Outcomes that are not yet observed at a split boundary are purged from the preceding phase. Imputation and scaling fit only on training inputs. The model is selected on validation results. Test metrics describe held-out prediction performance.

## Interpreting results

PR-AUC is average precision and is useful when positive events are uncommon. Brier score measures squared probability errors. MAE is mean absolute prediction error, and WAPE divides total absolute error by total observed magnitude. A SHAP contribution describes how the fitted model uses a feature and cannot show that changing the feature causes a business outcome.
