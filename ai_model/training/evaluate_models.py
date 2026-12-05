import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    calinski_harabasz_score,
    classification_report,
    confusion_matrix,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split


HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "customer_profil.csv"
DEFAULT_CLASSIFICATION_ARTIFACT = HERE.parent / "artifacts" / "classification.joblib"
DEFAULT_CLUSTERING_ARTIFACT = HERE.parent / "artifacts" / "clustering.joblib"


def evaluate_classification(
    data_path: Path,
    artifact_path: Path,
    test_size: float,
    seed: int,
) -> dict:
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset tidak ditemukan: {data_path}")
    if not artifact_path.exists():
        raise FileNotFoundError(f"Artefak klasifikasi tidak ditemukan: {artifact_path}")

    df = pd.read_csv(data_path)
    bundle = joblib.load(artifact_path)
    features = bundle["features"]

    required_columns = set(features + ["jenis_sepatu"])
    missing_columns = sorted(required_columns - set(df.columns))
    if missing_columns:
        raise ValueError(
            f"Kolom dataset klasifikasi tidak lengkap: {', '.join(missing_columns)}"
        )

    X = df[features]
    y = df["jenis_sepatu"]
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=seed,
        stratify=y,
    )

    predictions = bundle["model"].predict(X_test)
    labels = sorted(y.unique())

    print("\n=== Evaluasi Classification ===")
    print(f"Akurasi: {accuracy_score(y_test, predictions):.4f}")
    print(classification_report(y_test, predictions, digits=4, zero_division=0))
    print("Confusion matrix:")
    print(pd.DataFrame(
        confusion_matrix(y_test, predictions, labels=labels),
        index=[f"Aktual: {label}" for label in labels],
        columns=[f"Prediksi: {label}" for label in labels],
    ))
    print(f"Jumlah data testing: {len(X_test)} dari {len(df)}")

    return {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "test_rows": len(X_test),
        "confusion_labels": labels,
    }


def evaluate_clustering(
    data_path: Path,
    artifact_path: Path,
    silhouette_sample: int,
    seed: int,
) -> dict:
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset tidak ditemukan: {data_path}")
    if not artifact_path.exists():
        raise FileNotFoundError(f"Artefak clustering tidak ditemukan: {artifact_path}")

    df = pd.read_csv(data_path)
    bundle = joblib.load(artifact_path)
    model = bundle["model"]
    scaler = bundle["scaler"]
    features = bundle["features"]

    missing_columns = sorted(set(features) - set(df.columns))
    if missing_columns:
        raise ValueError(
            f"Kolom dataset clustering tidak lengkap: {', '.join(missing_columns)}"
        )

    X_scaled = scaler.transform(df[features])
    labels = model.predict(X_scaled)

    if len(df) <= silhouette_sample:
        sample_X = X_scaled
        sample_labels = labels
    else:
        rng = np.random.default_rng(seed)
        indices = rng.choice(len(df), size=silhouette_sample, replace=False)
        sample_X = X_scaled[indices]
        sample_labels = labels[indices]

    silhouette = silhouette_score(sample_X, sample_labels)
    davies_bouldin = davies_bouldin_score(sample_X, sample_labels)
    calinski_harabasz = calinski_harabasz_score(sample_X, sample_labels)
    centroid_values = scaler.inverse_transform(model.cluster_centers_)

    centroids = pd.DataFrame(
        centroid_values,
        columns=features,
    )
    centroids.index.name = "cluster"

    print("\n=== Evaluasi Clustering ===")
    print(f"Inertia: {model.inertia_:,.4f}")
    print(f"Silhouette score: {silhouette:.4f}")
    print(f"Davies-Bouldin score: {davies_bouldin:.4f}")
    print(f"Calinski-Harabasz score: {calinski_harabasz:.4f}")
    print(f"Jumlah data: {len(df)}")
    print(f"Ukuran sample metrik silhouette/Davies-Bouldin: {len(sample_X)}")
    print("\nJumlah anggota setiap cluster:")
    print(pd.Series(labels).value_counts().sort_index())
    print("\nCentroid dalam satuan asli:")
    print(centroids.round(2))

    return {
        "inertia": float(model.inertia_),
        "silhouette_score": float(silhouette),
        "davies_bouldin_score": float(davies_bouldin),
        "calinski_harabasz_score": float(calinski_harabasz),
        "cluster_counts": pd.Series(labels).value_counts().sort_index().to_dict(),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluasi artefak classification dan clustering SoleMate."
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA,
        help="Path dataset pelanggan.",
    )
    parser.add_argument(
        "--classification-artifact",
        type=Path,
        default=DEFAULT_CLASSIFICATION_ARTIFACT,
        help="Path artefak classification.joblib.",
    )
    parser.add_argument(
        "--clustering-artifact",
        type=Path,
        default=DEFAULT_CLUSTERING_ARTIFACT,
        help="Path artefak clustering.joblib.",
    )
    parser.add_argument(
        "--test-size",
        type=float,
        default=0.20,
        help="Proporsi data test classification (default: 0.20).",
    )
    parser.add_argument(
        "--silhouette-sample",
        type=int,
        default=5000,
        help="Jumlah data acak untuk metrik clustering (default: 5000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed untuk split dan sampling (default: 42).",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 0 < args.test_size < 1:
        raise ValueError("--test-size harus berada di antara 0 dan 1")
    if args.silhouette_sample < 2:
        raise ValueError("--silhouette-sample minimal bernilai 2")

    print("Dataset:", args.data.resolve())
    evaluate_classification(
        args.data,
        args.classification_artifact,
        args.test_size,
        args.seed,
    )
    evaluate_clustering(
        args.data,
        args.clustering_artifact,
        args.silhouette_sample,
        args.seed,
    )


if __name__ == "__main__":
    main()
