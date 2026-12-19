# Project maintenance

Preserve historical archived outputs. Run `python -m unittest discover -s tests -v` before changes. Use a separate output directory for new runs. Select models and policy settings on validation only; never tune against holdout. Document data filters, fallback models, stock comparability and simulation assumptions. Update CV evidence only after verifying the corresponding result files. Do not commit raw data, credentials, or environment files.
