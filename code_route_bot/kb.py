"""Base de connaissances : recherche TF-IDF (n-grammes de caractères) + accès direct aux articles."""
from __future__ import annotations

import re

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
except ImportError:
    TfidfVectorizer = None

from . import ingestion


class KnowledgeBase:
    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self._idx: dict[str, tuple] = {}
        for lang in ("ar", "fr"):
            ids = [i for i, c in enumerate(chunks) if c["lang"] == lang]
            if not ids:
                continue
            docs = [self._prep(chunks[i]["text"], lang) for i in ids]
            if TfidfVectorizer is None:
                self._idx[lang] = (None, [set(re.findall(r"\w+", doc.lower())) for doc in docs], ids)
                continue
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True,
                                  strip_accents="unicode" if lang == "fr" else None, max_features=400_000)
            self._idx[lang] = (vec, vec.fit_transform(docs), ids)

    @classmethod
    def load(cls, force: bool = False, **kw) -> "KnowledgeBase":
        return cls(ingestion.build_corpus(force=force, **kw))

    @staticmethod
    def _prep(text: str, lang: str) -> str:
        return ingestion.norm_ar(text) if lang == "ar" else text

    def search(self, query: str, k: int = 4, lang: str = "fr", source: str | None = None) -> list[dict]:
        if lang not in self._idx or not query.strip():
            return []
        vec, mat, ids = self._idx[lang]
        requete = self._prep(query, lang)
        if vec is None:
            mots = set(re.findall(r"\w+", requete.lower()))
            scores = [len(mots & doc) / len(mots) if mots else 0 for doc in mat]
        else:
            scores = (mat @ vec.transform([requete]).T).toarray().ravel()
        out = []
        for j in sorted(range(len(ids)), key=scores.__getitem__, reverse=True):
            c = self.chunks[ids[j]]
            if scores[j] <= 0:
                break
            if source and c["source"] != source:
                continue
            out.append({**c, "score": round(float(scores[j]), 3)})
            if len(out) >= k:
                break
        return out

    def get_article(self, article: str, source: str = "loi_ar") -> str:
        return " ".join(c["text"] for c in self.chunks if c["source"] == source and c["article"] == str(article))

    def has_article(self, article: str, source: str = "loi_ar") -> bool:
        return bool(self.get_article(article, source))
