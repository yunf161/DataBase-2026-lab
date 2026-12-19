"""全部使用离线应答，不加载本机密钥，不连接模型或数据库。"""
import io
import json
from unittest.mock import Mock
from urllib.error import HTTPError

import pytest

from analytics.nl2sql import generate_sql as gen


SECRET = "fixture-key-do-not-log"
SQL = "  SELECT 1;\r\n"
CONTENT = f"```SQL\r\n{SQL}```\r\n说明"


@pytest.fixture
def experiment(tmp_path, monkeypatch):
    monkeypatch.delenv("NL2SQL_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setattr(gen, "KEY_FILE", tmp_path / "test-key.txt")
    opener = Mock()
    opener.open.side_effect = lambda *a, **kw: reply()
    monkeypatch.setattr(gen, "build_opener", lambda handler: opener)
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    questions = [{"id": f"Q{i:02d}", "question": f"问题 {i}", "expected": "私有答案",
                  "columns": ["私有列名"], "ordered": False} for i in range(1, 16)]
    (inputs / "questions.json").write_bytes(gen.encode(questions))
    (inputs / "schema_context.md").write_text("表结构", encoding="utf-8")
    (inputs / "prompt_v1.txt").write_text("模板一", encoding="utf-8")
    (tmp_path / "manifest.json").write_bytes(gen.encode({
        "server_version": "17.0", "as_of": "2026-12-19", "dataset_sha256": "private-dataset-digest",
        "inputs_sha256": {p.name: gen.digest(p.read_bytes()) for p in inputs.iterdir()},
    }))
    return tmp_path, opener.open


def reply(content=CONTENT):
    return io.BytesIO(gen.encode({"model": "deepseek-flash", "id": "request-id", "usage": {"total_tokens": 100},
                                 "choices": [{"message": {"content": content}, "finish_reason": "stop"}]}))


def test_offline_preview_and_missing_key(experiment, monkeypatch, capsys):
    run, send = experiment
    args = ["--run-dir", str(run), "--round", "1"]
    with monkeypatch.context() as patch:
        patch.setattr(gen, "read_key", Mock(side_effect=AssertionError("不应读取密钥")))
        assert gen.main(args + ["--dry-run"]) == 0
    assert gen.main(args) == 1
    assert "NL2SQL_API_KEY" in capsys.readouterr().err
    send.assert_not_called()
    assert not (run / "round1").exists()


def test_key_sources(experiment, monkeypatch):
    gen.KEY_FILE.write_text("file-key\n", encoding="utf-8-sig")
    assert gen.read_key() == "file-key"
    monkeypatch.setenv("DEEPSEEK_API_KEY", "provider-key")
    assert gen.read_key() == "provider-key"
    monkeypatch.setenv("NL2SQL_API_KEY", "experiment-key")
    assert gen.read_key() == "experiment-key"
    monkeypatch.setenv("NL2SQL_API_KEY", "invalid\nkey")
    with pytest.raises(gen.GenerationError):
        gen.read_key()


def test_request_scope_and_raw_evidence(experiment, monkeypatch, capsys):
    run, send = experiment
    monkeypatch.setenv("DEEPSEEK_API_KEY", SECRET)
    gen.generate(run, 1)
    assert send.call_count == 15
    for i, call in enumerate(send.call_args_list, 1):
        req = call.args[0]
        assert req.full_url == "https://api.deepseek.com/chat/completions"
        assert req.unredirected_hdrs["Authorization"] == "Bearer " + SECRET
        assert gen.NoRedirect().redirect_request(req, None, 307, "", {}, "https://example.invalid") is None
        payload = json.loads(req.data)
        assert payload["model"] == "deepseek-flash"
        assert payload["thinking"] == {"type": "disabled"}
        assert payload["max_tokens"] == 2048
        assert payload["messages"][1] == {"role": "user", "content": f"Q{i:02d}\n问题 {i}"}
        assert all(v in payload["messages"][0]["content"] for v in ["17.0", "2026-12-19", "模板一", "表结构"])
        assert all(v not in req.data.decode() for v in ["私有", "ordered", "private-dataset-digest", SECRET])
    item = run / "round1/Q01"
    data = gen.load(item / "response.json")
    assert data["content"] == CONTENT and data["explanation"] == "说明"
    assert data["usage"]["total_tokens"] == 100
    assert (item / "raw.sql").read_bytes() == SQL.encode()
    assert data["sql_sha256"] == gen.digest(SQL.encode())
    assert all(SECRET.encode() not in p.read_bytes() for p in run.rglob("*") if p.is_file())
    assert SECRET not in str(capsys.readouterr())


@pytest.mark.parametrize("content", ["SELECT 1", CONTENT * 2, "```sql\n  \n```", "```sql\nSELECT 1"])
def test_unparseable_reply_is_kept_once(experiment, monkeypatch, content):
    run, send = experiment
    monkeypatch.setenv("NL2SQL_API_KEY", SECRET)
    send.side_effect = lambda *a, **kw: reply(content)
    gen.generate(run, 1)
    gen.generate(run, 1)
    item = run / "round1/Q01"
    data = gen.load(item / "response.json")
    assert data["content"] == content and data["sql_sha256"] is None
    assert not (item / "raw.sql").exists() and send.call_count == 15


def test_resume_after_http_error_never_replaces_evidence(experiment, monkeypatch, capsys):
    run, send = experiment
    monkeypatch.setenv("NL2SQL_API_KEY", SECRET)
    send.side_effect = [reply(), HTTPError("invalid", 429, SECRET, {}, io.BytesIO(SECRET.encode()))]
    assert gen.main(["--run-dir", str(run), "--round", "1"]) == 1
    errors = capsys.readouterr().err
    assert "429" in errors and SECRET not in errors
    evidence = run / "round1/Q01/response.json"
    original = evidence.read_bytes()
    assert not (run / "round1/Q02/response.json").exists()
    send.side_effect = lambda *a, **kw: reply()
    gen.generate(run, 1)
    assert send.call_count == 16 and original == evidence.read_bytes()
    raw = evidence.with_name("raw.sql")
    raw.write_bytes(b"SELECT 123")
    with pytest.raises(gen.GenerationError, match="raw.sql"):
        gen.generate(run, 1)
    assert raw.read_bytes() == b"SELECT 123"


def test_rejects_key_in_response(experiment, monkeypatch):
    run, send = experiment
    monkeypatch.setenv("NL2SQL_API_KEY", SECRET)
    send.side_effect = [reply(SECRET)]
    with pytest.raises(gen.GenerationError, match="密钥"):
        gen.generate(run, 1)
    assert not (run / "round1/Q01/response.json").exists()


def test_round_two_requires_review_and_only_prompt_changes(experiment, monkeypatch):
    run, send = experiment
    monkeypatch.setenv("NL2SQL_API_KEY", SECRET)
    gen.generate(run, 1)
    prompt = run / "inputs/prompt_v2.txt"
    prompt.write_text("模板一", encoding="utf-8")
    with pytest.raises(gen.GenerationError, match="summary"):
        gen.generate(run, 2)
    (run / "round1/summary.json").write_bytes(gen.encode({"round": 1, "total": 15, "results": [{}] * 15}))
    with pytest.raises(gen.GenerationError, match="一致"):
        gen.generate(run, 2)
    prompt.write_text("模板二", encoding="utf-8")
    gen.generate(run, 2)
    assert send.call_count == 30
    first, second = (send.call_args_list[i].args[0].data.decode() for i in (0, 15))
    assert first.replace("模板一", "模板二") == second
    (run / "inputs/schema_context.md").write_text("已修改", encoding="utf-8")
    with pytest.raises(gen.GenerationError, match="快照"):
        gen.generate(run, 2)
