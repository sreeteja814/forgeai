"""Dependency-free BM25 retriever with optional pseudo-relevance-feedback query expansion.

BM25 was chosen deliberately over embeddings: it is deterministic, needs no model
download, and its scores give the groundability guard a meaningful "is there any
lexical evidence at all" signal.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .docs import Chunk

STOP = set("""a an the and or but if of to in on at by for with from as is are was were be been being this that
these those it its into than then there their they them we our you your he she his her i me my do does did
not no can could should would may might will shall what which who whom whose when where why how all any each
other some such only own same so too very s t just about over under again further once here more most also
per via up out off down against between through during before after above below both few nor""".split())


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", text.lower())
    out = []
    for t in toks:
        if t in STOP or len(t) < 2 and not t.isdigit():
            continue
        out.append(_stem(t))
    return out


def _stem(t: str) -> str:
    if t.isdigit() or len(t) <= 4:
        return t
    for suf in ("ations", "ation", "ingly", "ings", "ing", "edly", "ies", "ied", "es", "ed", "ly", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return t[: -len(suf)] + ("y" if suf in ("ies", "ied") else "")
    return t


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.4, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs_tok = [tokenize(c.text) for c in chunks]
        self.tf = [Counter(d) for d in self.docs_tok]
        self.dl = [len(d) for d in self.docs_tok]
        self.avgdl = (sum(self.dl) / len(self.dl)) if self.dl else 1.0
        df: Counter = Counter()
        for d in self.tf:
            df.update(d.keys())
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def _score(self, q: list[str]) -> list[float]:
        scores = [0.0] * len(self.chunks)
        for i, tf in enumerate(self.tf):
            s = 0.0
            for t in q:
                f = tf.get(t)
                if not f:
                    continue
                s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.dl[i] / self.avgdl))
            scores[i] = s
        return scores

    def search(self, query: str, top_k: int = 4, min_score: float = 0.0,
               expand: bool = False) -> list[tuple[Chunk, float]]:
        q = tokenize(query)
        if not q or not self.chunks:
            return []
        scores = self._score(q)
        if expand:
            # RM3-lite: add the most distinctive terms of the top-3 hits
            top = sorted(range(len(scores)), key=lambda i: -scores[i])[:3]
            bag: Counter = Counter()
            for i in top:
                if scores[i] <= 0:
                    continue
                for t, f in self.tf[i].items():
                    if t not in q:
                        bag[t] += f * self.idf.get(t, 0)
            extra = [t for t, _ in bag.most_common(6)]
            if extra:
                s2 = self._score(extra)
                scores = [a + 0.35 * b for a, b in zip(scores, s2)]
        ranked = sorted(range(len(scores)), key=lambda i: -scores[i])
        return [(self.chunks[i], scores[i]) for i in ranked[:top_k] if scores[i] > min_score]

    def rank_of_source(self, query: str, sources: list[str], depth: int = 30) -> int | None:
        """1-based rank of the first chunk from any expected source (diagnostics for the critic)."""
        for r, (c, s) in enumerate(self.search(query, top_k=depth), start=1):
            if c.source in sources:
                return r
        return None
