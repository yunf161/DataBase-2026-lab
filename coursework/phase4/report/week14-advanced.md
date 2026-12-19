# 第 14 周补充实验 · 复杂业务查询

[逐题展开 SQL 与实测结果](../results/nl2sql-advanced/comparison.html) · [12 道题与核对方法](../results/nl2sql-advanced/inputs/questions.json) · [原实验](week14.md)

**12 条 SQL 全部能执行，6 题至少出现过一次可复现的错误。** 此次新增一组题，沿用原实验第一轮的 DeepSeek Flash、提示词、表结构、实验日期和模型设置。每题只生成一次，未向模型提供数据行或参考答案。原先两轮 15 题的记录和成绩保持不变。

## 两套样例和一次加测

在调用模型前，先在 SQL Server 上运行了 12 条[独立参考 SQL](../../../analytics/nl2sql/advanced/reference/)，分别保留[两套参考结果](../results/nl2sql-advanced/reference.json)。之后由 Codex 逐题复核模型的原始 SQL，再以受限身份在隔离库中执行。按列序、数值和行的重复次数比对，题目要求排序时也对照行顺序。不同列别名不扣分。

| 验证 | 一致题数 | 不一致的题 |
| --- | ---: | --- |
| 原样例，7 张已完成订单 | 8 / 12 | Q04、Q08、Q09、Q12 |
| 扩展样例，17 张已完成订单 | 7 / 12 | Q04、Q07、Q08、Q09、Q12 |
| 两套样例均通过 | 7 / 12 | Q04、Q07、Q08、Q09、Q12 |

[扩展样例](../../../analytics/nl2sql/advanced/extra_fixture.sql)包含同一时刻的两张等额订单、无成交会员、并列搭档、折扣分摊尾差，以及恰好相隔 168 小时和多 1 秒的两组复购记录。复购题 Q03 通过了这两套样例。但审阅时发现它没有写截止日期，故在原样例中另加一张截止后订单，**只对 Q03 做了加测**。该题未通过，详见[截止日查询结果](../results/nl2sql-advanced/round1/cutoff.json)。加测没有计入上表的两套样例得分。

## 六个错误及修正方法

| 题目与原始 SQL | 实测差异 | 原因与修正 |
| --- | --- | --- |
| [Q03 七日复购](../results/nl2sql-advanced/round1/Q03/raw.sql) | 截至 12 月 19 日，顾客 4 只有一单。加入 20 日零点订单后，模型把该单列为次购，标记由 0 错变为 1。 | 筛选了已成交状态，遗漏截止日。先剔除结算时间不早于 20 日零点的订单，再排首购、次购。 |
| [Q04 连续零销量](../results/nl2sql-advanced/round1/Q04/raw.sql) | 原样例纸巾在 13–19 日连续 7 天没有成交，模型只报 1 天。 | 每遇到零销量日就增加组号，连续日期被拆散。应由有销量的日期分隔区间。 |
| [Q07 搭配推荐](../results/nl2sql-advanced/round1/Q07/raw.sql) | 原样例通过。扩展后，方便面的三个最佳搭档各共同成交 2 单，模型只给出纸巾。 | 说明写了保留并列，但 `ROW_NUMBER() = 1` 只能选一个。按共同成交笔数排名时用 `RANK` 或比较最大值。 |
| [Q08 会员实付](../results/nl2sql-advanced/round1/Q08/raw.sql) | 原样例顾客 3 的两张订单各付 52.25 元，正确合计 104.50 元，模型算成 209 元，还多列了两个员工账号。 | 每张订单含两种商品，连接明细后订单金额被加了两遍。先筛选顾客账号，按订单汇总实付，另算商品种类数。直接对金额去重又会漏掉等额订单。 |
| [Q09 八成销量清单](../results/nl2sql-advanced/round1/Q09/raw.sql) | 原样例总销量 58 件，前两种商品各售 25 件，合计 50 件已经超过八成。模型首档累计 100 件，最后列出 6 种商品。 | 档位合计被重复累加，且同档累计量减去同档最小累计量恒为 0。每档只算一次，以加入该档之前的累计销量判断是否继续。 |
| [Q12 前一成交日中位数](../results/nl2sql-advanced/round1/Q12/raw.sql) | 12 月 13 日扩展样例三笔实付均高于前一成交日中位数 3.80 元，本次实测只报 1 笔。 | `LAG` 在还原到订单行之后执行，同一天的后一笔可能拿到当天中位数。先在每日一行时取上个成交日，再回连订单计数。 |

Q01 三日滚动均值、Q02 连续成交、Q05 进销存对账、Q06 折扣分摊、Q10 相似会员推荐、Q11 最高 24 小时实付，在本次两套样例上均一致。Q01 原文带有 SQL Server 递归上限 100 的提示，检查器只放行末尾单独指定 1 至 100 的递归上限，实际执行时没有修改模型 SQL。

## 实验边界和复现

这批题特意覆盖跨表重复、时间窗口、并列和分摊。它与原 15 题的难度与构成不同，不能用两组正确率的差异推断模型性能变化。Q07 对并列搭档、Q12 对同日订单的排序不唯一，复跑时具体被选中的行可能变化。没有重新抽取回答或挑选成绩。

[模型配置](../results/nl2sql-advanced/round1/config.json) · [复核记录](../results/nl2sql-advanced/round1/review.json) · [24 条执行结果](../results/nl2sql-advanced/round1/summary.json) · [原始回复查看页](../results/nl2sql-advanced/round1/review.html)

从仓库根目录使用已安装依赖的 Python。查看已保存的结果无需密钥或 SQL Server，运行 `python -m analytics.nl2sql.advanced.compare` 即可重新生成对照页。复现实测时保留原目录，用以下命令将原始输入、独立参考和已复核的模型返回复制到新目录，不重复调用模型。

```powershell
$src = "coursework/phase4/results/nl2sql-advanced"
$run = "output/nl2sql/advanced-$([guid]::NewGuid().ToString('N'))"
New-Item -ItemType Directory -Path "$run/round1" -ErrorAction Stop
Copy-Item -LiteralPath "$src/manifest.json","$src/reference.json","$src/inputs" -Destination $run -Recurse
Copy-Item -LiteralPath "$src/round1/config.json","$src/round1/review.json" -Destination "$run/round1"
Copy-Item -Path "$src/round1/Q??" -Destination "$run/round1" -Recurse
python -m analytics.nl2sql.advanced.trial evaluate --run-dir $run --server ".\SQLEXPRESS"
python -m analytics.nl2sql.advanced.probe_cutoff --run-dir $run --server ".\SQLEXPRESS"
python -m analytics.nl2sql.advanced.compare --run-dir $run
```

如要独立采集新的模型回答，使用 `python -m analytics.nl2sql.advanced.trial init --run-dir 新目录`，再按[第 14 周运行说明](../README.md)用新目录进行首轮生成与审阅。此路径会产生新的 API 费用。
