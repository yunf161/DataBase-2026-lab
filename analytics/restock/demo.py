"""从课程存档生成第四阶段的离线课堂演示。运行 python -m analytics.restock.demo。"""

import csv
import json
from decimal import Decimal
from html import escape
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[2] / "coursework/phase4/results"


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sql_examples(root):
    selected = root / "nl2sql-selected"
    questions = load(selected / "questions.json")
    scores = {}
    for bank, name in [("A", "core"), ("B", "advanced")]:
        for n in (1, 2):
            result = load(selected / name / f"round{n}/summary.json")
            scores[bank, n] = {row["id"]: row for row in result["results"]}

    def pair(q):
        return [scores[q["bank"], n][q["source_id"]] for n in (1, 2)]

    full = sum(len(scores[bank, 1]) for bank in ("A", "B"))
    totals = [
        sum(row["correct"] for (b, k), part in scores.items() if n == k for row in part.values())
        for n in (1, 2)
    ]
    chosen = [sum(pair(q)[i]["correct"] for q in questions) for i in (0, 1)]
    cases = []
    for key, target, note in [
        (
            "Q07",
            "各分类折前销售额合计",
            "首轮先连接明细，再用左连接限制订单状态，草稿和取消单的金额仍会计入。第二轮先筛选已完成订单，再按分类汇总，保留无成交的分类。",
        ),
        (
            "Q14",
            "12 月 13 日的三日均值",
            "第二轮先截取展示日期，再计算窗口，导致 13 日漏计 12 日的 10 元。应当先在完整日历中计算三日均值，最后截取展示范围。",
        ),
    ]:
        q = next(q for q in questions if q["id"] == key)
        source = root / "nl2sql" if q["bank"] == "A" else selected / "advanced"
        answers = []
        code = []
        for n, row in enumerate(pair(q), 1):
            values = row["checks"]["base"]["actual"]["rows"]
            value = sum(Decimal(entry[2]) for entry in values) if key == "Q07" else Decimal(values[0][2])
            label = "首轮" if n == 1 else "第二轮"
            status = "正确" if row["correct"] else "错误"
            answers.append(
                f'<span class="{"" if row["correct"] else "warn"}">{label} · {status}<strong>¥{value:.2f}</strong></span>'
            )
            sql = (source / f"round{n}" / q["source_id"] / "raw.sql").read_text(encoding="utf-8-sig")
            code.append(f"<h4>{label}</h4><pre>{escape(sql)}</pre>")
        cases.append(f"""<article>
          <h3>{key}　{escape(q["title"])}</h3><p>{escape(q["question"])}</p>
          <small>基础样例 · {target}</small><div class="answer">{"".join(answers)}</div>
          <p>{note}</p><details><summary>查看两轮原始 SQL</summary>{"".join(code)}</details></article>""")
    return f"""<h2>改写提示后，哪些查询受益？</h2>
        <p>首轮限定 SQL Server 只读语法。第二轮增加筛选顺序、统计单位、日期边界与并列处理的自检要求。</p>
        <div class="strip"><b>全部 {full} 题答对 {totals[0]} → {totals[1]} 题</b>
        <span>按结果选出的 {len(questions)} 个案例答对 {chosen[0]} → {chosen[1]} 题，增幅受选题影响。</span></div>
        <div class="grid">{"".join(cases)}</div>
        <p class="note">同一题干和样例，两轮均使用 DeepSeek Flash。统计来自存档的自动执行与 Codex 复核，组员仍需人工核对。</p>"""


def forecast(root):
    quality = load(root / "week15/quality.json")
    metrics = records(root / "week16/metrics.csv")
    total = next(r for r in metrics if r["SKU"] == "ALL")
    products = {row["SKU"]: row["ProductName"] for row in records(root / "week15/products.csv")}
    rows = []
    peak = max(float(row[key]) for row in metrics for key in ("MAE", "BaselineMAE"))
    for row in metrics:
        name = products.get(row["SKU"], "整体")
        model = float(row["MAE"])
        base = float(row["BaselineMAE"])
        rows.append(f"""<tr><th>{escape(name)}</th><td>{base:.4f}</td>
        <td class="bars"><i style="width:{100 * base / peak:.2f}%"></i>
        <i style="width:{100 * model / peak:.2f}%"></i></td>
        <td class="{"warn" if model > base else ""}">{model:.4f}</td></tr>""")
    return f"""<h2>从已完成的订单预测次日销量</h2>
       <p>{escape(quality["first_day"])} 至 {escape(quality["last_day"])} · 校园小卖部合成订单 · 共售出 {quality["sold_units"]:,} 件</p>
       <div class="grid"><article><h3>从交易到训练样本</h3>
       <ol><li><b>汇总已完成的 {quality["orders"]["COMPLETED"]:,} 张订单</b>
       <p>去掉草稿和取消单，按商品和日期汇总明细件数。</p></li>
       <li><b>补齐 {quality["zero_sales_rows"]} 个零销量记录</b>
       <p>{quality["products"]} 种商品 × {quality["days"]} 天，共 {quality["rows"]["dataset"]} 个样本。按日期切分，前 {quality["rows"]["train"]} 行训练，后 {quality["rows"]["test"]} 行测试。</p></li>
       <li><b>每种商品单独拟合线性回归</b>
       <p>唯一特征是日期类型，节日取 0、普通周末取 1、工作日取 2。评估后用全部 {quality["days"]} 天重新训练，预测下一天。</p></li></ol>
       </article><article><h3>平均绝对误差 · 件</h3>
       <p>按商品用训练期日均销量作基线。误差越小，预测越接近实际销量。</p>
       <table><thead><tr><th>商品</th><th>基线</th><th></th><th>回归</th></tr></thead>
       <tbody>{"".join(rows)}</tbody></table>
       <p>整体误差从 {float(total["BaselineMAE"]):.4f} 降至 {float(total["MAE"]):.4f} 件。纸巾的误差略有上升。测试期没有节假日，尚不能判断节日预测效果。</p></article></div>"""


def inventory(root):
    feedback = records(root / "week17/feedback.csv")
    receipts = records(root / "week17/receipts.csv")
    ledger = {row["SKU"]: row for row in receipts}
    run = feedback[0]
    total = sum(int(row["ActualQty"]) for row in feedback)
    cost = sum(Decimal(row["LineAmount"]) for row in receipts)
    peak = max(int(row["StockAfter"]) for row in feedback)
    choices, panels = [], []
    for index, row in enumerate(feedback):
        sku, name = escape(row["SKU"]), escape(row["ProductName"])
        before, after, actual, demand, safety, suggested = (
            int(row[key])
            for key in (
                "StockBefore",
                "StockAfter",
                "ActualQty",
                "ForecastQty",
                "SafetyStock",
                "SuggestedQty",
            )
        )
        if actual != suggested or before + actual != after or (actual > 0) != (row["SKU"] in ledger):
            raise ValueError(f"{sku} 的库存反馈与建议或流水不符")
        choices.append(f"""<button class="sku" aria-pressed="{str(index == 0).lower()}" aria-controls="item{index}">
           <b>{name}</b><span>{before}</span>
           <span class="track"><i style="width:{100 * before / peak:.2f}%"></i><i style="width:{100 * actual / peak:.2f}%"></i></span>
           <b>{after}</b><span>{f"+{actual}" if actual else "跳过"}</span></button>""")
        evidence = "<p>没有生成采购明细和库存流水。</p>"
        if actual:
            bill = ledger[row["SKU"]]
            if (
                int(bill["BeforeQuantity"]),
                int(bill["AfterQuantity"]),
                int(bill["Quantity"]),
                int(bill["ChangeQuantity"]),
            ) != (before, after, actual, actual):
                raise ValueError(f"{sku} 的出入库数量不符")
            evidence = f"""<p>采购单 {escape(bill["PurchaseNo"])}<br>
            {actual} 件 × ¥{Decimal(bill["UnitCost"]):.2f} ＝ ¥{Decimal(bill["LineAmount"]):.2f}</p>
            <p>库存流水　{before} ＋ {actual} ＝ {after} 件</p>"""
        panels.append(f"""<article id="item{index}" {"" if not index else "hidden"}>
           <small>{sku}　·　{escape(row["Status"])}</small><h3>{name}</h3>
           <p>预测销量 {Decimal(row["PredictedUnits"]):.4f} 件，向上取整为 {demand} 件。安全库存为 {safety} 件。</p>
           <div class="formula">建议补货 = max(0, {demand} + {safety} − {before})<strong>{suggested} 件</strong></div>
           <p>{escape(row["Reason"])}。实际入库 {actual} 件。</p>{evidence}</article>""")
    return f"""<h2>哪些商品需要补货？</h2>
       <p>业务日 {escape(run["BusinessDate"])} · 预测批次 {escape(run["RunID"])} · 按商品选择查看补货计算与入库流水。</p>
       <div class="strip"><b>入库 {len(receipts)} 种，共 {total} 件</b><b>采购金额 ¥{cost:.2f}</b>
       <span>库存充足，跳过 {len(feedback) - len(receipts)} 种</span></div>
       <div class="grid"><article><h3>库存变化 · 件</h3>
       <div class="labels"><span>商品</span><span>原有</span><span></span><span>现有</span><span>入库</span></div>
       {"".join(choices)}<p class="note">灰蓝色表示原库存，绿色表示实际入库量。</p></article>
       <div aria-live="polite">{"".join(panels)}</div></div>
       <p class="note">仅在独立实验库入库。选择匹配业务日、版本和商品范围的最近成功批次，锁定库存并校验快照。同日重试复用原结果，入库失败时回滚。</p>"""


PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>校园小卖部 · 从 SQL 到预测补货</title>
<style>
:root{--ink:#173449;--green:#06765d;--line:#dbe3e6;--gray:#97acbb}
*{box-sizing:border-box}
body{margin:0;background:#f3f6f7;color:var(--ink);font:16px/1.55 "Segoe UI","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
header{background:var(--ink);color:white}
nav,main{width:min(1160px,94%);margin:auto}
nav,.strip{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
h1{font-size:20px;margin:0 auto 0 0}h1 span{font-size:14px;font-weight:400;color:#b4c9d8}
button{font:inherit;cursor:pointer;border:0;color:inherit;background:none}
button:focus-visible,summary:focus-visible{outline:3px solid #d88019;outline-offset:-3px}
nav button{padding:20px 10px;border-bottom:4px solid transparent;color:#c9d9e4}
nav button[aria-pressed=true]{color:white;border-color:#5ce1b5;font-weight:700}
h2{font-size:clamp(24px,3vw,36px);line-height:1.25;margin:28px 0 8px}
h3{font-size:21px;margin:2px 0 10px}
p{margin:8px 0 14px;color:#415c6d}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin-top:18px}
article,.strip{padding:22px 26px;background:white;border:1px solid var(--line);border-radius:14px}
.strip,.formula{background:#def2e9;color:#0a5e4d;padding:14px 22px;border:0;border-radius:12px}
.strip b{font-size:19px}.strip span{margin-left:auto}
.answer{display:flex;gap:12px;color:var(--green)}
.answer span{flex:1;background:#f3f6f7;border-radius:8px;padding:10px 16px;margin:8px 0}
strong{font-size:28px;display:block;line-height:1.4} .warn{color:#a14020}
small,.note,.labels{font-size:14px;color:#516b7b}.note{margin:16px 0}
details{border-top:1px solid var(--line);padding-top:12px}summary{color:var(--green);cursor:pointer;font-weight:600}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf2f4;padding:12px;font-size:14px}
ol{padding-left:24px}li::marker{color:var(--green);font-weight:700}li{padding:6px}
table{width:100%;border-collapse:collapse;text-align:right}
td,th{border-bottom:1px solid var(--line);padding:6px 0}
th:first-child{text-align:left;font-weight:500}td:last-child:not(.warn),th:last-child{color:var(--green)}
tbody tr:last-child{font-weight:700}.bars{width:37%;padding:0 12px}
.bars i,.track i{display:block;background:var(--gray);height:7px;margin:2px 0}
.bars i+i,.track i+i{background:var(--green)}
.sku,.labels{width:100%;align-items:center;text-align:right;display:grid;grid-template-columns:6em 2em 1fr 2em 2.5em;gap:8px;padding:11px 10px}
.sku{border-radius:8px;margin-top:3px}.sku:hover{background:#f3f6f7}
.sku[aria-pressed=true]{background:#def2e9;box-shadow:inset 4px 0 var(--green)}
.sku b:first-child,.labels span:first-child{text-align:left}.sku span:last-child{color:var(--green)}
.track{display:flex}.track i{height:14px}
@media(max-width:820px){
 .grid{grid-template-columns:minmax(0,1fr);gap:12px}nav{justify-content:space-between;gap:4px}
 h1{width:100%;padding-top:14px}nav button{padding:12px 4px;font-size:14px}
 article,.strip{padding:16px}.strip{gap:4px 16px}.strip span{margin:0;width:100%}
 .sku,.labels{padding:10px 6px;gap:4px;font-size:14px}
 table{font-size:14px}.bars{width:25%;padding:0 6px}
}
@media(max-width:370px){
 .answer span{padding:8px}strong{font-size:23px}
 nav button{padding:10px 2px;font-size:13px}
}
@media(min-width:821px) and (max-height:800px){
 h2{margin-top:16px}article{padding:16px 20px}.sku{padding-block:9px}.note{margin-top:8px}
}
@media print{
 section[hidden],article[hidden]{display:block}nav button{display:none}
 section{break-before:page}main section:first-child{break-before:auto}article{break-inside:avoid}
}
</style></head><body><header><nav aria-label="演示章节">
<h1>校园小卖部　<span>数据库课程设计 · 第四阶段</span></h1>
<button aria-controls="sql" aria-pressed="true">01　提示优化</button>
<button aria-controls="model" aria-pressed="false">02　销量预测</button>
<button aria-controls="stock" aria-pressed="false">03　补货入库</button></nav></header>
<main>__SECTIONS__</main>
<script>
for (const group of ["nav button",".sku"]) {
  const buttons = document.querySelectorAll(group);
  for (const button of buttons) {
    button.addEventListener("click", () => {
      for (const item of buttons) {
        item.setAttribute("aria-pressed", String(item === button));
        document.getElementById(item.getAttribute("aria-controls")).hidden = item !== button;
      }
    });
  }
}
</script></body></html>
"""


def render(root=RESULTS):
    body = (
        f'<section id="sql">{sql_examples(root)}</section>'
        f'<section id="model" hidden>{forecast(root)}</section>'
        f'<section id="stock" hidden>{inventory(root)}</section>'
    )
    return PAGE.replace("__SECTIONS__", body)


if __name__ == "__main__":
    output = RESULTS / "week17/demo.html"
    output.write_text(render(), encoding="utf-8", newline="\n")
    print(output)
