"""第 14 周正式实验。组卷后冻结题目、参考值和各套数据的指纹，两轮使用同一判据。"""
import argparse
from contextlib import closing
from pathlib import Path

from tools.setup_database import administrative_connection
from .advanced.probe_cutoff import AFTER_CUTOFF
from .advanced.trial import ADVANCED, EXTRA, samples
from .experiment import approved_items, grade, now, require, responses
from .generate_sql import digest, encode, load, save
from .sandbox import HERE, database, fingerprint, query, reader

DEFAULT = HERE.parents[1] / "coursework/phase4/results/nl2sql-balanced"
GROUPS = (
    ("简单", ((1, "在售商品目录"), (2, "库存预警"), (3, "已完成销售单"))),
    ("中等", ((5, "供应商实际供货去重"), (6, "近七日实收"), (7, "销量前五"), (8, "分类折前销售额"))),
    ("复杂", ((3, "七日复购"), (4, "最长连续零销量"), (6, "优惠分摊与尾差"), (7, "并列搭档推荐"),
            (8, "会员消费与全体均值"), (9, "销量前 80% 分档"), (10, "相似会员推荐"), (12, "前一成交日中位数"))),
)
LABELS = {"base": "基础", "extra": "扩展", "cutoff": "截止日"}


def assemble():
    basic = {q["id"]: q for q in load(HERE / "questions.json")}
    hard = {q["id"]: q for part in sorted(ADVANCED.glob("questions_*.json")) for q in load(part)}
    questions = []
    for difficulty, group in GROUPS:
        bank, prefix = (hard, "advanced/") if difficulty == "复杂" else (basic, "")
        for index, title in group:
            key = f"Q{index:02d}"
            questions.append(dict(bank[key], id=f"Q{len(questions)+1:02d}", title=title,
                                  difficulty=difficulty, source_id=key, source=f"{prefix}reference/{key}.sql"))
    return questions


def datasets(server):
    with database(server) as (name, info):
        for label, data in samples(server, name, info):
            yield label, name, data
    # 另起一份基础数据，避免扩展数据中已有的次购掩盖漏写截止时间的问题。
    with database(server) as (name, info):
        with closing(administrative_connection(server, name)) as db:
            db.execute(AFTER_CUTOFF)
        sha, counts = fingerprint(server, name)
        yield "cutoff", name, dict(info, dataset_sha256=sha, table_counts=counts)


def applicable(questions, label, cutoff_id="Q08"):
    return [q for q in questions if label != "cutoff" or q["id"] == cutoff_id]


def initialize(run, server):
    require(not run.exists(), "请另选新的实验目录，原记录保持不变")
    questions = assemble()
    inputs = {n: (HERE / n).read_bytes() for n in ("schema_context.md", "prompt_v1.txt")}
    inputs["questions.json"] = encode(questions)
    sql = {q["id"]: (HERE / q["source"]).read_bytes() for q in questions}
    reference, snapshots = {}, {}
    with closing(datasets(server)) as data:
        for label, name, info in data:
            snapshots[label] = info
            reference[label] = {}
            with reader(server, name) as db:
                for q in applicable(questions, label):
                    key = q["id"]
                    result = query(db, sql[key].decode("utf-8-sig"))
                    require(result["columns"] == q["columns"], f"{key} 参考列异常")
                    reference[label][key] = result
            print(label, [len(r["rows"]) for r in reference[label].values()], flush=True)
    require(reference["cutoff"]["Q08"] == reference["base"]["Q08"], "截止日后新增的订单不应计入")
    manifest = dict(snapshots["base"], created_at=now(), datasets=snapshots,
                    fixture_sha256=digest((HERE / "fixture.sql").read_bytes()),
                    extra_fixture_sha256=digest(EXTRA.read_bytes()), cutoff_sha256=digest(AFTER_CUTOFF.encode()),
                    inputs_sha256={k: digest(v) for k, v in inputs.items()},
                    reference_sql_sha256={k: digest(v) for k, v in sql.items()},
                    reference_sha256=digest(encode(reference)))
    (run / "inputs").mkdir(parents=True)
    for key, content in inputs.items():
        save(run / "inputs" / key, content)
    save(run / "reference.json", encode(reference))
    save(run / "manifest.json", encode(manifest))


def combine(key, item, checks):
    problems = [f"{LABELS[k]}样例 · {r['issue']}" for k, r in checks.items() if not r["correct"]]
    return dict(id=key, raw_sha256=item["sha256"], note=item["note"], checks=checks,
                executable=all(r["executable"] for r in checks.values()), correct=not problems,
                issue=" / ".join(dict.fromkeys(problems)))


def evaluate(run, server, number, corrections=None):
    folder = run / f"round{number}"
    target = folder / ("corrections.json" if corrections else "summary.json")
    require(not target.exists(), "评测已完成，禁止覆盖原稿")
    approved = approved_items(folder, responses(run, number))
    manifest = load(run / "manifest.json")
    questions = load(run / "inputs/questions.json")
    if corrections:
        original = load(folder / "summary.json")
        failed = {r["id"] for r in original["results"] if not r["correct"]}
        require(set(corrections) <= failed and len(set(corrections)) == len(corrections),
                "复测仅接受本轮未通过的题号，每题限一次")
        questions = [q for q in questions if q["id"] in corrections]
        approved = {q["id"]: approved[q["id"]] for q in questions}
        for key, item in approved.items():
            require(item["decision"] == "approve", "未经核对的原稿不能跳过检查")
            sql = (folder / key / "correction.sql").read_bytes()
            item.update(sql=sql.decode("utf-8-sig"), sha256=digest(sql), semantic_issue="",
                        note="单独复测修订稿，不计入两轮成绩。")
    require(digest((run / "reference.json").read_bytes()) == manifest["reference_sha256"], "参考值有改动")
    reference = load(run / "reference.json")
    checks = {key: {} for key in approved}
    with closing(datasets(server)) as data:
        for label, name, info in data:
            require(info == manifest["datasets"][label], f"{label} 样例校验失败")
            for q in applicable(questions, label, manifest.get("cutoff_id", "Q08")):
                key = q["id"]
                with reader(server, name) as db:
                    result = grade(db, q, approved[key], reference[label][key])
                checks[key][label] = {k: result[k] for k in ("executable", "correct", "actual", "issue")}
                if not result["correct"]:
                    print(label, key, result["issue"], flush=True)
    results = [combine(k, v, checks[k]) for k, v in approved.items()]
    summary = dict(round=number, evaluated_at=now(), results=results, total=len(results),
                   review_sha256=digest((folder / "review.json").read_bytes()),
                   executable=sum(r["executable"] for r in results), correct=sum(r["correct"] for r in results))
    if corrections:
        summary["kind"] = "corrections"
        for result in results:
            result["correction_sha256"] = result.pop("raw_sha256")
    save(target, encode(summary))
    print(target, f"可执行 {summary['executable']}，全部适用样例通过 {summary['correct']}/{len(results)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "evaluate"])
    parser.add_argument("--run-dir", type=Path, default=DEFAULT)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    parser.add_argument("--round", type=int, choices=(1, 2))
    parser.add_argument("--reviewed-corrections", nargs="+", metavar="QID",
                        help="只复测指定且已审核的 correction.sql，不改原成绩")
    args = parser.parse_args()
    if args.action == "init":
        initialize(args.run_dir, args.server)
    elif args.round:
        evaluate(args.run_dir, args.server, args.round, args.reviewed_corrections)
    else:
        parser.error("evaluate 需要指定 --round 1 或 2")
