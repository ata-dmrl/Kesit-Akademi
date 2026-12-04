"""Türkçe arama: BM25 + hızlı fuzzy eşleşme."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

try:
    from rapidfuzz import fuzz
except Exception:  # noqa: BLE001
    fuzz = None


_UG = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                    "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c"})


def norm(value: str) -> str:
    return (value or "").lower().translate(_UG)


def tokens(value: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", norm(value))


class SearchIndex:
    def __init__(self, clips: list[dict[str, Any]]):
        self.clips = clips
        self.docs: list[dict[str, Any]] = []
        for clip in clips:
            fields = {
                "title": clip.get("title", ""),
                "source": " ".join(str(clip.get("source", {}).get(k, "")) for k in ("title", "channel", "video_id")),
                "topic": clip.get("topic_label", ""),
                "caption": clip.get("caption", ""),
                "takeaway": clip.get("takeaway", ""),
                "quote": clip.get("quote", ""),
                "terms": " ".join(clip.get("terms", [])),
                "questions": " ".join(clip.get("questions", [])),
            }
            text = " ".join(fields.values())
            self.docs.append({
                "clip": clip,
                "text": text,
                "tokens": tokens(text),
                "fields": fields,
                "field_tokens": {k: tokens(v) for k, v in fields.items()},
                "questions": clip.get("questions", []),
            })
        self.n = len(self.docs)
        self.df: Counter[str] = Counter()
        for doc in self.docs:
            self.df.update(set(doc["tokens"]))
        self.avgdl = sum(len(d["tokens"]) for d in self.docs) / max(1, self.n)
        self.k1, self.b = 1.5, 0.75

    def _idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def _bm25_counts(self, qterms, counts, dl):
        dl = max(1, dl)
        score = 0.0
        for term in qterms:
            tf = counts.get(term, 0)
            if not tf:
                continue
            idf = self._idf(term)
            score += idf * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * dl / max(1.0, self.avgdl)))
        return score

    def _bm25(self, qterms, doc):
        return self._bm25_counts(qterms, Counter(doc["tokens"]), len(doc["tokens"]))

    def _fuzzy(self, q: str, fields: dict[str, str]) -> tuple[float, str]:
        if fuzz is None:
            return 0.0, ""
        best, best_field = 0.0, ""
        for field, value in fields.items():
            if field == "script":
                continue
            if not value:
                continue
            r = fuzz.partial_ratio(q, norm(value))
            if r > best:
                best, best_field = r, field
        return best, best_field

    def search(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return [{"clip": c, "score": 0.0, "match": ""} for c in self.clips[:limit]]

        ql = norm(q)
        qterms = tokens(ql)
        results = []
        for doc in self.docs:
            score = self._bm25(qterms, doc)
            # soru metinleri ayrıca güçlü eşleşir
            q_counts = Counter(tokens(" ".join(doc["questions"])))
            score += 2.2 * self._bm25_counts(qterms, q_counts, max(1, sum(q_counts.values())))
            if ql and ql in doc["text"]:
                score += 6.0
            for field, value in doc["fields"].items():
                if ql in norm(value):
                    score += 10.0
            # soru metinleri ayrıca güçlü eşleşir
            for qq in doc["questions"]:
                if ql in norm(qq):
                    score += 16.0

            if fuzz is not None:
                best_question = max((fuzz.partial_ratio(ql, norm(qq)) for qq in doc["questions"]), default=0)
                if best_question >= 82:
                    score += (best_question - 82) / 100 * 12

            best_fuzz, best_field = self._fuzzy(ql, doc["fields"])
            if best_fuzz >= 78:
                score += (best_fuzz - 78) / 100.0 * 4.0
                if best_field in {"title", "caption", "takeaway"}:
                    score += 2.0

            results.append((score, doc["clip"], best_field if best_fuzz >= 78 else ""))
        results.sort(key=lambda x: x[0], reverse=True)
        if not results or results[0][0] <= 0:
            return []
        return [{"clip": c, "score": round(s, 2), "match": m} for s, c, m in results[:limit]]
