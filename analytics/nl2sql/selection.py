"""按原始题号核对两题库的同模板答卷，导出 27 题全表和事后选取的 15 个教学案例。"""
import argparse
import json

from .balanced import DEFAULT
from .balanced_view import render, screenshots
from .experiment import approved_items, matches, require, responses
from .generate_sql import digest, encode, load, plan

RUN = DEFAULT.parent / "nl2sql-selected"
# 展示序号与原请求题号分开。保留七道状态变化、两道持续错误和六道稳定对照。
CASES = ("A01", "A02", "A03", "A05", "A06", "A07", "A08",
         "B03", "B04", "B06", "B07", "B08", "B09", "B01", "B12")
TITLES = {
    "A": ("在售商品目录", "库存预警", "已完成销售单", "商品直属分类", "供应商实际供货去重",
          "近七日实收", "销量前五", "分类折前销售额", "实付超过百元的会员", "会员订单与优惠",
          "近三十天未售商品", "高于平均销量的商品", "逐日累计实收", "各分类并列第一", "热销且低库存的商品"),
    "B": ("三日移动均值", "最长连续成交", "七日复购", "最长连续零销量", "进销存对账",
          "优惠分摊与尾差", "并列搭档推荐", "会员消费与全体均值", "销量前 80% 分档",
          "相似会员推荐", "最高连续 24 小时实付", "前一成交日中位数"),
}


def read_bank(bank, source, scores):
    manifest = load(scores / "manifest.json")
    require(digest((scores / "reference.json").read_bytes()) == manifest["reference_sha256"], "参考值已改变")
    reference = load(scores / "reference.json")
    questions = load(source / "inputs/questions.json")
    require(len(questions) == len(TITLES[bank]), "题库大小改变")
    summaries, records, systems = [], [], []
    for n in (1, 2):
        folder = source / f"round{n}"
        summary = load(scores / f"round{n}/summary.json")
        require(summary["round"] == n and digest((folder / "review.json").read_bytes()) ==
                summary["review_sha256"], "审核记录改变")
        answers = responses(source, n)
        reviews = approved_items(folder, answers)
        configs, payloads = plan(source, n)
        system = {json.loads(payload)["messages"][0]["content"] for payload in payloads.values()}
        require(len(system) == 1, "同一轮的提示不一致")
        systems.append((system.pop(), {k: configs[k] for k in ("model", "endpoint", "thinking", "max_tokens")}))
        results = {r["id"]: r for r in summary["results"]}
        require(list(results) == list(answers) and len(summary["results"]) == len(answers), "评测题号对不上")
        for q in questions:
            key = q["id"]
            item = results[key]
            checks = item["checks"]
            require(item["raw_sha256"] == answers[key]["sha256"], f"{bank} {key} 原稿已变动")
            require(set(checks) == {tag for tag, data in reference.items() if key in data}, "样例不完整")
            for label, check in checks.items():
                actual = check["actual"]
                correct = actual is not None and matches(reference[label][key], actual, q["ordered"])
                require(check["correct"] == (correct and not reviews[key]["semantic_issue"].strip()),
                        f"{bank} {key} 分数与实测不一致")
            for field in ("correct", "executable"):
                require(item[field] == all(c[field] for c in checks.values()), "样例与题目得分不符")
        summaries.append(results)
        records.append(answers)
    require(systems[0][0] != systems[1][0] and systems[0][1] == systems[1][1], "核对提示和模型设置")
    return questions, reference, summaries, records, systems, manifest["datasets"]


def outcome(pair):
    return {(True, True): "保持正确", (False, True): "改对",
            (True, False): "退步", (False, False): "两轮均错"}[tuple(x["correct"] for x in pair)]


def build(run=RUN):
    sources = {"A": run.parent / "nl2sql", "B": run / "advanced"}
    banks = {b: read_bank(b, path, run / ("core" if b == "A" else "advanced"))
             for b, path in sources.items()}
    require(banks["A"][4] == banks["B"][4], "两个题库对应轮次的模型设置或完整提示不同")
    for tag in ("base", "extra"):
        require(banks["A"][5][tag] == banks["B"][5][tag], "两库使用的数据不同")
    require(len(CASES) == len(set(CASES)) == 15, "应选择 15 个不同问题")
    rows, selected, references = [], [], {}
    results, records = [[], []], [{}, {}]
    full = [0, 0]
    for bank, (questions, _, scores, _, _, _) in banks.items():
        for q, title in zip(questions, TITLES[bank]):
            k = q["id"]
            code = bank + k[1:]
            pair = [s[k] for s in scores]
            chosen = f"Q{CASES.index(code)+1:02d}" if code in CASES else "—"
            cols = [code, chosen, title]
            prefix = "../nl2sql" if bank == "A" else "advanced"
            for i, item in enumerate(pair):
                full[i] += int(item["correct"])
                grade = "正确" if item["correct"] else "结果错" if item["executable"] else "执行失败"
                cols.append(f"[{grade}]({prefix}/round{i+1}/{k}/raw.sql)")
            rows.append("| " + " | ".join(cols + [outcome(pair)]) + " |")
    for index, code in enumerate(CASES, 1):
        bank, k = code[0], "Q" + code[1:]
        questions, refs, scores, answers, _, _ = banks[bank]
        q = next(q for q in questions if q["id"] == k)
        key = f"Q{index:02d}"
        level = "复杂" if bank == "B" else "简单" if index <= 3 else "中等"
        selected.append(dict(q, id=key, source_id=k, bank=bank, difficulty=level,
                             title=TITLES[bank][int(k[1:])-1] + f" · {code}"))
        for label, data in refs.items():
            if k in data:
                references.setdefault(label, {})[key] = data[k]
        for i in (0, 1):
            results[i].append(dict(scores[i][k], id=key))
            records[i][key] = answers[i][k]
    rounds = [dict(total=len(items), results=items, correct=sum(r["correct"] for r in items),
                   executable=sum(r["executable"] for r in items)) for items in results]
    notice = (f"本页按实测结果从 {len(rows)} 题中选取 15 个教学案例。全部候选题的正确题数为 "
              f"{full[0]} → {full[1]}。A、B 分别标明原题库和复杂题库，Q 编号仅用于展示。")
    heading = ("# 第 14 周 · 同一对提示模板下的完整结果\n\n" + notice + "\n\n"
               "A 对应[原题库](../nl2sql/inputs/questions.json)，B 对应[复杂题库](advanced/inputs/questions.json)。"
               "点击成绩可查看原始 SQL。两轮每题使用同一题干和同一样例，B03 另测截止日。"
               "选题不会改变任何原稿或得分。\n\n"
               "| 来源 | 展示编号 | 问题 | 首轮 | 优化后 | 变化 |\n| --- | --- | --- | --- | --- | --- |\n")
    (run / "pool.md").write_bytes((heading + "\n".join(rows) + "\n").encode())
    (run / "questions.json").write_bytes(encode(selected))
    print(notice, "展示组", [r["correct"] for r in rounds])
    return render(run, selected, references, rounds, records, {}, notice)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", action="store_true")
    args = parser.parse_args()
    path = build()
    if args.screenshots:
        screenshots(path)
