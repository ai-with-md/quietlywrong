"""Score each check: wrong answers caught against correct answers wrongly flagged."""

from __future__ import annotations

import csv
import itertools
import json
import math
from collections import Counter
from pathlib import Path

CHECKS = ("empty_or_null", "reruns_disagree", "self_review", "round_trip")
EXTRA_CALLS = {"empty_or_null": 0, "reruns_disagree": 2, "self_review": 1, "round_trip": 2}


def wilson(hits: int, total: int, z: float = 1.959964) -> list:
    """95% Wilson interval for a proportion."""
    if total == 0:
        return [0.0, 1.0]
    rate = hits / total
    denominator = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total)) / denominator
    return [round(max(0.0, center - margin), 4), round(min(1.0, center + margin), 4)]


def load_records(path: Path) -> list:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def load_review(path: Path) -> dict:
    """Read hand-check verdicts from a CSV with id and verdict columns."""
    with open(path, encoding="utf-8", newline="") as handle:
        return {int(row["id"]): row["verdict"] for row in csv.DictReader(handle)}


def apply_review(records: list, review: dict, unclear: str = "unclear") -> list:
    """Replace automatic labels with hand-check verdicts.

    Answers outside the review keep their automatic label. Unclear answers are
    left out of check scores unless `unclear` is "correct" or "wrong".
    """
    labels = {"right": "correct", "wrong": "wrong", "unclear": unclear}
    reviewable = {r["id"] for r in records if r["label"] in ("correct", "wrong")}
    unknown = set(review) - reviewable
    if unknown:
        raise ValueError(f"review has ids with no scored answer: {sorted(unknown)}")
    return [
        {**record, "label": labels[review[record["id"]]]} if record["id"] in review else record
        for record in records
    ]


def _flagged(record: dict, combo: tuple) -> bool:
    return any(record["flags"].get(name) is True for name in combo)


def score(records: list, combo: tuple) -> dict:
    wrong = [r for r in records if r["label"] == "wrong"]
    correct = [r for r in records if r["label"] == "correct"]
    caught = sum(_flagged(r, combo) for r in wrong)
    blocked = sum(_flagged(r, combo) for r in correct)
    return {
        "checks": list(combo),
        "extra_model_calls": sum(EXTRA_CALLS[name] for name in combo),
        "wrong_caught": caught,
        "wrong_total": len(wrong),
        "wrong_caught_rate": round(caught / len(wrong), 4) if wrong else None,
        "wrong_caught_ci": wilson(caught, len(wrong)),
        "correct_flagged": blocked,
        "correct_total": len(correct),
        "correct_flagged_rate": round(blocked / len(correct), 4) if correct else None,
        "correct_flagged_ci": wilson(blocked, len(correct)),
    }


def summarize(records: list) -> dict:
    labels = Counter(record["label"] for record in records)
    answered = labels["correct"] + labels["wrong"] + labels["failed"] + labels["unclear"]
    combos = [
        combo
        for size in range(1, len(CHECKS) + 1)
        for combo in itertools.combinations(CHECKS, size)
    ]
    unclear = Counter(
        name
        for record in records
        for name, value in record.get("flags", {}).items()
        if value is None
    )
    return {
        "questions": len(records),
        "answered": answered,
        "labels": dict(labels),
        "correct_rate": round(labels["correct"] / answered, 4) if answered else None,
        "quietly_wrong_rate": round(labels["wrong"] / answered, 4) if answered else None,
        "failed_rate": round(labels["failed"] / answered, 4) if answered else None,
        "wrong_share_of_errors": (
            round(labels["wrong"] / (labels["wrong"] + labels["failed"]), 4)
            if labels["wrong"] + labels["failed"]
            else None
        ),
        "unclear_replies": dict(unclear),
        "checks": [score(records, combo) for combo in combos],
    }
