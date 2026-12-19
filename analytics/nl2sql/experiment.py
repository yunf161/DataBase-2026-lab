"""第 14 周的实验初始化、人工审核、核对和报告。模型调用独立运行。"""
import argparse
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pyodbc

from .generate_sql import (GenerationError, digest, encode, extract_sql, load, plan, save)
from .sandbox import HERE, database, query, reader

INPUTS = ("questions.json", "schema_context.md", "prompt_v1.txt")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def initialize(run, server):
    require(not run.exists(), "实验目录已存在，请使用新目录，避免覆盖实验记录。")
    inputs = {file: (HERE / file).read_bytes() for file in INPUTS}
    questions = load(HERE / "questions.json")
    reference, sql_hashes = {}, {}
    with database(server) as (name, manifest), reader(server, name) as connection:
        for index, q in enumerate(questions, 1):
            key = q["id"]
            require(key == f"Q{index:02d}", "题号顺序异常")
            source = (HERE / "reference" / (key + ".sql")).read_bytes()
            reference[key] = query(connection, source.decode("utf-8-sig"))
            require(reference[key]["columns"] == q["columns"], f"{key} 的参考列与题库不符")
            sql_hashes[key] = digest(source)
    manifest.update(created_at=now(), inputs_sha256={k: digest(v) for k, v in inputs.items()},
                    fixture_sha256=digest((HERE / "fixture.sql").read_bytes()),
                    reference_sql_sha256=sql_hashes, reference_sha256=digest(encode(reference)))
    run.mkdir(parents=True)
    (run / "inputs").mkdir()
    for file, data in inputs.items():
        save(run / "inputs" / file, data)
    save(run / "reference.json", encode(reference))
    save(run / "manifest.json", encode(manifest))
    print(f"已保存 {len(reference)} 题参考结果，实验日期 {manifest['as_of']}，SQL Server {manifest['server_version']}。")


def responses(run, number):
    config, payloads = plan(run, number)
    folder = run / f"round{number}"
    require(load(folder / "config.json") == config, "本轮请求配置已经改变。")
    records = {}
    for qid, payload in payloads.items():
        item = folder / qid
        record = load(item / "response.json")
        require(record["question_id"] == qid and record["request_sha256"] == digest(payload),
                f"{qid} 回复与请求不一致")
        sql, explanation = extract_sql(record["content"])
        raw = item / "raw.sql"
        require((raw.read_bytes() if raw.exists() else None) == sql, f"{qid} 原始 SQL 被修改")
        sha = digest(sql) if sql else None
        require(record["sql_sha256"] == sha, f"{qid} SQL 与回复摘要不一致")
        records[qid] = {"sql": sql.decode() if sql else None, "sha256": sha,
                        "content": record["content"], "explanation": explanation or ""}
    return records


def review(run, number):
    from .review_page import render

    folder = run / f"round{number}"
    records = responses(run, number)
    questions = load(run / "inputs/questions.json")
    page = folder / "review.html"
    page.write_text(render(questions, records, number), encoding="utf-8")
    print(f"请打开 {page} 逐题审查。下载的 review.json 存放在此页面同一目录。")


def approved_items(folder, records):
    items = load(folder / "review.json")
    require(isinstance(items, list) and [r["id"] for r in items] == list(records), "需按序逐题审核，不可遗漏或重复。")
    prepared = {}
    for r in items:
        key = r["id"]
        record = records[key]
        require(r["sha256"] == record["sha256"], f"{key} 审核的 SQL 已改变，请重新审查。")
        require(r["decision"] in ("approve", "reject"), f"{key} 尚未审核")
        require(isinstance(r["note"], str) and isinstance(r["semantic_issue"], str), f"{key} 请检查审核字段")
        if r["decision"] == "approve":
            require(record["sql"] is not None, f"{key} 没有可运行的 SQL")
        else:
            require(r["note"].strip(), f"{key} 需说明拒绝原因")
        prepared[key] = {**r, "sql": record["sql"]}
    return prepared


def normalized(v):
    # JSON 金额为精确十进制字符串，允许与 10、10.0 等数值比较。保留 NULL 与文本。
    if isinstance(v, (float, int)) and not isinstance(v, bool):
        return Decimal(str(v))
    if isinstance(v, str) and re.fullmatch(r"-?(?:0|[1-9]\d*)\.\d+", v):
        return Decimal(v)
    return v


def matches(expected, actual, ordered):
    if len(actual["columns"]) != len(expected["columns"]):
        return False
    def rows(result):
        return [tuple(map(normalized, row)) for row in result["rows"]]
    a, b = rows(expected), rows(actual)
    return a == b if ordered else Counter(a) == Counter(b)


def grade(connection, q, item, expected):
    result = {"id": q["id"], "raw_sha256": item.get("sha256"),
              "executable": False, "correct": False, "issue": "",
              "note": item["note"], "semantic_issue": item["semantic_issue"].strip(),
              "actual": None, "correction": None}
    if item["decision"] == "reject":
        result["issue"] = "人工拒绝执行" if item["sql"] else "未提取到唯一 SQL"
        return result
    try:
        actual = query(connection, item["sql"])
    except ValueError as exc:
        result["issue"] = str(exc)
    except pyodbc.Error as exc:
        result["issue"] = "SQL Server 执行错误 " + str(exc)[:500]
    else:
        result["actual"], result["executable"] = actual, True
        equal = matches(expected, actual, q["ordered"])
        result["correct"] = equal and not result["semantic_issue"]
        if not result["correct"]:
            result["issue"] = result["semantic_issue"] or "结果与参考值不一致"
    return result


def evaluate(run, server, number, corrections=()):
    folder = run / f"round{number}"
    require(not (folder / "summary.json").exists(), "已保存本轮评测结果，请直接生成报告。")
    manifest = load(run / "manifest.json")
    questions = load(run / "inputs/questions.json")
    records = responses(run, number)
    approved = approved_items(folder, records)
    amendments = {}
    for key in corrections:
        require(key in records, "修订的题号不存在")
        require(approved[key]["note"].strip(), f"{key} 请在审核备注中说明修订原因")
        amendments[key] = (folder / key / "correction.sql").read_bytes()
    reference_bytes = (run / "reference.json").read_bytes()
    require(digest(reference_bytes) == manifest["reference_sha256"], "参考结果已被修改")
    reference = load(run / "reference.json")
    results = []
    with database(server) as (name, info):
        require(all(manifest[k] == value for k, value in info.items()), "数据库版本或数据快照不符，终止评测。")
        for q in questions:
            key = q["id"]
            with reader(server, name) as connection:
                result = grade(connection, q, approved[key], reference[key])
            if key in amendments:
                # 仅运行审核人指定的修订稿，修订不改变原始结果与正确率。
                with reader(server, name) as connection:
                    revised = query(connection, amendments[key].decode("utf-8-sig"))
                result.update(correction=revised, correction_sha256=digest(amendments[key]),
                              correction_matches=matches(reference[key], revised, q["ordered"]))
            results.append(result)
            print(key, result["issue"] or "结果一致")
    summary = {"round": number, "total": len(results),
               "executable": sum(r["executable"] for r in results), "correct": sum(r["correct"] for r in results),
               "evaluated_at": now(), "dataset_sha256": manifest["dataset_sha256"],
               "review_sha256": digest((folder / "review.json").read_bytes()), "results": results}
    save(folder / "summary.json", encode(summary))
    print(f"原始 SQL 共 {len(results)} 题，可执行 {summary['executable']} 题，正确 {summary['correct']} 题。")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "review", "evaluate", "report"])
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    parser.add_argument("--round", type=int, choices=(1, 2))
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--reviewed-corrections", nargs="+", default=[], metavar="QID",
                        help="额外核验指定题目中单独保存且已人工审核的 correction.sql")
    args = parser.parse_args(argv)
    if args.action != "init" and args.round is None:
        parser.error("请选择 --round 1 或 2")
    try:
        if args.action == "init":
            initialize(args.run_dir, args.server)
        elif args.action == "review":
            review(args.run_dir, args.round)
        elif args.action == "evaluate":
            evaluate(args.run_dir, args.server, args.round, args.reviewed_corrections)
        else:
            from .report import export
            export(args.run_dir, args.round, args.screenshots)
    except (OSError, ValueError, TypeError, KeyError, pyodbc.Error, GenerationError) as exc:
        print(f"实验未完成，{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
