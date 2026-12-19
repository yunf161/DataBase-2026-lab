# 第四阶段 · 数据库数据调用与分析

[学生任务分工](report/小组分工.md) · [课程索引](../README.md)

## 第 16 周 · 次日销量预测与补货建议

[模型说明与复现](report/week16.md) · [测试集实际值与预测](results/week16/test_predictions.csv) · [误差指标](results/week16/metrics.csv) · [次日结果](results/week16/prediction_result.csv) · [运行记录](results/week16/run_history.csv) · [AI 使用记录](ai_log/week16.md)

[训练程序](../../analytics/forecast/train_predict.py)读取第 15 周独立库，分别对 6 个商品训练一元线性回归。测试集共 108 个商品日，平均绝对误差为 1.9531 件。2026 年 12 月 20 日建议补货 4 种商品共 28 件。批次与建议已写回，未执行补货。[查询脚本](../../analytics/forecast/check_prediction.sql)可核对结果和库存计算。

## 第 15 周 · 校园小卖部销量数据集

[数据说明与复现步骤](report/week15.md) · [完整数据](results/week15/dataset.csv) · [训练集](results/week15/train.csv) · [测试集](results/week15/test.csv) · [质量记录](results/week15/quality.json) · [AI 使用记录](ai_log/week15.md)

6 种商品连续 90 天，每天每种商品一行，无成交补 0。使用[生成程序](../../analytics/sales/build.py)和[日销量 SQL](../../analytics/sales/feature_dataset.sql)从合成订单汇总，按前 72 天、后 18 天划分。第 16 周可直接读取独立实验库的 `analytics.DailySales`。

## 第 14 周 · 自然语言转 SQL

[选题与错误分析](report/week14-selection.md) · [15 题逐题对照](results/nl2sql-selected/comparison.html) · [全部 27 题](results/nl2sql-selected/pool.md) · [AI 使用记录](ai_log/week14.md) · [课程索引](../README.md)

## 课堂展示 · 3 道简单题、4 道中等题、8 道复杂题

使用同一对[初版](results/nl2sql/inputs/prompt_v1.txt)和[优化版](results/nl2sql/inputs/prompt_v2.txt)模板比较 27 道候选题，整体正确数从 20 题增至 23 题。按实测结果选取[15 道教学案例](results/nl2sql-selected/questions.json)，保留全部 5 道改对和 2 道退步的题，展示组从 8/15 提高到 11/15。Q07 说明先过滤再汇总的作用，Q10 和 Q14 展示改错的原因。

先在浏览器打开[离线对照页](results/nl2sql-selected/comparison.html)。[选题程序](../../analytics/nl2sql/selection.py)按原题库和题号配对，在项目根目录运行 `python -m analytics.nl2sql.selection` 即可重新生成，无需密钥和数据库。组员可分别打开 A 题库[首轮](results/nl2sql/round1/review.html)和[第二轮](results/nl2sql/round2/review.html)、B 题库[首轮](results/nl2sql-advanced/round1/review.html)和[第二轮](results/nl2sql-selected/advanced/round2/review.html)进行人工核对。具体来源见[全表](results/nl2sql-selected/pool.md)。

## 独立组卷实验 · 另一版优化提示

[实验报告](report/week14-balanced.md) · [对应的逐题对照页](results/nl2sql-balanced/comparison.html)

以下说明和命令对应先固定题目的独立实验。两轮分别答对 11 题、9 题。Q10 和 Q11 由对变错。另存的 6 道错题修订稿均复测通过，单独列示。该实验与上方的展示组采用不同的优化模板和答卷，成绩分别保留。

## 查看材料

下载仓库后在浏览器打开[逐题对照页](results/nl2sql-balanced/comparison.html)，即可按难度或答错情况筛选。展开题目能看到原始 SQL、模型解释、各组实际结果和参考结果。查看已保存材料无需密钥或数据库。

| 材料 | 位置 |
| --- | --- |
| 题库与输入 | [题干、题源与核对方法](results/nl2sql-balanced/inputs/questions.json) · [数据库上下文](results/nl2sql-balanced/inputs/schema_context.md) · [初版提示](results/nl2sql-balanced/inputs/prompt_v1.txt) · [调整后提示](results/nl2sql-balanced/inputs/prompt_v2.txt) |
| 调用与执行 | [模型调用](../../analytics/nl2sql/generate_sql.py) · [组卷和评分](../../analytics/nl2sql/balanced.py) · [数据库隔离与只读检查](../../analytics/nl2sql/sandbox.py) · [离线对照页生成](../../analytics/nl2sql/balanced_view.py) |
| 参考依据 | [基础与中等题参考 SQL](../../analytics/nl2sql/reference/) · [复杂题参考 SQL](../../analytics/nl2sql/advanced/reference/) · [31 组参考结果](results/nl2sql-balanced/reference.json) · [快照清单](results/nl2sql-balanced/manifest.json) |
| 原始答卷 | [第一轮](results/nl2sql-balanced/round1/) · [第二轮](results/nl2sql-balanced/round2/)。每题的 `response.json` 保存模型回复，`raw.sql` 是提取出的原稿 |
| 复核与复测 | [第一轮审核页](results/nl2sql-balanced/round1/review.html) · [第二轮审核页](results/nl2sql-balanced/round2/review.html) · [修订稿复测结果](results/nl2sql-balanced/round2/corrections.json) · [实测截图](results/nl2sql-balanced/screenshots/) |

**组员人工复核仍待完成。** 已保存的 `review.json` 记录 Codex 受托检查的意见。课程要求组员逐条核对并归纳问题。请在审核页检查表名、字段、关联、筛选、聚合及边界，在备注中记录判断依据。确认执行只表示可以在测试库运行。发现业务逻辑错误可在相应栏中说明。页面只记录决定，不会执行 SQL。每轮审核完下载自己的 `review.json`，另存至新目录，勿覆盖原始记录。

## 在不调用模型的情况下复现

按[项目首页](../../README.md)准备 Python 依赖和 SQL Server 环境。在项目根目录打开 PowerShell。先复制原始答卷到新目录，保留原有审查和评分文件。

```powershell
$py = ".\.venv\Scripts\python.exe"
$src = "coursework/phase4/results/nl2sql-balanced"
$run = "output/nl2sql/review-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $run -ErrorAction Stop
Copy-Item -LiteralPath "$src/manifest.json", "$src/reference.json", "$src/inputs" -Destination $run -Recurse
foreach ($n in 1, 2) {
    $dest = New-Item -ItemType Directory -Path "$run/round$n"
    Copy-Item -LiteralPath "$src/round$n/config.json", "$src/round$n/review.html" -Destination $dest
    Copy-Item -Path "$src/round$n/Q??" -Destination $dest -Recurse
}
```

把独立审核后下载的文件分别保存到 `$run/round1/review.json` 和 `$run/round2/review.json`。若只复验已有的 Codex 评分，可复制两份原有 `review.json`。两种复核记录请分开存放。以下命令要求当前账号能在本机 SQL Server 创建和清理临时库。程序验证数据和输入指纹，在隔离库中以受限用户执行查询，原数据库保持不变。

```powershell
foreach ($n in 1, 2) {
    & $py -m analytics.nl2sql.balanced evaluate --run-dir $run --round $n --server ".\SQLEXPRESS"
}
& $py -m analytics.nl2sql.balanced_view --run-dir $run
```

原始得分在两轮 `summary.json` 中，详细比较见新目录的 `comparison.html`。单独复测已核对的六条修订稿时，运行以下命令。它仅接受该轮未通过的题号。`--screenshots` 需要安装 Playwright Chromium，可先运行 `& $py -m playwright install chromium`。

```powershell
& $py -m analytics.nl2sql.balanced evaluate --run-dir $run --round 2 --reviewed-corrections Q08 Q09 Q10 Q11 Q12 Q13
& $py -m analytics.nl2sql.balanced_view --run-dir $run --screenshots
```

## 从头进行新的两轮实验

正式组卷使用 `deepseek-flash`，关闭思考模式，每题最多输出 2048 tokens，固定业务日为 2026-12-19。重新调用两轮共 30 次，可能产生费用。脚本依次查找 `NL2SQL_API_KEY`、`DEEPSEEK_API_KEY` 或本机 `instance/nl2sql-key.txt`。密钥不要随作业提交。下列命令只初始化并预览首轮请求。

```powershell
$py = ".\.venv\Scripts\python.exe"
$run = "output/nl2sql/new-$([guid]::NewGuid().ToString('N'))"
& $py -m analytics.nl2sql.balanced init --run-dir $run --server ".\SQLEXPRESS"
& $py -m analytics.nl2sql.generate_sql --run-dir $run --round 1 --dry-run
```

每轮先生成回复与审核页。中断后重复同轮生成命令会沿用已保存回复。

```powershell
$n = 1
& $py -m analytics.nl2sql.generate_sql --run-dir $run --round $n
& $py -m analytics.nl2sql.experiment review --run-dir $run --round $n
Start-Process "$run\round$n\review.html"
```

审核并保存本轮 `review.json` 后，执行 `& $py -m analytics.nl2sql.balanced evaluate --run-dir $run --round $n`。根据首轮错误归纳通用提示，保存为 `$run/inputs/prompt_v2.txt`。改设 `$n = 2` 后重复生成、审核、执行三步，最后用 `& $py -m analytics.nl2sql.balanced_view --run-dir $run` 导出比较页。重新生成可能得到不同答案。

## 早期试验

[最初的 15 题两轮实验](report/week14.md) · [12 道复杂题补充实验](report/week14-advanced.md) · [早期复现说明](README-pilot.md)

以上两组实验各自保留原始题号、答卷和统计。课堂展示的统一评分和复杂题第二轮记录位于 `results/nl2sql-selected/`，独立组卷记录位于 `results/nl2sql-balanced/`。
