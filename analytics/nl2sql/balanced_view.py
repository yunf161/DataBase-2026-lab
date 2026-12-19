"""用已保存的两轮答卷与评测结果生成第 14 周离线对照页。"""
import argparse
import os
from html import escape
from pathlib import Path

from .advanced.compare import table
from .experiment import require, responses
from .generate_sql import digest, load


LEVELS = ("简单", "中等", "复杂")
SAMPLES = {"base": "基础样例", "extra": "扩展样例", "cutoff": "截止日加测"}
ROUNDS = ("第一轮", "第二轮")

STYLE = """
*{box-sizing:border-box}
body{margin:auto;max-width:1220px;padding:32px 24px;background:#f4f6f8;color:#192d40;
 font:16px/1.65 "Microsoft YaHei","PingFang SC",sans-serif;overflow-wrap:anywhere}
h1,h2,h3,p{margin:0}h1{font-size:clamp(25px,4vw,34px);letter-spacing:.02em}
h2{font-size:21px;margin:28px 0 8px}h3{font-size:16px;margin:0 0 6px}
small,footer,.hint{font-size:14px;color:#526578}small{letter-spacing:.05em}
.stats,.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.stats{grid-template-columns:1fr 1fr 1.4fr;gap:0;background:#143347;color:#fff;
 margin:18px 0 10px;border-radius:14px}
.stats div{padding:18px 24px}.stats div+div{border-left:1px solid #ffffff36}
.stats small{display:block;color:#bfe0ea}.stats strong{font-size:32px;line-height:1.6}
.stats b{color:#94efcf}.stats p{font-size:14px}
.stats .levels p{display:flex;justify-content:space-between;margin-top:5px;font-size:15px}
.filter{margin:14px 0 0;padding:0;border:0;min-width:0}
input{position:absolute;opacity:0;width:1px;height:1px}
label{display:inline-block;padding:6px 14px;border:1px solid #cad6df;border-radius:22px;
 background:#fff;color:#40566a;font-size:14px;cursor:pointer;margin:0 6px 5px 0}
input:focus-visible+label,summary:focus-visible{outline:3px solid #167ead;outline-offset:2px}
input:checked+label{background:#126a5c;border-color:#126a5c;color:white}
#errors:checked~.list>.both,#remaining:checked~.list>.passed,
#level0:checked~.list>:not(.level0),#level1:checked~.list>:not(.level1),
#level2:checked~.list>:not(.level2){display:none}
details{border:1px solid #d7e1e9;border-radius:10px;background:white;margin:10px 0}
summary{display:flex;align-items:center;gap:12px;padding:15px 18px;cursor:pointer;
 border-radius:9px;flex-wrap:wrap}summary::-webkit-details-marker{display:none}
summary:before{content:"＋";font-weight:bold;color:#276274}details[open]>summary:before{content:"−"}
summary:hover,details[open]>summary{background:#ecf3f6}summary strong{flex:1}
.id{font:600 15px Consolas,monospace;color:#365b72}
.ok,.bad{display:inline-block;border-radius:6px;padding:3px 10px;font-size:14px}
.ok{background:#ddf4ec;color:#115c49}.bad{background:#ffe7db;color:#922f12}
section{padding:16px 18px 8px}section p{margin:5px 0 10px;white-space:pre-wrap}
section details{background:#f8fafc}section summary{padding:12px 14px;font-size:15px}
.warning{color:#a13411}pre{background:#162e42;color:#e4f5ff;padding:14px;
 border-radius:8px;white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.55 Consolas,monospace;
 max-height:32rem;overflow:auto}
.scroll{overflow:auto;max-height:24rem;margin:8px 0 16px}
table{border-collapse:collapse;width:100%;white-space:nowrap;background:#fff;font-size:14px}
th,td{text-align:left;border-bottom:1px solid #dfe6ec;padding:6px 10px}
th{background:#335165;color:#fff;position:sticky;top:0}
tr.diff{background:#ffe5cd;color:#802c0d}footer{margin-top:22px}
@media(max-width:760px){
 body{padding:18px 12px}.stats{grid-template-columns:1fr 1fr}.stats div{padding:12px}
 .stats .levels{grid-column:1/-1;border-left:0;border-top:1px solid #ffffff36}
 .stats strong{font-size:26px}.pair{grid-template-columns:minmax(0,1fr);gap:6px}
 summary,section summary{gap:6px;padding:12px 10px}section{padding:10px 10px 4px}
 summary strong{flex-basis:calc(100% - 125px)}.ok,.bad,label{font-size:13px;padding:4px 8px}
 summary strong+.ok,summary strong+.bad{margin-left:22px}
}
"""


def badge(label, result):
    if result["correct"]:
        return f'<span class="ok">{label} 正确</span>'
    state = "有误" if result["executable"] else "未执行成功"
    return f'<span class="bad">{label} {state}</span>'


def comment(text):
    return f'<p class="warning">{escape(text)}</p>' if text else ""


def sample(name, expected, checks, ordered):
    chips = "".join(badge(label, check) for label, check in zip(ROUNDS, checks))
    pairs = []
    for label, check in zip(ROUNDS, checks):
        actual = check["actual"]
        count = f' · {len(actual["rows"])} 行' if actual else ""
        pairs.append(f"""<div class="pair"><div><h3>{label}实测{count}</h3>
        {comment(check.get("issue"))}{table(actual, expected, ordered)}</div>
        <div><h3>参考值 · {len(expected["rows"])} 行</h3>{table(expected, actual, ordered)}</div></div>""")
    opened = "" if all(c["correct"] for c in checks) else " open"
    return f"""<details{opened}><summary><strong>{name}</strong>{chips}</summary>
    <section>{''.join(pairs)}</section></details>"""


def correction_panels(run):
    folder = run / "round2"
    path = folder / "corrections.json"
    if not path.exists():
        return {}
    panels = {}
    for item in load(path)["results"]:
        key = item["id"]
        require(key in {f"Q{i:02d}" for i in range(1, 16)}, "非法题号")
        sql = (folder / key / "correction.sql").read_bytes()
        require(digest(sql) == item["correction_sha256"], f"{key} 修订稿与复测记录不一致")
        score = sum(c["correct"] for c in item["checks"].values())
        panels[key] = f"""<details><summary><strong>另存的修订 SQL · 不计入两轮成绩</strong>
        复测通过 {score} / {len(item['checks'])} 组</summary>
        <section><pre>{escape(sql.decode("utf-8-sig"))}</pre></section></details>"""
    return panels


def question(q, results, records, reference, correction=""):
    key = q["id"]
    level = LEVELS.index(q["difficulty"])
    state = "both" if all(r["correct"] for r in results) else "error"
    if results[1]["correct"]:
        state += " passed"
    chips, notes, code = [], [], []
    for label, result, record in zip(ROUNDS, results, records):
        if "raw_sha256" in result:
            require(result["raw_sha256"] == record["sha256"], f"{key} {label} SQL 与评测记录不一致")
        chips.append(badge(label, result))
        failures = [SAMPLES[tag] for tag, c in result["checks"].items() if not c["correct"]]
        warning = "未通过" + "、".join(failures) if failures else ""
        notes.append(f"""<div><h3>{label}执行前复核</h3><p>{escape(result['note'] or '无备注')}</p>
                     {comment(warning)}</div>""")
        explanation = record["explanation"] if record["sql"] else record["content"]
        code.append(f"""<div><h3>{label}原始 SQL</h3><pre>{escape(record['sql'] or '未提取到唯一 SQL')}</pre>
                    <h3>模型说明</h3><p>{escape(explanation or '无说明')}</p></div>""")
    samples = []
    for tag, name in SAMPLES.items():
        if key not in reference.get(tag, {}):
            continue
        checks = [result["checks"][tag] for result in results]
        samples.append(sample(name, reference[tag][key], checks, q["ordered"]))
    return f"""<details class="{state} level{level}"><summary><span class="id">{escape(key)}</span>
    <small>{escape(q['difficulty'])}</small><strong>{escape(q['title'])}</strong>{''.join(chips)}</summary>
    <section><h3>业务问题</h3><p>{escape(q['question'])}</p>
    <p class="hint">{escape(q.get('expected', ''))}</p><div class="pair">{''.join(notes)}</div>
    <details><summary><strong>两轮原始 SQL 与模型说明</strong></summary>
    <section class="pair">{''.join(code)}</section></details>{correction}{''.join(samples)}</section></details>"""


def build(run: Path) -> Path:
    questions = load(run / "inputs/questions.json")
    manifest = load(run / "manifest.json")
    require(digest((run / "reference.json").read_bytes()) == manifest["reference_sha256"], "参考值有改动")
    reference = load(run / "reference.json")
    rounds = [load(run / f"round{i}/summary.json") for i in (1, 2)]
    records = [responses(run, i) for i in (1, 2)]
    return render(run, questions, reference, rounds, records, correction_panels(run))


def render(run, questions, reference, rounds, records, corrections, notice=""):
    results = [{item["id"]: item for item in data["results"]} for data in rounds]
    ids = [q["id"] for q in questions]
    total = len(ids)
    stats, levels = [], []
    for label, data, items in zip(ROUNDS, rounds, results):
        require(set(items) == set(ids) and len(data["results"]) == data["total"] == total,
                f"{label}题号或数量不符")
        for field in ("correct", "executable"):
            require(data[field] == sum(items[k][field] for k in ids), f"{label}统计与明细不一致")
        score = int(data["correct"])
        stats.append(f"""<div><small>{label}正确题数</small><strong>{score} / {total}</strong>
        <p>正确率 {score / total:.1%}　可执行 {int(data['executable'])} 题</p></div>""")
    level_filters = []
    for index, level in enumerate(LEVELS):
        group = [q["id"] for q in questions if q["difficulty"] == level]
        level_filters.append((f"level{index}", level, len(group)))
        scores = [sum(items[k]["correct"] for k in group) for items in results]
        levels.append(f"<p>{level} <b>{scores[0]} / {len(group)}　→　{scores[1]} / {len(group)}</b></p>")
    fixed = sum(not results[0][k]["correct"] and results[1][k]["correct"] for k in ids)
    worse = sum(results[0][k]["correct"] and not results[1][k]["correct"] for k in ids)
    errors = total - int(rounds[1]["correct"])
    cards = [question(q, [r[q["id"]] for r in results], [r[q["id"]] for r in records], reference,
                      corrections.get(q["id"], ""))
             for q in questions]
    filters = [("all", "全部题目", total), ("errors", "曾答错", fixed + errors),
               ("remaining", "第二轮有误", errors), *level_filters]
    controls = "".join(f'<input type="radio" name="filter" id="{key}"{" checked" if key == "all" else ""}>'
                       f'<label for="{key}">{text} {count}</label>' for key, text, count in filters if count)
    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>第 14 周 · 两轮 SQL 逐题对照</title><style>{STYLE}</style></head><body>
    <header><small>校园小卖部　/　第 14 周　/　自然语言转 SQL</small><h1>两轮 SQL 逐题对照</h1>{'<p>' + escape(notice) + '</p>' if notice else ''}
    <div class="stats">{''.join(stats)}<div class="levels"><small>按难度看正确题数</small>
    {''.join(levels)}</div></div>
    <p>第二轮改对 <b>{fixed}</b> 题，退步 <b>{worse}</b> 题，两轮都答错 <b>{errors - worse}</b> 题。</p></header>
    <main><h2>逐题核对</h2><p class="hint">展开题目查看评测意见、原始 SQL 和各组实测结果。橙色行与另一侧不同。
    有排序要求时按位置比较，其余按行内容和重复次数比较。列别名不计分。Q08 另测截止日边界。</p>
    <fieldset class="filter" aria-label="按答题结果或难度筛选">{controls}<div class="list">{''.join(cards)}</div></fieldset>
    </main><footer>本页使用已保存的答卷和评测记录，离线查看时不会执行查询或调用模型。</footer></body></html>"""
    path = run / "comparison.html"
    path.write_text(html, encoding="utf-8")
    return path


def screenshots(path):
    """截取每道错题的两轮实测对照。遇到多套错误样例时优先展示两轮发生变化的样例。"""
    from playwright.sync_api import sync_playwright

    out = path.parent / "screenshots"
    out.mkdir(exist_ok=True)
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 1850, "height": 950}, offline=True,
                                java_script_enabled=False, service_workers="block")
        page.set_default_timeout(8000)
        wide = "body{max-width:1800px}.scroll{max-height:none}"
        page.set_content(path.read_text(encoding="utf-8").replace("</style>", wide + "</style>", 1))
        for card in page.locator(".list > details.error").all():
            key = card.locator(".id").inner_text()
            card.locator("summary").first.click()
            # 使用固定位置，收起其他样例后仍能定位原先展开的面板。
            samples = [node for node in card.locator("section > details").all()
                       if node.get_attribute("open") is not None]
            if samples:
                chosen = samples[-1] if key == "Q08" else min(
                    samples, key=lambda node: node.locator("summary .bad").count())
                for node in samples:
                    if node is not chosen:
                        node.locator("summary").first.click()
            card.screenshot(path=out / f"{key}.png")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--screenshots", action="store_true")
    args = parser.parse_args()
    comparison = build(args.run_dir)
    if args.screenshots:
        screenshots(comparison)
    print(comparison)
