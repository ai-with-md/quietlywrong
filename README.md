# quietlywrong

**When a text-to-SQL model writes a query that runs but gives the wrong answer, which free check catches it?**

A query that crashes is easy to notice. A query that runs and returns a believable wrong number is not. In this study, **44 of the model's 52 confirmed mistakes (85%) ran without any error**.

The benchmark's automatic score needed correcting too. **Of the 57 answers it marked wrong, a hand check found 18 were right**, 36 were wrong, and 3 were unclear. It also passed 8 wrong answers, because stray spaces in one database made the model and the reference return the same empty or zero result.

## Results

Gemma 4 E4B, running locally, answered 267 random questions from the Spider benchmark:

| Outcome | Questions | Share |
|---|---:|---:|
| Correct | 211 | 79.0% |
| Ran, but wrong | 44 | 16.5% |
| Failed to run | 8 | 3.0% |
| Unclear after hand check | 4 | 1.5% |

Each check below works without knowing the right answer:

| Check | Wrong answers caught | Correct answers wrongly flagged | Extra model calls |
|---|---|---|---:|
| Result is empty or all null | 11 of 44 (25%) | 6 of 211 (3%) | 0 |
| Two reruns disagree | 15 of 44 (34%) | 16 of 211 (8%) | 2 |
| **Model reviews its own query** | **19 of 44 (43%)** | **17 of 211 (8%)** | **1** |
| Describe the query, compare with the question | 14 of 44 (32%) | 29 of 211 (14%) | 2 |
| **Empty result + self review** | **26 of 44 (59%)** | **22 of 211 (10%)** | **1** |
| Reruns + self review | 25 of 44 (57%) | 29 of 211 (14%) | 3 |
| Empty result + reruns + self review | 31 of 44 (70%) | 34 of 211 (16%) | 3 |
| All four | 33 of 44 (75%) | 57 of 211 (27%) | 5 |

- **Best single check: asking the model to review its own query.** It caught the most wrong answers and needs only one extra call.
- **Best balance: empty result plus self review.** It caught about 6 in 10 wrong answers, flagged about 1 in 10 correct ones, and still needs only one extra call.
- **To catch more, add reruns.** That catches about 7 in 10 wrong answers, but flags about 1 in 6 correct ones.
- **Running everything costs too much.** All four checks flagged more than 1 in 4 correct answers.

These rankings are from a small sample. Self review caught between 30% and 58% of wrong answers, and reruns caught between 22% and 49%, so those ranges overlap. Empty result plus self review caught between 44% and 72%, and flagged between 7% and 15% of correct answers. Five of the 11 answers caught by the empty-result check come from the stray spaces in one database, so expect that check to help less on cleaner data. Every combination is in [results/summary.json](results/summary.json), including what happens if the 4 unclear answers are counted as right or as wrong.

## What this can't tell you

- This is one small local model on one academic benchmark. Real company databases are messier.
- The hand check covered all 57 answers marked wrong and a random 43 of the 202 marked correct. Of those 43, 40 were right, 2 were wrong and 1 was unclear.
- A scan for stray spaces then moved 6 more answers from correct to wrong, for example a count of 0 flights that should be 21. The remaining 153 answers marked correct keep their automatic label, so other kinds of mistakes may still be hiding there.
- One person made the final calls, starting from suggested labels, without being shown the automatic scores. Three unclear answers were then settled by checking the database. This is not two independent reviews.
- The run reached 269 of a planned 300 questions before its time limit. Questions were in random order, so this is still a random sample. Two had reference queries that would not run.
- The checks were tested once, with one prompt wording each.

## How it works

The [study plan](docs/plan.md) was written before any answers were generated.

1. The model gets the database schema and a question, and writes one SQL query.
2. The query runs read-only, with time and row limits. Anything other than a SELECT is refused.
3. Its rows are compared with the reference query's rows. Column order is ignored. Row order counts only when the reference uses ORDER BY.
4. Each check flags the answer or not, without seeing the reference.
5. A hand check, database checks and a stray-space scan correct the automatic labels. Every change is in [results/hand_check.csv](results/hand_check.csv).

## Run it yourself

It is free and runs on your own machine, at about 13 seconds per question on a Mac with 26 GB of memory. Download the Spider data from the [official page](https://yale-lily.github.io/spider), then point `--data` at the folder holding `dev.json` and `database/`.

```bash
pip install -e .
```

```bash
ollama pull gemma4:e4b-it-qat
```

```bash
python scripts/run_study.py --data path/to/spider_data --out my_answers.jsonl
```

```bash
python scripts/analyze.py --answers my_answers.jsonl --out my_summary.json
```

A stopped run continues where it left off. To reproduce the hand-checked numbers in this README:

```bash
python scripts/analyze.py --answers results/answers.jsonl --review results/hand_check.csv --out results/summary.json
```

## Data and license

The code is MIT licensed. Spider is by [Yu et al., 2018](https://arxiv.org/abs/1809.08887) and is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Its questions and databases are not stored in this repository.
