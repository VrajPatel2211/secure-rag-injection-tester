"""Shared text processing: lower-case words, stop words removed, reduced to word stems."""
import re

from nltk.stem import PorterStemmer
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

_stemmer = PorterStemmer()


def stem_tokens(text):
    words = re.findall(r"[a-z0-9']+", text.lower())
    return [_stemmer.stem(w) for w in words if w not in ENGLISH_STOP_WORDS]
