"""第 14 周正式组卷、合并计分和离线对照页。"""
import pytest

from analytics.nl2sql import balanced, balanced_view
from analytics.nl2sql.generate_sql import digest, encode


def test_question_sources_and_applicable_samples():
    questions = balanced.assemble()
    assert [q["id"] for q in questions] == [f"Q{i:02d}" for i in range(1, 16)]
    assert [q["difficulty"] for q in questions] == ["简单"] * 3 + ["中等"] * 4 + ["复杂"] * 8
    assert len({q["source"] for q in questions}) == 15
    assert all((balanced.HERE / q["source"]).is_file() for q in questions)
    for label in ("base", "extra"):
        assert balanced.applicable(questions, label) == questions
    assert balanced.applicable(questions, "cutoff") == [questions[7]]
    assert questions[7]["source"] == "advanced/reference/Q03.sql"


@pytest.mark.parametrize("failed, executable, reason", [
    (None, True, ""), ("cutoff", True, "截止日样例 · 结果不符"), ("extra", False, "扩展样例 · 执行失败"),
])
def test_all_applicable_samples_must_pass(failed, executable, reason):
    checks = {tag: dict(executable=True, correct=True, issue="") for tag in ("base", "extra", "cutoff")}
    if failed:
        checks[failed].update(executable=executable, correct=False, issue="结果不符" if executable else "执行失败")
    result = balanced.combine("Q08", {"sha256": "original", "note": "核对日期"}, checks)
    assert result["correct"] is (failed is None)
    assert result["executable"] is executable
    assert result["issue"] == reason


def test_offline_comparison(tmp_path, monkeypatch):
    questions = balanced.assemble()
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs/questions.json").write_bytes(encode(questions))
    target = {"columns": ["n"], "rows": [[1]]}
    reference = {tag: {q["id"]: target for q in balanced.applicable(questions, tag)}
                 for tag in ("base", "extra", "cutoff")}
    data = encode(reference)
    (tmp_path / "reference.json").write_bytes(data)
    (tmp_path / "manifest.json").write_bytes(encode({"reference_sha256": digest(data)}))

    records = {}
    for number, errors in [(1, {"Q08": "cutoff", "Q09": "extra"}), (2, {"Q01": "base"})]:
        results = []
        records[number] = {}
        for q in questions:
            key = q["id"]
            item = dict(sql=f"SELECT {number}", sha256=f"{number}-{key}", explanation="<script>模型说明</script>",
                        note="核对样例")
            records[number][key] = item
            checks = {tag: dict(correct=True, executable=True, actual=target, issue="")
                      for tag, expected in reference.items() if key in expected}
            if key in errors:
                checks[errors[key]].update(correct=False, actual=dict(target, rows=[[0]]), issue="结果不符")
            results.append(balanced.combine(key, item, checks))
        folder = tmp_path / f"round{number}"
        folder.mkdir()
        summary = dict(total=15, executable=15, correct=15 - len(errors), results=results)
        (folder / "summary.json").write_bytes(encode(summary))
    monkeypatch.setattr(balanced_view, "responses", lambda run, number: records[number])
    page = balanced_view.build(tmp_path).read_text(encoding="utf-8")
    assert "13 / 15" in page and "14 / 15" in page
    assert "改对 <b>2</b>" in page and "退步 <b>1</b>" in page and "曾答错 3" in page
    assert page.count("<strong>截止日加测</strong>") == 1 and 'class="diff"' in page
    assert page.count("SELECT 1") == page.count("SELECT 2") == 15
    assert "<script>" not in page and "&lt;script&gt;模型说明" in page

    (tmp_path / "reference.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="参考值"):
        balanced_view.build(tmp_path)
