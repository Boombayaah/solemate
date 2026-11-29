from pathlib import Path
import joblib, pandas as pd

ART = Path(__file__).resolve().parents[1] / "artifacts"


def recommend_category(
    age: int, gender: str, city: str, price_per_unit: int, units_sold: int
):
    path = ART / "classification.joblib"
    if not path.exists():
        return ("casual", 0.0)
    b = joblib.load(path)
    X = pd.DataFrame(
        [[age, gender, city, price_per_unit, units_sold]], columns=b["features"]
    )
    pred = b["model"].predict(X)[0]
    proba = max(b["model"].predict_proba(X)[0])
    return str(pred), float(proba)
