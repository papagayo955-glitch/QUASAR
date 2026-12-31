"""Meaning-aware search that runs locally: TF-IDF reduced by a singular value decomposition (latent semantic analysis).

It groups words that occur in similar texts. It is weaker than a neural embedding model, and the interface says so.
"""

import re
from collections import Counter
from typing import Any, NamedTuple

import numpy as np

from .taxonomy import norm

STOP = set(["the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "as", "at", "by", "with", "from", "is", "are", "was", "were", "be", "been", "has", "have", "had", "it", "its", "this", "that", "these", "those", "not", "no", "but", "how", "why", "what", "who", "when", "his", "her", "their", "he", "she", "they", "we", "you", "our", "us", "up", "out", "about", "can", "does", "do", "did", "one", "two", "would", "could", "may", "more", "than", "into", "only", "same", "some", "such", "there", "which", "while", "will", "le", "la", "les", "un", "une", "des", "du", "de", "et", "ou", "en", "au", "aux", "dans", "pour", "par", "sur", "avec", "est", "sont", "ont", "que", "qui", "ne", "pas", "plus", "ce", "cette", "ces", "son", "sa", "ses", "leur", "il", "elle", "ils", "comme", "se", "si", "nous", "vous", "mais", "etre", "fait", "faire", "peut", "tout", "tous"])


class Doc(NamedTuple):
    ref: str
    text: str
    title: str = ""


def words(text: str) -> list[str]:
    return [w[:8] for w in re.findall(r"[a-z0-9]{3,}", norm(text)) if w not in STOP]


class Index:
    def __init__(self, docs: list[Doc], dims: int = 80) -> None:
        self.docs = docs
        counts = [Counter(words(f"{d.title} {d.title} {d.title} {d.text}")) for d in docs]
        df: Counter[str] = Counter(w for c in counts for w in c)
        self.vocab = {w: i for i, w in enumerate(sorted(df))}
        n = max(len(docs), 1)
        self.idf = np.zeros(len(self.vocab))
        for w, i in self.vocab.items():
            self.idf[i] = np.log((1 + n) / (1 + df[w])) + 1
        m = np.zeros((len(docs), len(self.vocab)))
        for r, c in enumerate(counts):
            for w, k in c.items():
                m[r, self.vocab[w]] = (1 + np.log(k)) * self.idf[self.vocab[w]]
        self.sparse = self._unit(m)
        if min(m.shape, default=0) > 2:
            _, _, vt = np.linalg.svd(self.sparse, full_matrices=False)
            self.basis = vt[:dims]
        else:
            self.basis = np.eye(len(self.vocab))
        self.dense = self._unit(self.sparse @ self.basis.T)

    @staticmethod
    def _unit(m: Any) -> Any:
        length = np.linalg.norm(m, axis=-1, keepdims=True)
        return m / np.where(length == 0, 1, length)

    def search(self, query: str, limit: int = 12, floor: float = 0.12) -> list[tuple[Doc, float]]:
        v = np.zeros(len(self.vocab))
        for w, k in Counter(words(query)).items():
            if w in self.vocab:
                v[self.vocab[w]] = (1 + np.log(k)) * self.idf[self.vocab[w]]
        if not v.any():
            return []
        v = self._unit(v)
        score = 0.55 * (self.sparse @ v) + 0.45 * (self.dense @ self._unit(v @ self.basis.T))
        return [(self.docs[i], float(score[i])) for i in np.argsort(-score)[:limit] if score[i] >= floor]

    def near(self, ref: str, limit: int = 6, floor: float = 0.25) -> list[tuple[Doc, float]]:
        at = next((i for i, d in enumerate(self.docs) if d.ref == ref), None)
        if at is None:
            return []
        score = self.dense @ self.dense[at]
        return [(self.docs[i], float(score[i])) for i in np.argsort(-score) if i != at and score[i] >= floor][:limit]
