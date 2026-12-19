"""从本次实验留存的评测结果导出报告，不调用模型或执行 SQL。"""
import hashlib
import html
import json
import os
import re
from pathlib import Path


def _load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _text(value):
    return html.escape("NULL" if value is None else str(value))


def _md(value):
    # 查询的列名、结果和评语也可能含 Markdown 链接、HTML 或换行。
    escaped = re.sub(r"([\\`*_|\[\]~])", r"\\\1", _text(value))
    return "<br>".join(escaped.splitlines())


def _table(result):
    if result is None:
        return "没有可展示的结果集。"
    columns, rows = result["columns"], result["rows"]
    if not rows:
        return "查询返回 0 行。"
    lines = [columns, ["---"] * len(columns), *rows]
    return "\n".join("| " + " | ".join(map(_md, row)) + " |" for row in lines)


def _details(item):
    fields = ("issue", "semantic_issue", "note")
    return "。".join(dict.fromkeys(item[k].strip().rstrip("。") for k in fields if item.get(k)))


def _render(number, qid, question, item, sql):
    result = item["actual"]
    columns = "".join(f"<th>{_text(c)}</th>" for c in result["columns"])
    rows = result["rows"]
    body = "".join("<tr>" + "".join(f"<td>{_text(v)}</td>" for v in row) + "</tr>" for row in rows[:12])
    count = f"共 {len(rows)} 行" + ("，展示前 12 行" if len(rows) > 12 else "")
    verdict = "结果正确" if item["correct"] else "结果有误"
    return f"""<!doctype html><html lang="zh-CN"><meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<style>
body {{margin:40px;color:#16364a;font:18px/1.55 'Microsoft YaHei',sans-serif;overflow-wrap:anywhere}}
header {{color:#136d68;font-weight:bold}} small {{float:right;color:#526478}}
h1 {{font-size:24px}} h2 {{font-size:19px;margin-bottom:10px}}
pre {{background:#edf4f9;padding:18px;white-space:pre-wrap;font:16px/1.5 Consolas,monospace}}
table {{width:100%;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}}
td,th {{padding:8px 12px;border-bottom:1px solid #cfdae5}} th {{background:#185e63;color:white}}
tr:nth-child(even) {{background:#f3f8f8}}
</style>
<header><small>已保存的实际结果展示页，非 SSMS 截图</small>第 14 周　自然语言转 SQL　/　第 {number} 轮　/　{qid}</header>
<h1>{_text(question)}</h1><h2>模型原始 SQL</h2><pre>{_text(sql)}</pre>
<h2>SQL Server 实际结果　{count}　·　{verdict}</h2>
<table><thead><tr>{columns}</tr></thead><tbody>{body}</tbody></table>
<p>{_text(_details(item))}</p></html>"""


def _screenshots(folder, number, questions, items, previous):
    from playwright.sync_api import Error, sync_playwright

    # 优先展示退步、执行成功但结果错误、以及优化后改对的题，再选典型业务查询。
    eligible = [q for q, r in items.items() if r["actual"] is not None and (folder / q / "raw.sql").is_file()]
    changed = [q for q in eligible if previous and items[q]["correct"] != previous[q]["correct"]]
    wrong = [q for q in eligible if not items[q]["correct"]]
    order = [q for q in changed if q in wrong][:1] + [q for q in changed if q not in wrong][:1]
    order += wrong[:1] + ["Q07", "Q13", "Q15"] + eligible
    chosen = [q for q in dict.fromkeys(order) if q in eligible][:3]
    if not chosen:
        return []
    out = folder / "screenshots"
    out.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or None)
        except Error as exc:
            raise ValueError("无法启动浏览器。请安装 Chromium 或设置 PLAYWRIGHT_CHROMIUM_EXECUTABLE。") from exc
        page = browser.new_page(viewport={"width": 1160, "height": 480}, java_script_enabled=False,
                                offline=True, service_workers="block")
        page.route("**/*", lambda route: route.abort())
        for qid in chosen:
            sql = (folder / qid / "raw.sql").read_text(encoding="utf-8-sig").strip()
            page.set_content(_render(number, qid, questions[qid]["question"], items[qid], sql))
            page.screenshot(path=out / f"{qid}.png", full_page=True)
        browser.close()
    return chosen


def export(run: Path, number: int, screenshots: bool = False) -> Path:
    """生成本轮 Markdown 报告，可选在离线浏览器中展示已保存的查询结果。"""
    if number not in (1, 2):
        raise ValueError("轮次只能为 1 或 2")
    folder = run / f"round{number}"
    questions = {q["id"]: q for q in _load(run / "inputs/questions.json")}
    reference = _load(run / "reference.json")
    if not questions or any(not re.fullmatch(r"Q[0-9]{2}", q) for q in questions):
        raise ValueError("题号应为 Q01 等格式")
    summaries = [_load(run / f"round{i}/summary.json") for i in range(1, number + 1)]
    lines = [f"# 自然语言转 SQL 实验 · 第 {number} 轮", "",
             "统计仅使用模型原始查询。正确率以全部题目为分母。文字说明单独检查，修订稿的运行结果不计入成绩。", "",
             "| 轮次 | 总题数 | 可执行 | 结果正确 | 正确率 | 附文字说明 |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    previous = {}
    for i, summary in enumerate(summaries, 1):
        items = {r["id"]: r for r in summary["results"]}
        if (summary["round"] != i or items.keys() != questions.keys()
                or len(items) != len(summary["results"]) or summary["total"] != len(items)
                or any(summary[k] != sum(r[k] for r in items.values()) for k in ("executable", "correct"))):
            raise ValueError(f"第 {i} 轮题号或汇总统计与逐题记录不一致")
        for qid, item in items.items():
            for kind in ("raw", "correction"):
                source = run / f"round{i}" / qid / f"{kind}.sql"
                key = f"{kind}_sha256"
                if key in item:
                    digest = hashlib.sha256(source.read_bytes()).hexdigest() if source.is_file() else None
                    if digest != item[key]:
                        raise ValueError(f"第 {i} 轮 {qid} 的 {kind}.sql 与评测记录不一致")
        explanations = {}
        for key in items:
            source = run / f"round{i}" / key / "response.json"
            explanations[key] = (_load(source).get("explanation") or "").strip() if source.exists() else ""
        lines.append(f"| {i} | {summary['total']} | {summary['executable']} | {summary['correct']} | "
                     f"{summary['correct'] / len(items):.1%} | {sum(bool(s) for s in explanations.values())} |")
        if i < number:
            previous = items

    if previous:
        improved = [q for q in questions if not previous[q]["correct"] and items[q]["correct"]]
        worse = [q for q in questions if previous[q]["correct"] and not items[q]["correct"]]
        lines += ["", "## 两轮差异", "", "第二轮改对了 " + "、".join(improved) + "。" if improved else "第二轮没有新增正确题目。",
                  "", "首轮正确、第二轮错误的题目如下。" if worse else "没有首轮正确、第二轮错误的题目。"]
        for q in worse:
            lines.append(f"- {q}　{_md(_details(items[q]) or '未记录原因')}")

    images = _screenshots(folder, number, questions, items, previous) if screenshots else []
    for qid, question in questions.items():
        item = items[qid]
        lines += ["", f"## {qid}　{_md(question['question'])}", "",
                  f"**{'可执行' if item['executable'] else '未通过执行检查'} · "
                  f"{'结果正确' if item['correct'] else '未通过正确性检查'}**", "",
                  "核对方法　" + _md(question["expected"]), ""]
        if _details(item):
            lines += ["审核记录　" + _md(_details(item)), ""]
        lines += ["模型说明　" + _md(explanations[qid] or "未提供独立的文字说明。"), ""]
        if previous:
            original = run / "round1" / qid / "raw.sql"
            link = f"{qid}/raw.sql" if original.is_file() else "summary.json"
            lines += [f"[首轮记录](../round1/{link})　" + ("正确" if previous[qid]["correct"] else "未通过"), ""]
        for filename, title, result in [("raw.sql", "模型原始 SQL", item["actual"]),
                                        ("correction.sql", "独立修订稿", item.get("correction"))]:
            source = folder / qid / filename
            if source.is_file():
                sql = source.read_text(encoding="utf-8-sig").strip()
                fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", sql)), default=0))
                lines += [f"### [{title}]({qid}/{filename})", "", f"{fence}sql", sql, fence, ""]
            elif filename == "raw.sql":
                lines += ["未提取到独立的原始 SQL。", ""]
            else:
                lines += ["未提交修订稿。"]
                continue
            lines += ["**实际结果**", "", _table(result), ""]
            if filename == "raw.sql":
                lines += ["**参考结果**", "", _table(reference[qid]), ""]
                if qid in images:
                    lines += [f"![{qid} 已保存的实际结果展示页，非 SSMS 截图](screenshots/{qid}.png)", ""]
            elif "correction_matches" in item:
                lines.append("修订结果与参考值一致。" if item["correction_matches"] else "修订结果与参考值仍有差异。")

    path = folder / "report.md"
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"已导出第 {number} 轮报告 {path}，随附 {len(images)} 张结果截图。")
    return path
