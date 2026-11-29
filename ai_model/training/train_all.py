from pathlib import Path
import joblib
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score, f1_score
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from ai_model.training.generate_datasets import generate_customers, generate_reviews
from ai_model.text_processing import normalize_indonesian

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "artifacts"
ART.mkdir(exist_ok=True)


def train_clustering(df):
    if len(df) > 50000:
        df = df.sample(50000, random_state=42)
    features = ["age", "price_per_unit", "units_sold"]
    scaler = StandardScaler()
    X = scaler.fit_transform(df[features])
    model = KMeans(n_clusters=3, random_state=42, n_init=10)
    labels = model.fit_predict(X)
    joblib.dump(
        {"model": model, "scaler": scaler, "features": features},
        ART / "clustering.joblib",
    )
    print(
        "Cluster profile:\n",
        df.assign(cluster=labels).groupby("cluster")[features].mean(),
    )


def train_classification(df):
    if len(df) > 100000:
        df = df.sample(100000, random_state=42)
    features = ["age", "gender", "city", "price_per_unit", "units_sold"]
    X = df[features]
    y = df["jenis_sepatu"]
    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    prep = ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["gender", "city"]),
            ("num", "passthrough", ["age", "price_per_unit", "units_sold"]),
        ]
    )
    model = Pipeline(
        [
            ("preprocess", prep),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=120,
                    max_depth=12,
                    min_samples_leaf=2,
                    n_jobs=-1,
                    random_state=42,
                ),
            ),
        ]
    )
    model.fit(Xtr, ytr)
    pred = model.predict(Xte)
    print("Classification accuracy:", accuracy_score(yte, pred))
    print(classification_report(yte, pred))
    joblib.dump({"model": model, "features": features}, ART / "classification.joblib")


def train_sentiment(df):
    Xtr, Xte, ytr, yte = train_test_split(
        df.comment, df.sentiment, test_size=0.2, random_state=42, stratify=df.sentiment
    )
    vectorizer = TfidfVectorizer(
        preprocessor=normalize_indonesian,
        tokenizer=str.split,
        token_pattern=None,
        ngram_range=(1, 2),
        min_df=1,
    )
    model = Pipeline(
        [
            ("tfidf", vectorizer),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]
    )
    model.fit(Xtr, ytr)
    pred = model.predict(Xte)
    print("Sentiment macro-F1:", f1_score(yte, pred, average="macro"))
    print(classification_report(yte, pred))
    joblib.dump(model, ART / "sentiment.joblib")


if __name__ == "__main__":
    cp = HERE / "customer_profil.csv"
    rp = HERE / "customer_comments.csv"
    customers = pd.read_csv(cp) if cp.exists() else generate_customers()
    reviews = pd.read_csv(rp) if rp.exists() else generate_reviews()
    train_clustering(customers)
    train_classification(customers)
    train_sentiment(reviews)
    print("Semua artefak tersimpan di", ART)
