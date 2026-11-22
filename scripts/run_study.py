"""Run the study on a local model. Safe to stop and resume."""

import argparse
import json
import os
import time
from pathlib import Path

from quietlywrong.study import DEFAULT_MODEL, evaluate, load_questions, ollama_ask


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, help="folder with dev.json and database/")
    parser.add_argument("--out", required=True, help="JSON Lines file for results")
    parser.add_argument("--limit", type=int, default=300)
    parser.add_argument("--minutes", type=float, default=None, help="stop starting new questions after this")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        with open(out, encoding="utf-8") as handle:
            done = {json.loads(line)["id"] for line in handle if line.strip()}

    stop_at = None if args.minutes is None else time.time() + args.minutes * 60
    ask = ollama_ask(args.model)
    items = load_questions(Path(args.data))[: args.limit]

    with open(out, "a", encoding="utf-8") as handle:
        for position, item in enumerate(items, 1):
            if item["id"] in done:
                continue
            if stop_at is not None and time.time() >= stop_at:
                print("time limit reached", flush=True)
                break
            record = evaluate(item, Path(args.data), ask)
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
            if position % 10 == 0:
                print(f"{position}/{len(items)}", flush=True)


if __name__ == "__main__":
    main()
