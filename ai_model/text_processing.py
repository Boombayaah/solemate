_STEMMER = None


def normalize_indonesian(text):
    """Normalize Indonesian review text with Sastrawi stemming when installed."""
    global _STEMMER
    if _STEMMER is None:
        try:
            from Sastrawi.Stemmer.StemmerFactory import StemmerFactory

            _STEMMER = StemmerFactory().create_stemmer()
        except Exception:
            _STEMMER = False
    value = str(text).lower()
    return _STEMMER.stem(value) if _STEMMER else value
