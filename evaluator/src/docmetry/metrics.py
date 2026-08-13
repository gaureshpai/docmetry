"""Small deterministic metrics used by stage evaluators."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable, Sequence

from rapidfuzz.fuzz import ratio


def normalize(text: str) -> str:
    text = text.casefold().replace("\u00ad", "")
    text = re.sub(r"[-‐‑‒–—]\s*\n", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokens(text: str) -> list[str]:
    return re.findall(r"[\w$%]+(?:[.,]\w+)*", normalize(text))


def token_precision_recall(expected: str, actual: str) -> tuple[float, float]:
    wanted = Counter(tokens(expected))
    found = Counter(tokens(actual))
    overlap = sum((wanted & found).values())
    return (
        overlap / sum(found.values()) if found else 0.0,
        overlap / sum(wanted.values()) if wanted else 1.0,
    )


def similarity(expected: str, actual: str) -> float:
    return ratio(normalize(expected), normalize(actual)) / 100


def reciprocal_rank(ranks: Sequence[int | None]) -> float:
    for rank in ranks:
        if rank is not None and rank > 0:
            return 1 / rank
    return 0.0


def recall_at(results: Iterable[str], relevant: set[str], k: int) -> float:
    selected = list(results)[:k]
    return len(set(selected) & relevant) / len(relevant) if relevant else 1.0


def bbox_iou(first: Sequence[float], second: Sequence[float]) -> float:
    left, top = max(first[0], second[0]), max(first[1], second[1])
    right, bottom = min(first[2], second[2]), min(first[3], second[3])
    intersection = max(0.0, right - left) * max(0.0, bottom - top)
    area_a = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
    area_b = max(0.0, second[2] - second[0]) * max(0.0, second[3] - second[1])
    union = area_a + area_b - intersection
    return intersection / union if union else 1.0


def edit_distance(expected: Sequence[str], actual: Sequence[str]) -> int:
    rows = list(range(len(actual) + 1))
    for i, wanted in enumerate(expected, 1):
        next_row = [i]
        for j, found in enumerate(actual, 1):
            next_row.append(
                min(next_row[-1] + 1, rows[j] + 1, rows[j - 1] + (wanted != found))
            )
        rows = next_row
    return rows[-1]


def word_error_rate(expected: str, actual: str) -> float:
    wanted, found = tokens(expected), tokens(actual)
    return edit_distance(wanted, found) / len(wanted) if wanted else 0.0


def ndcg(relevances: Sequence[float], k: int) -> float:
    values = list(relevances)[:k]
    dcg = sum(
        (2**value - 1) / math.log2(index + 2) for index, value in enumerate(values)
    )
    ideal = sorted(values, reverse=True)
    idcg = sum(
        (2**value - 1) / math.log2(index + 2) for index, value in enumerate(ideal)
    )
    return dcg / idcg if idcg else 1.0
