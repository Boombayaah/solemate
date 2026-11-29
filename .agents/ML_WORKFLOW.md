# Machine-Learning Workflow Rules

## Source of truth

The training code and the inference code form one compatibility contract. Inspect both before changing feature names, preprocessing, target labels, model classes, or artifact formats.

## Dataset generation

- Synthetic data generation lives in `ai_model/training/generate_datasets.py`.
- Customer profiles and Indonesian review comments are written under `ai_model/training/`.
- Keep generation reproducible by preserving explicit random seeds and deterministic defaults.
- Preserve realistic domain constraints: shoe category is `sport` or `casual`; generated comments and labels are Indonesian; review sentiment labels must match the training task.
- Do not present synthetic records as real customer data.
- Avoid generating unnecessarily large datasets during routine tests. Use small test fixtures and the documented configurable row counts for full training.

## Training pipeline

- `python -m ai_model.training.train_all` is the consolidated training entry point.
- Persisted artifacts belong in `ai_model/artifacts/` and are loaded by inference modules.
- Keep preprocessing inside the persisted pipeline where possible so training and inference apply identical transformations.
- Preserve train/test separation and stratification for classification tasks where class counts allow it.
- Report relevant metrics and class-level performance; accuracy alone may hide class imbalance.
- Keep clustering scaling coupled to the fitted K-Means model. Never fit a new scaler independently at inference time.
- Do not train or regenerate artifacts automatically inside an API request or application startup.

## Inference and runtime

- Inference modules must remain lightweight and deterministic for the same input and artifact version.
- Load only the required artifact and validate its expected structure before prediction.
- Handle a missing artifact explicitly and document the fallback behavior; do not silently claim a model prediction occurred when a fallback was used.
- Keep inference inputs aligned with the training feature names, data types, and order.
- For sentiment, preserve the documented rating override behavior unless a task explicitly changes the business rule.
- Do not log raw review text or personally identifying customer data unless there is a documented operational need and appropriate protection.

## Model quality and release

- Synthetic-data metrics are development diagnostics only. They do not establish production accuracy.
- Before using sentiment predictions for consequential business decisions, evaluate against representative, human-labelled Indonesian reviews.
- When a model changes, regenerate its artifact, test the inference path, record the dataset/feature assumptions, and document the metric results.
- Treat joblib artifacts as trusted executable serialization. Do not load model files supplied by untrusted users or external sources.
