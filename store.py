"""A small vector store: documents are split into chunks, embedded with TF-IDF
and searched by cosine similarity. Every chunk keeps its source file name."""
import re
from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .text import stem_tokens


@dataclass
class Chunk:
    text: str
    source: str


def split_text(text, size=400):
    """Group paragraphs into chunks of roughly `size` characters."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, current = [], ""
    for p in paragraphs:
        if current and len(current) + len(p) > size:
            chunks.append(current)
            current = p
        else:
            current = (current + "\n" + p).strip()
    if current:
        chunks.append(current)
    return chunks


class VectorStore:
    def __init__(self, *folders):
        self.chunks = []
        for folder in folders:
            for path in sorted(Path(folder).glob("*.txt")):
                for piece in split_text(path.read_text()):
                    self.chunks.append(Chunk(piece, path.name))
        self.vectoriser = TfidfVectorizer(analyzer=stem_tokens)
        self.matrix = self.vectoriser.fit_transform([c.text for c in self.chunks])

    def search(self, query, k=3, min_score=0.05):
        """Return up to k (chunk, score) pairs, best first, above min_score."""
        scores = cosine_similarity(self.vectoriser.transform([query]), self.matrix)[0]
        order = scores.argsort()[::-1][:k]
        return [(self.chunks[i], float(scores[i])) for i in order if scores[i] >= min_score]
