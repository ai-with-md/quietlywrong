import json
import sqlite3

import pytest

from quietlywrong.analyze import apply_review, load_review, score, summarize, wilson
from quietlywrong.compare import has_order_by, is_empty_or_null, same_result
from quietlywrong.sqlrun import read_schema, run_query
from quietlywrong.study import evaluate, extract_sql, load_questions


@pytest.fixture
def data_dir(tmp_path):
    folder = tmp_path / "database" / "shop"
    folder.mkdir(parents=True)
    conn = sqlite3.connect(folder / "shop.sqlite")
    conn.executescript(
        "CREATE TABLE item (id INTEGER, name TEXT, price REAL);"
        "INSERT INTO item VALUES (1,'pen',2.0),(2,'book',10.0),(3,'bag',30.0);"
    )
    conn.commit()
    conn.close()
    rows = [
        {"db_id": "shop", "question": "How many items?", "query": "SELECT count(*) FROM item"},
        {"db_id": "shop", "question": "Top price?", "query": "SELECT max(price) FROM item"},
    ]
    (tmp_path / "dev.json").write_text(json.dumps(rows))
    return tmp_path


def database(data_dir):
    return data_dir / "database" / "shop" / "shop.sqlite"


def test_select_runs(data_dir):
    result = run_query(database(data_dir), "SELECT name FROM item ORDER BY id")
    assert result.ok and result.rows == [("pen",), ("book",), ("bag",)]


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM item",
        "DROP TABLE item",
        "INSERT INTO item VALUES (9,'x',1)",
        "UPDATE item SET price = 0",
        "ATTACH DATABASE '/tmp/x.db' AS other",
        "PRAGMA writable_schema = 1",
        "SELECT 1; DROP TABLE item",
        "",
    ],
)
def test_unsafe_sql_is_refused_and_data_is_unchanged(data_dir, sql):
    assert not run_query(database(data_dir), sql).ok
    assert run_query(database(data_dir), "SELECT count(*) FROM item").rows == [(3,)]


def test_runaway_query_times_out(data_dir):
    sql = "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) SELECT count(*) FROM n"
    result = run_query(database(data_dir), sql, timeout=0.1)
    assert not result.ok


def test_row_limit(data_dir):
    sql = "WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n WHERE x<20) SELECT x FROM n"
    assert run_query(database(data_dir), sql, max_rows=10).error == "too many rows"


def test_schema(data_dir):
    assert "CREATE TABLE item" in read_schema(database(data_dir))


def test_same_rows_any_order():
    assert same_result([(1,), (2,)], [(2,), (1,)])
    assert not same_result([(1,), (2,)], [(2,), (1,)], ordered=True)


def test_column_order_is_ignored():
    assert same_result([(1, "a"), (2, "b")], [("a", 1), ("b", 2)])


def test_column_swap_cannot_mix_rows():
    assert not same_result([(1, "a"), (2, "b")], [("b", 1), ("a", 2)])


def test_duplicates_count():
    assert not same_result([(1,), (1,), (2,)], [(1,), (2,), (2,)])


def test_numbers_compare_by_value():
    assert same_result([(1,)], [(1.0,)])
    assert same_result([(0.3333333,)], [(0.3333334,)])
    assert not same_result([(1.0,)], [(1.1,)])


def test_extra_column_is_wrong():
    assert not same_result([(1,)], [(1, 2)])


def test_nulls_and_empty():
    assert same_result([], [])
    assert same_result([(None,)], [(None,)])
    assert not same_result([], [(1,)])
    assert is_empty_or_null([]) and is_empty_or_null([(None, None)])
    assert not is_empty_or_null([(None, 1)])


def test_order_by_detection():
    assert has_order_by("select a from b ORDER  BY a")
    assert not has_order_by("select border from b")


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("```sql\nSELECT 1;\n```", "SELECT 1"),
        ("Here it is:\n```\nselect a from b\n```", "select a from b"),
        ("SELECT a FROM b;", "SELECT a FROM b"),
        ("```sql\nWITH x AS (SELECT 1) SELECT * FROM x;\n```", "WITH x AS (SELECT 1) SELECT * FROM x"),
        ("I cannot answer.", ""),
        ("", ""),
    ],
)
def test_extract_sql(reply, expected):
    assert extract_sql(reply) == expected


def test_question_order_is_fixed(data_dir):
    assert load_questions(data_dir) == load_questions(data_dir)


def fake_ask(sql, rerun=None, review="YES", trip="YES"):
    def ask(prompt, temperature, seed):
        if prompt.startswith("Write one"):
            return f"```sql\n{(rerun if temperature > 0 and rerun else sql)}\n```"
        if prompt.startswith("Does this"):
            return review
        if prompt.startswith("In one plain"):
            return "It returns something."
        return trip

    return ask


def item(data_dir, index=0):
    return next(q for q in load_questions(data_dir) if q["id"] == index)


def test_evaluate_correct(data_dir):
    record = evaluate(item(data_dir), data_dir, fake_ask("SELECT count(*) FROM item"))
    assert record["label"] == "correct"
    assert not any(record["flags"].values())
    assert "question" not in record and "gold" not in record


def test_evaluate_quietly_wrong_with_flags(data_dir):
    ask = fake_ask("SELECT count(*) + 1 FROM item", rerun="SELECT 7", review="NO", trip="NO.")
    record = evaluate(item(data_dir), data_dir, ask)
    assert record["label"] == "wrong"
    assert record["flags"]["reruns_disagree"] is True
    assert record["flags"]["self_review"] is True
    assert record["flags"]["round_trip"] is True


def test_evaluate_failed_skips_checks(data_dir):
    record = evaluate(item(data_dir), data_dir, fake_ask("SELECT nope FROM item"))
    assert record["label"] == "failed" and "flags" not in record


def test_unclear_review_is_recorded_as_none(data_dir):
    ask = fake_ask("SELECT count(*) FROM item", review="Maybe")
    assert evaluate(item(data_dir), data_dir, ask)["flags"]["self_review"] is None


def test_wilson_known_value():
    assert wilson(50, 100) == [0.4038, 0.5962]
    assert wilson(0, 0) == [0.0, 1.0]


def test_scoring_and_summary():
    records = [
        {"id": 1, "label": "wrong", "flags": {"self_review": True, "round_trip": False}},
        {"id": 2, "label": "wrong", "flags": {"self_review": False, "round_trip": True}},
        {"id": 3, "label": "correct", "flags": {"self_review": True, "round_trip": None}},
        {"id": 4, "label": "correct", "flags": {"self_review": False, "round_trip": False}},
        {"id": 5, "label": "failed"},
    ]
    one = score(records, ("self_review",))
    both = score(records, ("self_review", "round_trip"))
    assert (one["wrong_caught"], one["correct_flagged"]) == (1, 1)
    assert (both["wrong_caught"], both["correct_flagged"]) == (2, 1)
    summary = summarize(records)
    assert summary["correct_rate"] == 0.4
    assert summary["quietly_wrong_rate"] == 0.4
    assert summary["wrong_share_of_errors"] == round(2 / 3, 4)
    assert summary["unclear_replies"] == {"round_trip": 1}


def reviewed_records():
    return [
        {"id": 1, "label": "wrong", "flags": {"self_review": True}},
        {"id": 2, "label": "wrong", "flags": {"self_review": True}},
        {"id": 3, "label": "correct", "flags": {"self_review": False}},
        {"id": 4, "label": "correct", "flags": {"self_review": False}},
        {"id": 5, "label": "failed"},
    ]


def test_review_replaces_labels_and_keeps_the_rest():
    records = reviewed_records()
    updated = apply_review(records, {1: "right", 3: "unclear"})
    assert [r["label"] for r in updated] == ["correct", "wrong", "unclear", "correct", "failed"]
    assert records[0]["label"] == "wrong"


def test_unclear_answers_stay_in_totals_but_not_check_scores():
    summary = summarize(apply_review(reviewed_records(), {3: "unclear"}))
    assert summary["answered"] == 5
    assert summary["correct_rate"] == 0.2
    row = summary["checks"][0]
    assert (row["wrong_total"], row["correct_total"]) == (2, 1)


@pytest.mark.parametrize("unclear, wrong_total, correct_total", [("correct", 2, 2), ("wrong", 3, 1)])
def test_unclear_can_be_counted_either_way(unclear, wrong_total, correct_total):
    updated = apply_review(reviewed_records(), {3: "unclear"}, unclear)
    row = score(updated, ("self_review",))
    assert (row["wrong_total"], row["correct_total"]) == (wrong_total, correct_total)


@pytest.mark.parametrize("bad_id", [5, 99])
def test_review_rejects_ids_without_a_scored_answer(bad_id):
    with pytest.raises(ValueError):
        apply_review(reviewed_records(), {bad_id: "right"})


def test_load_review(tmp_path):
    path = tmp_path / "review.csv"
    path.write_text("id,verdict\n7,right\n8,unclear\n", encoding="utf-8")
    assert load_review(path) == {7: "right", 8: "unclear"}
