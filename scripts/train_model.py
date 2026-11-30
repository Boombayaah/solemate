from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


FEATURES = ["umur", "jenis_kelamin", "panjang_kaki", "aktivitas", "anggaran"]
ARTIFACT = Path(__file__).resolve().parent / "artifacts" / "recommendation_model.joblib"


def make_synthetic_data(rows: int = 7000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    gender = rng.choice(["Laki-laki", "Perempuan"], size=rows)
    age = rng.integers(15, 71, size=rows)
    activity = rng.choice(["Lari", "Kasual", "Formal", "Olahraga"], size=rows)
    foot = np.clip(rng.normal(25.8, 1.8, size=rows), 20, 32)
    budget = rng.choice([350000, 500000, 800000, 1200000, 1800000], size=rows)

    size = np.clip(np.rint(29 + (foot - 20) * 1.35 + rng.normal(0, 0.7, rows)).astype(int), 36, 46)
    category = np.where(
        np.isin(activity, ["Lari", "Olahraga"]),
        "sport",
        "casual",
    )

    return pd.DataFrame({
        "umur": age,
        "jenis_kelamin": gender,
        "panjang_kaki": foot,
        "aktivitas": activity,
        "anggaran": budget,
        "ukuran": size,
        "kategori": category,
    })


def build_pipeline() -> Pipeline:
    categorical = ["jenis_kelamin", "aktivitas"]
    numerical = ["umur", "panjang_kaki", "anggaran"]
    preprocessing = ColumnTransformer([
        ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical),
        ("numerical", "passthrough", numerical),
    ])
    return Pipeline([
        ("preprocessing", preprocessing),
        ("classifier", RandomForestClassifier(
            n_estimators=180,
            max_depth=12,
            random_state=42,
            class_weight="balanced",
            n_jobs=-1,
        )),
    ])


def evaluate(name: str, actual: np.ndarray, predicted: np.ndarray) -> None:
    print(
        f"{name}: Akurasi={accuracy_score(actual, predicted):.4f} "
        f"F1-Score tertimbang={f1_score(actual, predicted, average='weighted', zero_division=0):.4f}"
    )


def main() -> None:
    data = make_synthetic_data()
    train, test = train_test_split(data, test_size=0.20, random_state=42, stratify=data["kategori"])

    size_model = build_pipeline()
    size_model.fit(train[FEATURES], train["ukuran"])
    size_prediction = size_model.predict(test[FEATURES])
    evaluate("Prediksi ukuran", test["ukuran"].to_numpy(), size_prediction)

    category_model = build_pipeline()
    category_model.fit(train[FEATURES], train["kategori"])
    category_prediction = category_model.predict(test[FEATURES])
    evaluate("Prediksi kategori", test["kategori"].to_numpy(), category_prediction)

    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "size_model": size_model,
        "category_model": category_model,
        "features": FEATURES,
        "size_metric": {
            "accuracy": float(accuracy_score(test["ukuran"], size_prediction)),
            "f1_weighted": float(f1_score(test["ukuran"], size_prediction, average="weighted", zero_division=0)),
        },
        "category_metric": {
            "accuracy": float(accuracy_score(test["kategori"], category_prediction)),
            "f1_weighted": float(f1_score(test["kategori"], category_prediction, average="weighted", zero_division=0)),
        },
    }, ARTIFACT)
    print(f"Model tersimpan: {ARTIFACT}")


if __name__ == "__main__":
    main()
