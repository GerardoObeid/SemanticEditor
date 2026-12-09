"""Sentence splitting and the word tokeniser the parser and the aligner were trained with."""

import re


def split_sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    try:
        import nltk

        return [s.strip() for s in nltk.sent_tokenize(text) if s.strip()]
    except Exception:  # nltk data missing: plain rule
        return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", text) if s.strip()]


def words(sentence):
    """The model was trained on tokenised text ("is n't", "that 's", punctuation apart)."""
    return re.findall(r"\w+(?=n't)|n't|'\w+|[\w-]+|[^\w\s]", sentence)
