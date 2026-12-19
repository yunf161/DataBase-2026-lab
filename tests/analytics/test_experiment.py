"""只读、核对、题库和审核的离线测试。"""
from unittest.mock import patch

import pytest

from analytics.nl2sql import experiment as exp
from analytics.nl2sql.generate_sql import encode, load
from analytics.nl2sql.review_page import render
from analytics.nl2sql.sandbox import HERE, check_select


def test_questions_have_independent_references():
    questions = load(HERE / "questions.json")
    assert [q["id"] for q in questions] == [f"Q{i:02d}" for i in range(1, 16)]
    for question in questions:
        assert question["columns"] and question["question"] and question["expected"]
        check_select((HERE / "reference" / (question["id"] + ".sql")).read_text(encoding="utf-8-sig"))


@pytest.mark.parametrize("sql", [
    "DELETE FROM dbo.Product", "SELECT 1; SELECT 2", "SELECT * INTO copy FROM dbo.Product",
    "SELECT 1 /* comments */; UPDATE dbo.Inventory SET Quantity=0",
    "WITH t AS (SELECT 1 AS n) DELETE FROM dbo.Product",
    "SELECT 1 AS a FROM OPENQUERY(other, 'SELECT 1')",
    "SELECT * FROM sys.tables", "EXECUTE AS USER='dbo'", "SELECT 1; REVERT;",
    "SELECT 1 FROM dbo.Product OPTION (MAXDOP 2)",
    "SELECT 1 OPTION (MAXRECURSION 0)", "SELECT 1 OPTION (MAXRECURSION 101)",
    "SELECT 1 OPTION (MAXRECURSION 100, MAXDOP 2)",
])
def test_reject_non_experiment_sql(sql):
    with pytest.raises(ValueError):
        check_select(sql)


def test_literal_is_not_treated_as_an_instruction():
    check_select("-- single read\n;WITH t AS (SELECT N'UPDATE; DELETE' AS word) SELECT word FROM t;")
    check_select("WITH t AS (SELECT 1 AS n) SELECT n FROM t OPTION (MAXRECURSION 100);")


def test_comparison_ignores_only_permitted_differences():
    target = {"columns": ["id", "price"], "rows": [[1, "3.50"], [2, None], [2, None]]}
    data = {"columns": ["code", "value"], "rows": [[2, None], [1, 3.5], [2, None]]}
    assert exp.matches(target, data, False)
    assert not exp.matches(target, data, True)
    data["rows"].pop()
    assert not exp.matches(target, data, False)
    assert not exp.matches({"rows": [], "columns": ["x"]}, {"rows": [], "columns": ["a", "b"]}, False)


def test_review_cannot_skip_questions_or_substitute_sql(tmp_path):
    records = {"Q01": {"sha256": "original", "sql": "SELECT 1"}}
    entry = {"id": "Q01", "decision": "approve", "note": "", "sha256": "original", "semantic_issue": ""}
    for data in [[], [entry, entry], [{**entry, "sha256": "different"}],
                 [{**entry, "decision": "reject"}], [{**entry, "decision": ""}]]:
        (tmp_path / "review.json").write_bytes(encode(data))
        with pytest.raises(ValueError):
            exp.approved_items(tmp_path, records)
    (tmp_path / "review.json").write_bytes(encode([entry]))
    assert exp.approved_items(tmp_path, records)["Q01"]["sql"] == "SELECT 1"


def test_rejected_not_run_and_semantic_issue_overrides_matching_rows():
    expected = {"columns": ["n"], "rows": [[42]]}
    item = {"sql": "SELECT 42", "decision": "reject", "note": "检查范围", "semantic_issue": "日期写死"}
    question = {"id": "Q01", "ordered": False}
    with patch.object(exp, "query", return_value=expected) as execute:
        assert not exp.grade(None, question, item, expected)["executable"]
        execute.assert_not_called()
        item["decision"] = "approve"
        result = exp.grade(None, question, item, expected)
        assert result["executable"] and not result["correct"]
        item["semantic_issue"] = ""
        assert exp.grade(None, question, item, expected)["correct"]


def test_model_text_only_appears_as_escaped_data():
    text = "</script><img src=x onerror=alert(1)>"
    page = render([{"id": "Q01", "question": "问题", "expected": "答案"}],
                  {"Q01": {"sql": "SELECT 1", "content": text, "sha256": "test"}}, 1)
    assert text not in page and "default-src 'none'" in page
