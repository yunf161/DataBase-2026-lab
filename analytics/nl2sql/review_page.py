"""生成可直接在浏览器离线打开的逐题审核页。模型回复仅作为文本呈现。"""
import base64
import hashlib
import json


def render(questions, records, number) -> str:
    if number not in (1, 2):
        raise ValueError("轮次应为 1 或 2。")
    items = []
    for question in questions:
        qid = question["id"]
        record = records[qid]
        items.append({
            "id": qid, "question": question["question"], "expected": question["expected"],
            "sql": record["sql"], "sha256": record["sha256"],
            "explanation": record.get("explanation"), "content": record.get("content"),
        })
    if not items:
        raise ValueError("缺少待审核问题。")
    # HTML 解析器也会识别 JSON 数据块里的脚本结束标签。先转义所有尖括号，再一次性插入。
    data = json.dumps({"round": number, "items": items}, ensure_ascii=True)
    safe = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    digest = base64.b64encode(hashlib.sha256(_SCRIPT.encode()).digest()).decode("ascii")
    return _PAGE.replace("@HASH@", digest).replace("@SCRIPT@", _SCRIPT).replace("@DATA@", safe)


_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-@HASH@'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>自然语言转 SQL · 人工复核</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f3f6f7;color:#142d3e;font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1220px;margin:auto;padding:24px}
h1,h2,h3,p,pre{margin:0}
h1{font-size:clamp(22px,3vw,29px);line-height:1.4}
h2{font-size:19px;line-height:1.65}
h3,label,summary{font-weight:650;font-size:15px}
small,.hint{font-size:13px;color:#4d6475}
button,textarea{font:inherit;border:1px solid #c4d1d9;border-radius:8px;color:inherit;background:white}
button{cursor:pointer;padding:8px 13px;font-weight:600;font-size:14px}
button:enabled:hover{border-color:#116a80;box-shadow:0 2px 5px #152c421a}
button:disabled{cursor:not-allowed;opacity:.5}
:focus-visible{outline:3px solid #2782c4;outline-offset:3px}
header,.row{display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap}
.tag{letter-spacing:1px;font-weight:700;color:#096960;font-size:13px;margin-bottom:4px}
.card{background:white;border:1px solid #dde5eb;border-radius:14px;padding:22px;min-width:0}
#progress{font-weight:650;font-variant-numeric:tabular-nums}
progress{width:100%;height:8px;accent-color:#107668}
nav{display:grid;grid-template-columns:repeat(auto-fit,minmax(62px,1fr));gap:8px;margin:18px 0}
nav button{padding:7px 2px;font-variant-numeric:tabular-nums}
nav [aria-current=step]{outline:2px solid #215f9a;outline-offset:2px}
.layout{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(325px,1fr);gap:16px;align-items:start}
.approved,#approve[aria-pressed=true]{background:#def4ed;color:#075849;border-color:#6bb39f}
.rejected,#reject[aria-pressed=true]{background:#ffebe9;color:#942f26;border-color:#dc8b85}
#approve{color:#086458}#reject,.warning{color:#a1382b}
#download{color:white;background:#0b6259;border-color:#0b6259}
.check{background:#edf6f5;border-left:3px solid #2b8275;padding:10px 14px;margin:14px 0 18px;border-radius:0 6px 6px 0}
.check h3{color:#175d55;font-size:13px}
.plain{white-space:pre-wrap;overflow-wrap:anywhere;unicode-bidi:plaintext}
pre{background:#132b3b;color:#ebf2f6;border-radius:9px;padding:15px;margin:8px 0 14px;
    font:14px/1.65 ui-monospace,Consolas,monospace;tab-size:4;overflow:auto;max-height:52vh;white-space:pre-wrap;overflow-wrap:anywhere}
.kw{color:#7fe2fd;font-weight:bold}.literal{color:#ffa}.comment{color:#b0c7c1}
details{margin-top:12px}summary{cursor:pointer}
label{display:block;margin:14px 0 5px}
textarea{resize:vertical;padding:9px 11px;width:100%;display:block;line-height:1.5;font-size:14px}
.choices{display:flex;gap:10px;margin:16px 0 7px}
.choices button{flex:1}
#decision{font-weight:600;font-size:14px}
footer{margin-top:18px;padding-top:16px;border-top:1px solid #dde5eb}
@media(max-width:800px){.layout{grid-template-columns:1fr}main{padding:14px}.card{padding:16px}
nav{grid-template-columns:repeat(5,1fr)}header>div:last-child{width:100%}}
</style>
</head>
<body>
<main>
  <header>
    <div><div class="tag" id="round"></div><h1>自然语言转 SQL · 人工复核</h1></div>
    <div><div id="progress" aria-live="polite"></div><progress id="bar" value="0" aria-label="审核进度"></progress></div>
  </header>
  <nav id="nav" aria-label="题号导航"></nav>
  <div class="layout">
    <article class="card">
      <div class="tag" id="qid"></div>
      <h2 id="question" class="plain"></h2>
      <div class="check"><h3>核对方法</h3><p id="expected" class="plain"></p></div>
      <div class="row"><h3>待审 SQL</h3><small>模型原文 · 只读</small></div>
      <pre id="sql" dir="ltr"></pre>
      <h3>模型说明</h3>
      <p class="plain" id="explanation"></p>
      <details id="raw"><summary>模型完整回复</summary><pre id="content" class="plain"></pre></details>
    </article>
    <aside class="card">
      <h2>执行前检查</h2>
      <p class="hint">逐项检查表与列、关联条件、日期范围和汇总方式。只允许单条安全的只读查询。遇到写入、越权或无法确认的内容，请拒绝执行。</p>
      <label for="note">检查备注 <small>拒绝时请填写原因</small></label>
      <textarea id="note" rows="3" placeholder="记录人工检查结论或拒绝原因"></textarea>
      <label for="semantic_issue">业务逻辑问题 <small>可选</small></label>
      <textarea id="semantic_issue" rows="2" placeholder="例如，按明细行数统计销量"></textarea>
      <div class="choices">
        <button id="approve" aria-pressed="false">确认执行</button>
        <button id="reject" aria-pressed="false">拒绝执行</button>
      </div>
      <p id="decision" role="status"></p>
      <p class="hint">本页仅记录决定，不连接数据库，也不执行 SQL。可随时返回修改。</p>
      <footer class="row"><button id="prev">上一题</button><button id="next">下一题</button></footer>
    </aside>
  </div>
  <footer class="row">
    <div><strong id="instruction"></strong><p class="hint">所有题目审核完成后可下载。刷新或关闭页面会丢失未下载的记录。</p></div>
    <button disabled id="download">下载 review.json</button>
  </footer>
</main>
<script type="application/json" id="data">@DATA@</script>
<script>@SCRIPT@</script>
</body>
</html>
"""


_SCRIPT = r"""'use strict';
const $ = id => document.getElementById(id);
const {round,items} = JSON.parse($('data').textContent);
const reviews = items.map(({id,sha256}) => ({id,sha256,decision:'',note:'',semantic_issue:''}));
let current = 0;
$('round').textContent = '校园小卖部 / 第 14 周 / 第 ' + round + ' 轮';
$('instruction').textContent = '请将 review.json 保存到本次实验的 round' + round + ' 目录。';
$('bar').max = items.length;
const nav = items.map((item,i) => {
  const button = document.createElement('button');
  button.setAttribute('aria-label',item.id);
  button.onclick = () => show(i);
  $('nav').append(button);
  return button;
});

// 仅给原文添加样式，不把模型文本解析为 HTML。
function highlight(sql) {
  const tokens = /--[^\r\n]*|\/\*[\s\S]*?\*\/|N?'(?:''|[^'])*'|\[[^\]]*\]|\b(?:select|distinct|as|top|from|inner|outer|left|right|cross|join|on|where|group|by|having|order|asc|desc|sum|avg|count|max|min|over|partition|rank|row_number|dense_rank|with|and|or|not|in|between|is|null|exists|case|when|then|else|end|cast|convert|dateadd|coalesce|union|all)\b/gi;
  const box = $('sql');
  box.replaceChildren();
  let start = 0;
  for (const match of sql.matchAll(tokens)) {
    const text = match[0], span = document.createElement('span');
    span.className = /^[-/]/.test(text) ? 'comment' : /^[Nn]?['\[]/.test(text) ? 'literal' : 'kw';
    span.textContent = text;
    box.append(sql.slice(start,match.index),span);
    start = match.index + text.length;
  }
  box.append(sql.slice(start));
  box.scrollTop = 0;
}

function available(i) {
  return Boolean(items[i].sql?.trim() && items[i].sha256);
}
function complete(r,i) {
  return (r.decision==='approve' && available(i)) || (r.decision==='reject' && !!r.note.trim());
}
function update() {
  const r = reviews[current], missingReason = r.decision==='reject' && !r.note.trim();
  $('approve').setAttribute('aria-pressed',r.decision==='approve');
  $('reject').setAttribute('aria-pressed',r.decision==='reject');
  $('note').required = r.decision==='reject';
  $('note').setAttribute('aria-invalid',missingReason);
  $('decision').className = missingReason || r.decision==='reject' ? 'warning' : '';
  $('decision').textContent = missingReason ? '请在检查备注中填写拒绝原因。' :
    r.decision==='approve' ? '已确认执行' : r.decision==='reject' ? '已拒绝执行' :
    available(current) ? '待复核' : '缺少 SQL 或校验值，只能拒绝执行。';
  let approved = 0, rejected = 0;
  reviews.forEach((row,i) => {
    const done = complete(row,i), yes = done && row.decision==='approve';
    const button = nav[i];
    button.className = !done ? '' : yes ? 'approved' : 'rejected';
    button.textContent = row.id + (!done ? '' : yes ? ' ✓' : ' ×');
    button.title = !done ? '待复核' : yes ? '已确认执行' : '已拒绝执行';
    button.setAttribute('aria-current',i===current ? 'step' : 'false');
    if (yes) approved++;
    else if (done) rejected++;
  });
  const n = approved + rejected;
  $('progress').textContent = '已复核 ' + n + ' / ' + items.length + '　确认 ' + approved + '　拒绝 ' + rejected;
  $('bar').value = n;
  $('download').disabled = n!==items.length;
}
function show(i) {
  current = i;
  const item = items[i];
  $('qid').textContent = item.id;
  for (const key of ['question','expected','explanation','content']) {
    $(key).textContent = item[key] || '未提供';
  }
  $('raw').open = !available(i);
  highlight(item.sql || '未提取到 SQL，请核对模型完整回复。');
  $('approve').disabled = !available(i);
  $('prev').disabled = i===0;
  $('next').disabled = i===items.length-1;
  $('note').value = reviews[i].note;
  $('semantic_issue').value = reviews[i].semantic_issue;
  update();
  window.scrollTo(0,0);
}
for (const key of ['note','semantic_issue']) {
  $(key).oninput = () => {
    reviews[current][key] = $(key).value;
    update();
  };
}
$('prev').onclick = () => show(current-1);
$('next').onclick = () => show(current+1);
$('approve').onclick = () => {
  if (available(current)) reviews[current].decision = 'approve';
  update();
};
$('reject').onclick = () => {
  reviews[current].decision = 'reject';
  update();
  if (!reviews[current].note.trim()) $('note').focus();
};
$('download').onclick = () => {
  if (!reviews.every(complete)) return;
  const blob = new Blob([JSON.stringify(reviews,null,2)+'\n'],{type:'application/json;charset=utf-8'});
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = 'review.json';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href),1000);
};
show(0);"""
