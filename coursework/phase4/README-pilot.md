# 第 14 周早期试验 · 复现说明

当前 3 道简单、4 道中等、8 道复杂题的正式组卷见[第四阶段首页](README.md)。本页只对应旧题号和早期样例。

[课程索引](../README.md) · [问题和核对方法](../../analytics/nl2sql/questions.json) · [分析用表结构](../../analytics/nl2sql/schema_context.md) · [首轮提示](../../analytics/nl2sql/prompt_v1.txt) · [AI 使用记录](ai_log/week14.md)

两轮共调用 DeepSeek Flash 30 次，在相同的 SQL Server 测试数据上分别答对 14 题和 15 题。Q08 第一轮多计 39 元，第二轮恢复正确。查看[第 14 周实验报告](report/week14.md)、[第一轮明细](results/nl2sql/round1/report.md)、[第二轮对比](results/nl2sql/round2/report.md)和[优化模板](results/nl2sql/inputs/prompt_v2.txt)。

本次由 Codex 受托复核，尚未记录组员人工核对。打开[首轮审核页](results/nl2sql/round1/review.html)和[第二轮审核页](results/nl2sql/round2/review.html)可逐题查看原始回复及核对方法。两轮都已保存，不必为复核再次调用模型。请另存人工审核记录，保留原始评测文件。

### 不调用 API 的复核方式

在项目根目录打开 PowerShell，以下命令把两轮的原始输入和回复复制到一个全新的输出目录。原实验目录保持不变。另存人工审核结果后，可直接跳到第 4 步，各运行一次，分别设置 `$n = 1` 和 `$n = 2`。

```powershell
$py = ".\.venv\Scripts\python.exe"
$source = "coursework/phase4/results/nl2sql"
$run = "output/nl2sql/review-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path $run -ErrorAction Stop
Copy-Item -LiteralPath "$source/manifest.json", "$source/reference.json", "$source/inputs" -Destination $run -Recurse
foreach ($n in 1, 2) {
    $dest = New-Item -ItemType Directory -Path "$run/round$n"
    Copy-Item -LiteralPath "$source/round$n/config.json", "$source/round$n/review.html" -Destination $dest
    Copy-Item -Path "$source/round$n/Q??" -Destination $dest -Recurse -Exclude correction.sql
}
```

分别打开新目录两轮的 `review.html`，将每轮下载的 `review.json` 保存到对应页面所在目录。此流程只核对原始查询，不执行另附的修订稿。

**复杂查询补充实验**　另用初版提示测试 12 道高难度问题，原有两轮成绩保持不变。[六个错误分析](report/week14-advanced.md) · [展开每题实测结果与参考结果](results/nl2sql-advanced/comparison.html)

## 1. 核对基准

[样例脚本](../../analytics/nl2sql/fixture.sql)只在专用临时库运行。它通过现有结算过程创建会员交易，在测试副本固定销售日期，并加入取消单、草稿、停用商品和同一供应商重复进货等情况。固定实验日为 2026-12-19。该数据仅用于第 14 周查询验证。第 15 周的连续 90 天销量数据另行构建。

| 题号 | 业务与核对要点 |
| --- | --- |
| Q01–Q05 | 目录中保留在售但缺货的商品。采购按已入库的供应商和商品组合去重。 |
| Q06–Q08 | 近 7 天实收为 144.15 元，统计期从 12 月 13 日零点起，包含 19 日 23:59:59 的订单。可乐和矿泉水累计各售 25 件。 |
| Q09–Q10 | 一名会员有两笔折后 52.25 元的订单，累计 104.50 元。全店共 3 笔已完成会员订单，优惠 5.85 元。 |
| Q11–Q12 | 纸巾只有更早的成交记录，停售练习本无成交。算平均销量时保留零销量商品。 |
| Q13–Q15 | 累计实收 159.15 元。饮料和零食分类均有并列第一，低库存筛选包含恰好售出 3 件的中性笔。 |

参考查询见[独立 SQL](../../analytics/nl2sql/reference/)。[快照清单](results/nl2sql/manifest.json)记录数据库版本、日期、可查询数据摘要和输入文件摘要。不同轮次会新建随机测试库，核对快照后再执行。测试副本正常退出或报错时均清理。不要在开发库或正式库中手动执行样例。

## 2. 运行准备

按[项目首页](../../README.md)安装依赖和 ODBC 驱动。在项目根目录打开 PowerShell，运行账号需能在本机 SQL Server 创建临时库。下方命令默认使用 Express。使用默认实例时将 `--server` 的值改为 `"."`。

```powershell
$py = ".\.venv\Scripts\python.exe"
$run = "coursework/phase4/results/nl2sql"
& $py -m analytics.nl2sql.generate_sql --run-dir $run --round 1 --dry-run
```

已有实验目录直接使用。如需在另一台机器独立复现，先在一个尚不存在的目录初始化，随后各步统一用这个目录。

```powershell
$run = "output/nl2sql/reproduction"
& $py -m analytics.nl2sql.experiment init --run-dir $run --server ".\SQLEXPRESS"
```

调用配置见[生成脚本](../../analytics/nl2sql/generate_sql.py)。以 [DeepSeek 官方 API](https://api-docs.deepseek.com/quick_start/pricing/) 的 `deepseek-flash` 逐题调用，关闭思考模式，单次输出上限为 2048 tokens。两轮预计 30 次调用，产生 API 费用。运行进程依次读取 `NL2SQL_API_KEY`、`DEEPSEEK_API_KEY` 或本机 `instance/nl2sql-key.txt` 中的单行密钥。密钥不随项目交付。只发送提示词、分析用表结构、SQL Server 版本、固定日期、题号和题干。

## 3. 每轮生成与逐题审核

**组员只需在浏览器核对。** 打开本轮的 `review.html`，按题号阅读题干、核对方法和原始 SQL。页面上的按钮只记录决定。执行和结果比对由第 4 步的程序在临时数据库完成，无需将 SQL 复制到 SSMS。如果已经收到审核网页，可直接跳过下面的生成命令。

```powershell
$n = 1
& $py -m analytics.nl2sql.generate_sql --run-dir $run --round $n
& $py -m analytics.nl2sql.experiment review --run-dir $run --round $n
Start-Process "$run\round$n\review.html"
```

- 每题保存 `response.json`。能解析出唯一 SQL 代码块时另存 `raw.sql`。中断后重跑同轮命令会沿用已有回复，已保存的回复不重复计费。不要改写原始文件。
- 在本地页面逐题核对对象、连接、日期范围、订单状态、聚合、并列与排序。**确认执行**仅表示允许在测试库运行这条查询。若发现结果碰巧相同但逻辑有误，在业务逻辑问题栏注明原因，判为错误。含写操作、访问范围不符或无法提取的题拒绝执行并记录原因。
- 下载 `review.json` 至 `$run\round$n\`。无审核结果、原始 SQL 被改动或题号不匹配时停止评测。

以 Q07 为例，先看 `Status = 'COMPLETED'` 是否排除了草稿和取消单，再看 `SUM(Quantity)` 是否累计件数，最后看销量降序、商品编号升序和前五条限制。Q08 需另外检查取消单明细是否仍参与求和。详见[第一轮逐题核对提示](results/nl2sql/round1/analysis.md)。

## 4. 执行与评分

```powershell
& $py -m analytics.nl2sql.experiment evaluate --run-dir $run --round $n --server ".\SQLEXPRESS"
& $py -m analytics.nl2sql.experiment report --run-dir $run --round $n --screenshots
```

[执行工具](../../analytics/nl2sql/experiment.py)使用仅可查询指定列和调用会员判断函数的临时数据库用户。先执行只读检查，每题最多返回 200 行，超时 8 秒。单独记录可执行数和正确数，分母均为全部 15 题。核对列顺序、每行数据和重复次数，题目要求排序时再核对行顺序。列别名不计分。样例通过不能证明查询对所有数据都正确，审核时需检查业务语义。

可在评测前将人工修订稿另存为如 `round1/Q06/correction.sql`，在审核备注说明原因，并在 `evaluate` 命令末尾加 `--reviewed-corrections Q06`。只有明确指定且已复核的修订稿才会运行，修订结果不改变原始成绩。

本轮生成 `summary.json` 和 `report.md`。可选截图来自已保存结果的离线展示页。首次截图前运行 `& $py -m playwright install chromium`，或在 `PLAYWRIGHT_CHROMIUM_EXECUTABLE` 指定已安装的浏览器。不需要截图时去掉 `--screenshots`。

## 5. 提示迭代与提交

根据首轮实际问题归纳共性，记录错误题号、原因、修改依据和预期作用，将修订后的通用提示保存到 `$run\inputs\prompt_v2.txt`。若首轮全对，可针对人工审核发现的歧义强化自检要求，保留真实数据。保持题目、模型配置、结构上下文、实验日与测试数据一致，将 `$n` 改为 `2` 后重做第 3、4 步。第二轮报告列出改对以及由对变错的题目。对照两轮 SQL 解释变化，不预设准确率一定提升。

保留题库、上下文、两版提示、调用和核对代码、两轮原始回复、配置、人工审核与修订记录、报告及代表性截图。真实实验结束后将对照结论写入阶段报告。
