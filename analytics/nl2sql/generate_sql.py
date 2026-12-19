"""逐题调用 DeepSeek Flash，保存原始回复和 SQL，等待人工审核。不会连接数据库。"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener


ENDPOINT = "https://api.deepseek.com/chat/completions"
OPTIONS = {"model": "deepseek-flash", "thinking": {"type": "disabled"}, "max_tokens": 2048}
KEY_FILE = Path(__file__).resolve().parents[2] / "instance/nl2sql-key.txt"
SQL_BLOCK = re.compile(
    r"^[ \t]*```(?:sql|tsql)[ \t]*\r?\n(?P<sql>.*?)^[ \t]*```[ \t]*\r?$",
    re.IGNORECASE | re.DOTALL | re.MULTILINE,
)


class GenerationError(Exception):
    """仅含可以安全展示给用户的错误说明。"""


def read_key():
    key = os.environ.get("NL2SQL_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
    if not key and KEY_FILE.is_file():
        key = KEY_FILE.read_text(encoding="utf-8-sig")
    key = (key or "").strip()
    if not key:
        raise GenerationError("请在本机设置 NL2SQL_API_KEY、DEEPSEEK_API_KEY 或 instance/nl2sql-key.txt。")
    if not re.fullmatch(r"[!-~]+", key):
        raise GenerationError("密钥应为不含空格或换行的单行文本。")
    return key


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def plan(run, number):
    inputs = run / "inputs"
    manifest = load(run / "manifest.json")
    original = {}
    for name in ("questions.json", "schema_context.md", "prompt_v1.txt"):
        data = (inputs / name).read_bytes()
        if digest(data) != manifest["inputs_sha256"][name]:
            raise GenerationError(f"{name} 与实验快照不一致，请保留原始输入。")
        original[name] = data.decode("utf-8-sig").strip()
    questions = json.loads(original["questions.json"])
    if not isinstance(questions, list) or not 12 <= len(questions) <= 15:
        raise GenerationError("需要 12–15 道实验题。")
    prompt = original["prompt_v1.txt"]
    if number == 2:
        if not (inputs / "prompt_v2.txt").is_file():
            raise GenerationError("请分析第一轮结果后，将优化版提示词保存到 inputs/prompt_v2.txt。")
        prompt = (inputs / "prompt_v2.txt").read_text(encoding="utf-8-sig").strip()
    prompt = prompt.replace("\r\n", "\n")
    schema = original["schema_context.md"]
    if not prompt or not schema:
        raise GenerationError("提示词和数据库上下文不能为空。")
    config = {
        "round": number, "endpoint": ENDPOINT, **OPTIONS,
        "server_version": manifest["server_version"], "as_of": manifest["as_of"],
        "dataset_sha256": manifest["dataset_sha256"],
        "questions_sha256": manifest["inputs_sha256"]["questions.json"],
        "schema_sha256": manifest["inputs_sha256"]["schema_context.md"],
        "prompt_sha256": digest(prompt.encode()),
    }
    system = (f"{prompt}\n\nSQL Server 版本为 {config['server_version']}。"
              f"本实验的固定业务日期为 {config['as_of']}。\n\n{schema}")
    requests = {}
    for index, item in enumerate(questions, 1):
        qid, text = item["id"], item["question"]
        if qid != f"Q{index:02d}" or not isinstance(text, str) or not text.strip():
            raise GenerationError("题号须从 Q01 连续递增，问题不能为空。")
        # 只发题号和题干，不包含评分标准、参考解答、数据行或前一轮结果。
        requests[qid] = encode({**OPTIONS, "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"{qid}\n{text}"},
        ]})
    return config, requests


def check_first_round(run, config, requests):
    first = run / "round1"
    if not (first / "summary.json").is_file():
        raise GenerationError("请先完成首轮人工审核和评测，生成 round1/summary.json。")
    summary = load(first / "summary.json")
    if summary["round"] != 1 or summary["total"] != len(requests) or len(summary["results"]) != len(requests):
        raise GenerationError("首轮评测记录不完整，请核对后再进行第二轮。")
    original, _ = plan(run, 1)
    if load(first / "config.json") != original or not all((first / q / "response.json").is_file() for q in requests):
        raise GenerationError("首轮输入已变更或原始回复不完整，请检查本次实验目录。")
    if config["prompt_sha256"] == original["prompt_sha256"]:
        raise GenerationError("第二轮提示词与首轮一致，请结合首轮结果优化模板。")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def ask(payload, key):
    if key.encode() in payload:
        raise GenerationError("调用内容中检测到密钥，已停止发送。")
    req = Request(ENDPOINT, data=payload, headers={"Content-Type": "application/json"})
    req.add_unredirected_header("Authorization", "Bearer " + key)
    try:
        with build_opener(NoRedirect()).open(req, timeout=90) as reply:
            result = json.load(reply)
        choice = result["choices"][0]
        content = choice["message"]["content"]
        if not isinstance(content, str):
            raise ValueError()
        record = {
            "received_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "request_sha256": digest(payload), "model": result.get("model", OPTIONS["model"]),
            "response_id": result.get("id"), "usage": result.get("usage"),
            "finish_reason": choice.get("finish_reason"), "content": content,
        }
        if key.encode() in encode(record):
            raise GenerationError("响应含密钥，已停止写入。")
        return record
    except HTTPError as exc:
        # 服务端错误正文和异常字符串可能包含敏感信息。
        raise GenerationError(f"模型接口返回 HTTP {exc.code}，请检查凭据、余额或调用频率。") from None
    except (HTTPException, OSError):
        raise GenerationError("模型请求未完成，请检查网络。") from None
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise GenerationError("模型接口未返回有效的对话回复，请检查服务状态。") from None


def extract_sql(content):
    match = SQL_BLOCK.search(content) if content.count("```") == 2 else None
    if not match or not match["sql"].strip():
        return None, None
    explanation = (content[:match.start()] + content[match.end():]).strip()
    return match["sql"].encode("utf-8"), explanation


def save(path, data):
    # 独占创建，避免重跑覆盖原始证据。
    with path.open("xb") as stream:
        stream.write(data)


def generate(run, number, dry_run=False):
    config, requests = plan(run, number)
    if number == 2:
        check_first_round(run, config, requests)
    folder = run / f"round{number}"
    settings = folder / "config.json"
    if settings.exists() and load(settings) != config:
        raise GenerationError("本轮输入或模型设置已改变，请保留原始材料并另建实验目录。")
    if dry_run:
        print(f"离线预演第 {number} 轮，{len(requests)} 题，共 {sum(map(len, requests.values()))} 字节。"
              "未读取密钥、请求模型或写入结果。")
        return
    key = None
    for qid, payload in requests.items():
        item = folder / qid
        response, raw = item / "response.json", item / "raw.sql"
        if response.exists():
            record = load(response)
            if record["question_id"] != qid or record["request_sha256"] != digest(payload):
                raise GenerationError(f"{qid} 原始输入不匹配，已停止。")
            sql, _ = extract_sql(record["content"])
            if record["sql_sha256"] != (digest(sql) if sql else None):
                raise GenerationError(f"{qid} 原始回复中的 SQL 校验失败。")
            status = "沿用原始回复"
        else:
            if raw.exists():
                raise GenerationError(f"{qid} 有 SQL 但缺少原始回复，已停止。")
            key = key or read_key()
            if not settings.exists():
                folder.mkdir(parents=True, exist_ok=True)
                save(settings, encode(config))
            print(f"{qid} 正在请求模型", flush=True)
            record = ask(payload, key)
            sql, explanation = extract_sql(record["content"])
            record.update(question_id=qid, explanation=explanation, sql_sha256=digest(sql) if sql else None)
            item.mkdir(exist_ok=True)
            save(response, encode(record))
            status = "原始回复已保存"
        if raw.exists():
            if raw.read_bytes() != sql:
                raise GenerationError(f"{qid} raw.sql 与原始回复不一致，人工改动请单独保存。")
        elif sql:
            save(raw, sql)
        if not sql or record.get("finish_reason") != "stop":
            status += "，格式或结束状态异常，请人工核对"
        print(qid, status)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True, help="已准备输入与数据快照的实验目录")
    parser.add_argument("--round", type=int, choices=[1, 2], required=True)
    parser.add_argument("--dry-run", action="store_true", help="仅检查输入并组装请求，不联网或写入文件")
    args = parser.parse_args(argv)
    try:
        generate(args.run_dir, args.round, args.dry_run)
    except GenerationError as exc:
        print(exc, file=sys.stderr)
        return 1
    except (OSError, KeyError, ValueError, TypeError):
        print("请检查实验输入、原始记录文件格式和目录读写权限。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
