import re
import string
from collections.abc import Collection, Mapping
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
from nltk.corpus import stopwords, wordnet
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize

ART = Path(__file__).resolve().parents[1] / "artifacts"
SENTIMENT_LABELS = {"positive", "negative", "neutral"}
SLANGWORDS = {
    "@": "di",
    "abis": "habis",
    "wtb": "beli",
    "masi": "masih",
    "wts": "jual",
    "wtt": "tukar",
    "bgt": "banget",
    "maks": "maksimal",
}
_LEMMATIZER = WordNetLemmatizer()


@lru_cache(maxsize=1)
def _stopwords() -> set[str]:
    try:
        words = set(stopwords.words("indonesian"))
        words.update(stopwords.words("english"))
    except LookupError as exc:
        raise RuntimeError(
            "NLTK stopwords are missing; run "
            "`python -m nltk.downloader punkt_tab stopwords wordnet omw-1.4`."
        ) from exc
    words.update(
        {
            "iya",
            "yaa",
            "gak",
            "nya",
            "na",
            "sih",
            "ku",
            "di",
            "ga",
            "ya",
            "gaa",
            "loh",
            "kah",
            "woi",
            "woii",
            "woy",
        }
    )
    return words


@lru_cache(maxsize=2)
def _load_artifact(path: str) -> Any:
    return joblib.load(path)


def _cleaning_text(text: str) -> str:
    text = re.sub(r"@[A-Za-z0-9]+", "", text)
    text = re.sub(r"#[A-Za-z0-9]+", "", text)
    text = re.sub(r"RT[\s]", "", text)
    text = re.sub(r"http\S+", "", text)
    text = re.sub(r"[0-9]+", "", text)
    text = re.sub(r"[^\w\s]", "", text)
    text = text.replace("\n", " ")
    return text.translate(str.maketrans("", "", string.punctuation)).strip(" ")


def _fix_slangwords(text: str) -> str:
    return " ".join(SLANGWORDS.get(word.lower(), word) for word in text.split())


def pisah_kata_menempel(teks: Any, kamus_valid: Collection[str]) -> Any:
    if not isinstance(teks, str):
        return teks

    hasil = []
    for kata in teks.split():
        if kata not in kamus_valid and len(kata) >= 8:
            for i in range(3, len(kata) - 2):
                kiri, kanan = kata[:i], kata[i:]
                if kiri in kamus_valid and kanan in kamus_valid:
                    hasil.append(f"{kiri} {kanan}")
                    break
            else:
                hasil.append(kata)
        else:
            hasil.append(kata)
    return " ".join(hasil)


def _preprocess_comment(comment: str, vocabulary: Collection[str]) -> str:
    cleaned = _cleaning_text(comment).lower()
    cleaned = _fix_slangwords(cleaned)
    try:
        tokens = word_tokenize(cleaned)
        filtered = [token for token in tokens if token not in _stopwords()]
        sentence = " ".join(filtered)
        lemmatized = " ".join(
            _LEMMATIZER.lemmatize(word, pos=wordnet.VERB)
            for word in sentence.split()
        )
    except LookupError as exc:
        raise RuntimeError(
            "NLTK tokenizer or WordNet data is missing; run "
            "`python -m nltk.downloader punkt_tab stopwords wordnet omw-1.4`."
        ) from exc
    return pisah_kata_menempel(lemmatized, vocabulary)


def _predict_from_notebook_model(comment: str, path: Path) -> str:
    bundle = _load_artifact(str(path))
    if not isinstance(bundle, Mapping):
        raise ValueError(f"Invalid sentiment model artifact: {path.name} must be a mapping")
    try:
        vectorizer = bundle["tfidf_vectorizer"]
        model = bundle["model_sentimen"]
    except KeyError as exc:
        raise ValueError(
            f"Invalid sentiment model artifact: missing {exc.args[0]!r}"
        ) from exc

    vocabulary = bundle.get("kamus_valid")
    if vocabulary is None:
        vocabulary = vectorizer.vocabulary_.keys()
    if isinstance(vocabulary, (str, bytes)) or not isinstance(vocabulary, Collection):
        raise ValueError("Invalid sentiment model artifact: kamus_valid must be a collection")

    valid_words = {
        word for word in vocabulary if isinstance(word, str) and len(word) > 2
    }
    processed_comment = _preprocess_comment(comment, valid_words)
    features = vectorizer.transform([processed_comment])
    prediction = model.predict(features.toarray())[0]
    return _validate_sentiment(prediction)


def _validate_sentiment(prediction: Any) -> str:
    sentiment = str(prediction).lower()
    if sentiment not in SENTIMENT_LABELS:
        raise ValueError(f"Sentiment model returned unsupported label: {sentiment!r}")
    return sentiment


def predict_sentiment(comment: str, rating: int | None = None) -> str:
    if rating is not None and rating < 2:
        return "negative"
    if rating is not None and rating > 4:
        return "positive"

    notebook_model = ART / "sentiment_pipeline.joblib"
    if notebook_model.exists():
        return _predict_from_notebook_model(comment, notebook_model)

    return "neutral"
