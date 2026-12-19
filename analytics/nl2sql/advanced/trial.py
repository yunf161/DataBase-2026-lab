"""同一批 DeepSeek 查询各执行两次。基础样例与扩展样例都使用独立参考 SQL。"""
import argparse
from contextlib import closing
from pathlib import Path

from tools.setup_database import administrative_connection, run_script
from ..experiment import approved_items, grade, now, require, responses
from ..generate_sql import digest, encode, load, save
from ..sandbox import HERE, database, fingerprint, query, reader

ADVANCED = Path(__file__).resolve().parent
EXTRA = ADVANCED / "extra_fixture.sql"
DEFAULT = HERE.parents[1] / "coursework/phase4/results/nl2sql-advanced"


def samples(server, name, info):
    yield "base", info
    with closing(administrative_connection(server, name)) as admin:
        run_script(admin, EXTRA)
    sha, counts = fingerprint(server, name)
    yield "extra", dict(info, dataset_sha256=sha, table_counts=counts)


def initialize(run, server):
    require(not run.exists(), "请另选新的实验目录，原记录保持不变")
    questions = [q for part in sorted(ADVANCED.glob("questions_*.json")) for q in load(part)]
    require([q["id"] for q in questions] == [f"Q{i:02d}" for i in range(1, 13)], "题号或数量异常")
    inputs = {n: (HERE / n).read_bytes() for n in ("schema_context.md", "prompt_v1.txt")}
    inputs["questions.json"] = encode(questions)
    sql = {q["id"]: (ADVANCED / "reference" / (q["id"] + ".sql")).read_bytes() for q in questions}
    reference, snapshots = {}, {}
    with database(server) as (name, info):
        for label, data in samples(server, name, info):
            snapshots[label] = data
            with reader(server, name) as db:
                reference[label] = {}
                for question in questions:
                    key = question["id"]
                    print(label, key, flush=True)
                    result = query(db, sql[key].decode("utf-8-sig"))
                    require(result["columns"] == question["columns"], f"{key} 参考列异常")
                    reference[label][key] = result
    manifest = dict(info, created_at=now(), datasets=snapshots,
                    fixture_sha256=digest((HERE / "fixture.sql").read_bytes()),
                    extra_fixture_sha256=digest(EXTRA.read_bytes()),
                    inputs_sha256={k: digest(v) for k, v in inputs.items()},
                    reference_sql_sha256={k: digest(v) for k, v in sql.items()},
                    reference_sha256=digest(encode(reference)))
    (run / "inputs").mkdir(parents=True)
    for key, content in inputs.items():
        save(run / "inputs" / key, content)
    save(run / "reference.json", encode(reference))
    save(run / "manifest.json", encode(manifest))


def evaluate(run, server):
    folder = run / "round1"
    require(not (folder / "summary.json").exists(), "评测已完成，禁止覆盖原稿")
    records = responses(run, 1)
    approved = approved_items(folder, records)
    manifest = load(run / "manifest.json")
    questions = load(run / "inputs/questions.json")
    require(digest((run / "reference.json").read_bytes()) == manifest["reference_sha256"], "参考值有改动")
    reference = load(run / "reference.json")
    results = []
    with database(server) as (name, info):
        for label, data in samples(server, name, info):
            require(data == manifest["datasets"][label], f"{label} 样例校验失败")
            for q in questions:
                key = q["id"]
                with reader(server, name) as db:
                    result = grade(db, q, approved[key], reference[label][key])
                results.append(dict(result, dataset=label))
                print(label, key, result["issue"] or "结果一致")
    both = [q for q in approved if all(r["correct"] for r in results if r["id"] == q)]
    summary = {"evaluated_at": now(), "results": results, "passed_both": both,
               "review_sha256": digest((folder / "review.json").read_bytes()),
               "datasets": manifest["datasets"]}
    save(folder / "summary.json", encode(summary))
    print(f"两套数据均通过 {len(both)}/{len(approved)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "evaluate"])
    parser.add_argument("--run-dir", type=Path, default=DEFAULT)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    args = parser.parse_args()
    (initialize if args.action == "init" else evaluate)(args.run_dir, args.server)
