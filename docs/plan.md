# Study plan

Written on Nov 22, 2026, before any model answers were generated.

## Question

When a text-to-SQL model writes a query that runs but returns the wrong answer, which free check catches it, and how many correct answers does that check block?

## Data

Spider dev set: 1,034 questions over 20 SQLite databases (CC BY-SA 4.0, Yu et al., 2018). The data is downloaded by the user and is not stored in this repository.

Questions are shuffled once with seed 42. The study takes them in that order, up to 300 questions or until the time limit. A run that stops early is still a random sample.

## Model

Gemma 4 E4B (`gemma4:e4b-it-qat`) through Ollama on a local machine. The prompt has the database schema and the question. The main answer uses temperature 0.

## Labels

Each answer is compared with the benchmark's reference query by running both.

- **correct:** same rows. Column order is ignored. Row order counts only when the reference query has ORDER BY.
- **quietly wrong:** the query ran, but the rows differ.
- **failed:** the query did not run, so a user would see the failure.

Benchmark references can themselves be wrong, so a random sample of labels gets a hand check before any finding is treated as final.

## Checks

None of these use the reference answer.

| Check | Flags an answer when | Extra model calls |
|---|---|---|
| `empty_or_null` | The result has no rows, or every value is null | 0 |
| `reruns_disagree` | Either of 2 reruns at temperature 0.7 returns different rows or fails | 2 |
| `self_review` | The model says the query does not answer the question | 1 |
| `round_trip` | The model describes the query without seeing the question, then says that description does not match the question | 2 |

## What gets reported

For each check, and each combination of checks:

- share of quietly wrong answers caught
- share of correct answers wrongly flagged
- 95% Wilson intervals for both

No check is chosen as best until the hand check is done.

## What actually ran

Added after the run. The study reached 269 of the planned 300 questions before its time limit, in the fixed random order. It was stopped and resumed once to change its power settings, with no change to the method. Two questions had reference queries that would not run and are excluded, leaving 267.

The hand check covers 100 answers: all 57 labeled quietly wrong, plus a random 43 of the 202 labeled correct (seed 42). The reviewer does not see the automatic labels.

## Hand check result

Added after the hand check. The reviewer started from suggested labels and made the final call on each row. The verdicts were fixed before the automatic labels were opened.

| Automatic label | Reviewed right | Reviewed wrong | Unclear |
|---|---:|---:|---:|
| Quietly wrong (57) | 18 | 36 | 3 |
| Correct, sampled (43) | 40 | 2 | 1 |

Three answers first marked unclear were settled by checking the database. One returned the right value of 0. Two returned nothing because stored values in the flight database have stray spaces, so both the model and the reference missed real rows.

The other 159 answers labeled correct were not hand checked. Six of them were changed by the scan below, and the remaining 153 keep that label. Unclear answers stay in the outcome totals and are left out of check scores. The summary file also shows every check with unclear answers counted as right and as wrong.

## Stray space scan

Added after the hand check. Every answer that ran was also run on a copy of its database with leading and trailing spaces removed. Eight results changed, all in the flight database: the 2 settled above and 6 answers outside the hand check. Those 6 match the reference on the cleaned data but return an empty or zero result on the original data. The reviewer accepted them as wrong, so they count as wrong in the final results.

The best single check and best balance were named after these corrections. Five of the 11 answers caught by the empty-result check come from this one data problem.
