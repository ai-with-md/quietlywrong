"""Generate one answer per question, label it, and run the four checks."""

from __future__ import annotations

import json
import random
import re
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from .compare import first_word, has_order_by, is_empty_or_null, same_result
from .sqlrun import read_schema, run_query

DEFAULT_MODEL = "gemma4:e4b-it-qat"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"


def load_questions(data_dir: Path, seed: int = 42) -> list:
    """Spider dev questions in the study's fixed random order."""
    rows = json.loads((Path(data_dir) / "dev.json").read_text(encoding="utf-8"))
    items = [
        {"id": index, "db_id": row["db_id"], "question": row["question"], "gold": row["query"]}
        for index, row in enumerate(rows)
    ]
    random.Random(seed).shuffle(items)
    return items


def db_path(data_dir: Path, db_id: str) -> Path:
    return Path(data_dir) / "database" / db_id / f"{db_id}.sqlite"


def ollama_ask(model: str = DEFAULT_MODEL) -> Callable:
    def ask(prompt: str, temperature: float, seed: int) -> str:
        body = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "think": False,
            "keep_alive": "10m",
            "options": {"temperature": temperature, "seed": seed, "num_predict": 400},
        }
        request = urllib.request.Request(
            OLLAMA_URL, json.dumps(body).encode(), {"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)["message"].get("content", "")

    return ask


def extract_sql(text: str) -> str:
    """Take the SQL out of a model reply."""
    blocks = re.findall(r"```(?:sql|sqlite)?\s*(.*?)```", text or "", re.S | re.I)
    candidate = blocks[-1] if blocks else (text or "")
    match = re.search(r"\b(select|with)\b.*", candidate, re.S | re.I)
    if not match:
        return ""
    return match.group(0).strip().split(";")[0].strip()


def sql_prompt(schema: str, question: str) -> str:
    return (
        "Write one SQLite query that answers the question. Return only the query in a "
        f"```sql code block.\n\nDatabase schema:\n{schema}\n\nQuestion: {question}"
    )


def review_prompt(schema: str, question: str, sql: str) -> str:
    return (
        "Does this SQLite query correctly answer the question? Reply with only YES or NO."
        f"\n\nDatabase schema:\n{schema}\n\nQuestion: {question}\n\nQuery:\n{sql}"
    )


def describe_prompt(schema: str, sql: str) -> str:
    return (
        "In one plain sentence, say exactly what this SQLite query returns."
        f"\n\nDatabase schema:\n{schema}\n\nQuery:\n{sql}"
    )


def match_prompt(question: str, description: str) -> str:
    return (
        "A person made a request. A query was described below. Would that query's result "
        "correctly answer the request? Reply with only YES or NO."
        f"\n\nRequest: {question}\n\nQuery description: {description}"
    )


def _no_flag(reply: str) -> Optional[bool]:
    word = first_word(reply)
    if word == "NO":
        return True
    if word == "YES":
        return False
    return None


def evaluate(item: dict, data_dir: Path, ask: Callable) -> dict:
    """Run one question. The record keeps IDs and SQL, not the benchmark's text."""
    path = db_path(data_dir, item["db_id"])
    record = {"id": item["id"], "db_id": item["db_id"]}
    gold = run_query(path, item["gold"])
    if not gold.ok:
        return {**record, "label": "bad_reference", "error": gold.error}

    schema = read_schema(path)
    seed = 1000 + item["id"]
    sql = extract_sql(ask(sql_prompt(schema, item["question"]), 0.0, seed))
    record["sql"] = sql
    answer = run_query(path, sql)
    if not answer.ok:
        return {**record, "label": "failed", "error": answer.error}

    ordered = has_order_by(item["gold"])
    record["label"] = "correct" if same_result(gold.rows, answer.rows, ordered) else "wrong"

    disagree = False
    for offset in (1, 2):
        rerun_sql = extract_sql(ask(sql_prompt(schema, item["question"]), 0.7, seed + offset))
        rerun = run_query(path, rerun_sql)
        if not rerun.ok or not same_result(answer.rows, rerun.rows, False):
            disagree = True

    description = ask(describe_prompt(schema, sql), 0.0, seed + 4).strip()
    record["flags"] = {
        "empty_or_null": is_empty_or_null(answer.rows),
        "reruns_disagree": disagree,
        "self_review": _no_flag(ask(review_prompt(schema, item["question"], sql), 0.0, seed + 3)),
        "round_trip": _no_flag(ask(match_prompt(item["question"], description), 0.0, seed + 5)),
    }
    return record
