"""Decide whether two query results are the same answer."""

from __future__ import annotations

import re
from collections import Counter
from typing import Optional


def has_order_by(sql: str) -> bool:
    return re.search(r"\border\s+by\b", sql, re.I) is not None


def _cell(value):
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return round(float(value), 6)
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    if isinstance(value, str):
        return value.strip()
    return value


def _sort_key(row):
    return tuple((value is None, type(value).__name__, "" if value is None else value) for value in row)


def _matches(gold, pred, mapping, ordered) -> bool:
    moved = [tuple(row[index] for index in mapping) for row in pred]
    return gold == moved if ordered else Counter(gold) == Counter(moved)


def _mappings(gold_cols, pred_cols):
    """Column orders worth trying: each gold column must hold the same values."""
    size = len(gold_cols)
    used = [False] * size
    current: list = []

    def walk(position):
        if position == size:
            yield tuple(current)
            return
        for index in range(size):
            if not used[index] and gold_cols[position] == pred_cols[index]:
                used[index] = True
                current.append(index)
                yield from walk(position + 1)
                current.pop()
                used[index] = False

    yield from walk(0)


def same_result(gold: list, pred: list, ordered: bool = False, max_tries: int = 720) -> bool:
    """True if the rows match. Column order is ignored, row order only if `ordered`."""
    if len(gold) != len(pred):
        return False
    if not gold:
        return True
    if len(gold[0]) != len(pred[0]):
        return False
    gold_rows = [tuple(_cell(value) for value in row) for row in gold]
    pred_rows = [tuple(_cell(value) for value in row) for row in pred]
    gold_cols = [Counter(column) for column in zip(*gold_rows)]
    pred_cols = [Counter(column) for column in zip(*pred_rows)]
    for tries, mapping in enumerate(_mappings(gold_cols, pred_cols)):
        if tries >= max_tries:
            return False
        if _matches(gold_rows, pred_rows, mapping, ordered):
            return True
    return False


def is_empty_or_null(rows: list) -> bool:
    return not rows or all(value is None for row in rows for value in row)


def first_word(text: Optional[str]) -> str:
    match = re.search(r"[A-Za-z]+", text or "")
    return match.group(0).upper() if match else ""
