"""Turn the raw answers into a summary file."""

import argparse
import json
from pathlib import Path

from quietlywrong.analyze import apply_review, load_records, load_review, summarize


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answers", required=True)
    parser.add_argument("--review", help="CSV of hand-check verdicts (id, verdict)")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    records = load_records(Path(args.answers))
    if args.review:
        review = load_review(Path(args.review))
        summary = summarize(apply_review(records, review))
        summary["checks_if_unclear_are_right"] = summarize(
            apply_review(records, review, "correct")
        )["checks"]
        summary["checks_if_unclear_are_wrong"] = summarize(
            apply_review(records, review, "wrong")
        )["checks"]
    else:
        summary = summarize(records)
    Path(args.out).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {key: value for key, value in summary.items() if not key.startswith("checks")},
            indent=2,
        )
    )
    for row in sorted(summary["checks"], key=lambda r: -(r["wrong_caught_rate"] or 0)):
        print(
            f"{'+'.join(row['checks']):<58} caught {row['wrong_caught']}/{row['wrong_total']}  "
            f"correct flagged {row['correct_flagged']}/{row['correct_total']}"
        )


if __name__ == "__main__":
    main()
