from pathlib import Path
import joblib

ART = Path(__file__).resolve().parents[1] / "artifacts"


def predict_sentiment(comment: str, rating: int | None = None) -> str:
    # Star ratings are an explicit sentiment signal: 1–2 negative, 4–5 positive.
    # For a neutral 3-star review, defer to the Indonesian text classifier.
    if rating is not None and rating <= 2:
        return "negative"
    if rating is not None and rating >= 4:
        return "positive"
    path = ART / "sentiment.joblib"
    if path.exists():
        b = joblib.load(path)
        return str(b.predict([comment])[0])
    # Fallback only until training artifact exists. Star rating provides transparent heuristic.
    if rating is not None:
        return "positive" if rating >= 4 else ("negative" if rating <= 2 else "neutral")
    return "neutral"
