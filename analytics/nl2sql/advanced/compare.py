"""从已保存的 SQL Server 结果生成离线对照页，不调用模型或数据库。"""
import argparse
from collections import Counter
from html import escape
from pathlib import Path

from .trial import ADVANCED, DEFAULT
from ..experiment import normalized, require, responses
from ..generate_sql import digest, load


STYLE = """
*{box-sizing:border-box}
body{margin:auto;max-width:1250px;padding:24px;background:#f4f6f9;color:#142b42;
 font:16px/1.65 "Microsoft YaHei",sans-serif}
h1{font-size:26px;margin:5px 0}h2{font-size:19px}h3{margin:6px 0;font-size:16px}
p{margin:8px 0 14px}small{color:#506579}
details{background:white;border:1px solid #d7e0e6;border-radius:10px;margin:12px 0}
summary{cursor:pointer;display:flex;align-items:center;gap:12px;padding:15px 18px;flex-wrap:wrap}
summary:hover{background:#edf4fb}summary:before{content:"＋";font-weight:bold}
details[open]>summary:before{content:"−"}summary strong{flex:1;min-width:160px}
section{padding:0 18px 15px}section details{background:#f7f9fc}
.ok,.bad{font-size:14px;border-radius:5px;padding:3px 9px}
.ok{color:#116355;background:#def4ef}.bad{color:#9c341b;background:#ffe9e0}
.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.scroll{overflow-x:auto}table{border-collapse:collapse;font-size:14px;width:100%;white-space:nowrap}
td,th{border-bottom:1px solid #e3e9ef;text-align:left;padding:6px 10px}
th{background:#244362;color:white}tr.diff{background:#ffeadb;color:#862d13}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.55 Consolas,monospace}
@media(max-width:800px){.pair{grid-template-columns:minmax(0,1fr)}body{padding:12px}summary{gap:6px}}
"""


def rowkey(row):
    return tuple(normalized(v) for v in row)


def table(data, baseline, ordered):
    if not data:
        return "<p>无返回结果</p>"
    others = [rowkey(r) for r in baseline["rows"]] if baseline else []
    remaining = Counter(others)
    head = "".join(f"<th>{escape(c)}</th>" for c in data["columns"])
    rows = []
    for i, row in enumerate(data["rows"]):
        key = rowkey(row)
        same = (i < len(others) and key == others[i]) if ordered else remaining[key] > 0
        remaining[key] -= 1
        cells = "".join(f"<td>{escape(str(v)) if v is not None else 'NULL'}</td>" for v in row)
        rows.append(("<tr>" if same else '<tr class="diff">') + cells + "</tr>")
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def pair(title, actual, expected, ordered):
    return (f'<h3>{title}</h3><div class="pair"><div>模型结果{table(actual, expected, ordered)}</div>'
            f'<div>参考结果{table(expected, actual, ordered)}</div></div>')


def badge(label, passed):
    return '<span class="ok">' + label + ' ✓</span>' if passed else '<span class="bad">' + label + ' 有误</span>'


def build(run):
    folder = run / "round1"
    records = responses(run, 1)
    summary = load(folder / "summary.json")
    cutoff = load(folder / "cutoff.json")
    require(cutoff["raw_sha256"] == records["Q03"]["sha256"], "日期测试 SQL 不一致")
    manifest = load(run / "manifest.json")
    require(digest((run / "reference.json").read_bytes()) == manifest["reference_sha256"], "参考结果已改动")
    ref = load(run / "reference.json")
    items = {(r["dataset"], r["id"]): r for r in summary["results"]}
    questions = load(run / "inputs/questions.json")
    titles = ["三日滚动实收", "连续成交天数", "七日复购", "连续零销量天数",
              "进销存对账", "分摊整单优惠", "并列最佳搭档", "会员累计实付",
              "覆盖八成销量的商品", "相似顾客推荐", "最高 24 小时实付", "前一成交日中位数"]
    blocks = []
    for q, title in zip(questions, titles, strict=True):
        k = q["id"]
        rec = records[k]
        ref_sql = (ADVANCED / "reference" / (k + ".sql")).read_bytes()
        require(digest(ref_sql) == manifest["reference_sql_sha256"][k], "参考 SQL 已改动")
        chips, body = [], []
        for label, name in (("base", "原样例"), ("extra", "扩展样例")):
            r = items[label, k]
            require(r["raw_sha256"] == rec["sha256"], "原 SQL 与评测记录不一致")
            chips.append(badge(name, r["correct"]))
            body.append(pair(name, r["actual"], ref[label][k], q["ordered"]))
        if k == "Q03":
            chips.append(badge("截止日加测", cutoff["correct"]))
            body.insert(0, pair("单独加测 · 截止时间后增加一笔订单", cutoff["actual"], cutoff["reference"], True))
        code = [("模型 SQL",rec["sql"]), ("参考 SQL", ref_sql.decode("utf-8-sig"))]
        comparison = "".join(f"<div><b>{name}</b><pre>{escape(sql)}</pre></div>" for name, sql in code)
        blocks.append(f"""<details{' open' if k == 'Q08' else ''}><summary><strong>{k}　{title}</strong>
        {''.join(chips)}</summary><section><p>{escape(q['question'])}</p>
        <p><b>核对要点　</b>{escape(r['note'])}</p>{''.join(body)}
        <details><summary>查看两份 SQL 及模型说明</summary><section>
        <div class="pair">{comparison}</div><p>{escape(rec['explanation'] or '')}</p>
        </section></details></section></details>""")
    html = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>复杂 SQL 逐题对照</title><style>{STYLE}</style>
    <small>校园小卖部　/　第 14 周补充实验　/　DeepSeek Flash</small>
    <h1>复杂 SQL 逐题对照</h1>
    <p>点击题目展开两套数据的实测结果。橙色行与另一侧有差异。要求排序的题目按位置比较，其余按行及重复次数比较，列别名不计分。Q03 另有一次截止日加测。</p>
    {''.join(blocks)}<small>本页只展示已存数据，离线可用。查询由 Codex 复核后在 SQL Server 临时库中执行。</small></html>"""
    (run / "comparison.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT)
    build(parser.parse_args().run_dir)
