# 第 14 周实验报告 · 同一组 15 道题的两轮 SQL 对照

**第二轮正确率从 73.3% 降到 60.0%。** 首轮答对的 11 题中，9 题保持正确，优惠分摊和搭档推荐两题退步。首轮四道错题有局部改进，仍未全部通过各自的测试。六条修订稿在原样例上复测通过，单独记录。

[离线逐题对照页](../results/nl2sql-balanced/comparison.html) · [题干与核对方法](../results/nl2sql-balanced/inputs/questions.json) · [首轮记录](../results/nl2sql-balanced/round1/summary.json) · [第二轮记录](../results/nl2sql-balanced/round2/summary.json) · [AI 使用记录](../ai_log/week14.md)

| 指标 | 初版提示 | 调整后提示 |
| --- | ---: | ---: |
| 能在 SQL Server 执行 | 15/15 | 13/15 |
| 所有适用样例均正确 | 11/15 | 9/15 |
| 简单题正确 | 3/3 | 3/3 |
| 中等题正确 | 4/4 | 4/4 |
| 复杂题正确 | 4/8 | 2/8 |
| 回复附有文字说明 | 15/15 | 15/15 |
| 输入 / 输出 tokens | 15,593 / 5,669 | 19,388 / 5,956 |

## 实验设计

从[原题库](../../../analytics/nl2sql/questions.json)选用 01、02、03、05、06、07、08，从[复杂题库](../../../analytics/nl2sql/advanced/)选用 03、04、06、07、08、09、10、12，按难度重新编号。特意保留前期试验中容易出错的日期边界、重复累计和并列排名。题目经过选择，得分只描述这次组卷，不代表随机业务问题的总体准确率。两轮均逐题重新调用模型，未拼接早期答卷。

- **请求一致性**　使用 [DeepSeek Flash 调用程序](../../../analytics/nl2sql/generate_sql.py)，模型 `deepseek-flash`，关闭思考模式，每次最多输出 2048 tokens。SQL Server 版本 17.0.1000.7，固定业务日期 2026-12-19。除提示模板外，两轮请求的[表结构与业务口径](../results/nl2sql-balanced/inputs/schema_context.md)、题干、题号和配置一致。未发送数据行、评分标准、参考 SQL、旧答卷或上一轮评语。
- **执行前核对**　Codex 受托逐条检查对象、连接、筛选和聚合，记录在[第一轮审核](../results/nl2sql-balanced/round1/review.json)和[第二轮审核](../results/nl2sql-balanced/round2/review.json)。只读检查后用受限账号在隔离 SQL Server 库运行原稿。两轮均未改写模型 SQL。课程要求的组员人工核对及问题归纳仍须由组员完成。
- **判定规则**　先固定[参考结果](../results/nl2sql-balanced/reference.json)和[数据指纹](../results/nl2sql-balanced/manifest.json)。每题比较列的含义与顺序、数值、空值和重复次数，指定排序时比较行顺序。列别名不计分。每题只计一次，全部适用样例执行成功才计可执行，全部符合参考结果且无已确认的其他语义错误才计正确。执行失败也占总题数。

| 预设样例 | 核对重点 | 首轮正确 | 第二轮正确 |
| --- | --- | ---: | ---: |
| [基础](../../../analytics/nl2sql/fixture.sql) | 7 张完成单，含同额交易，另有草稿和取消单 | 12/15 | 11/15 |
| [扩展](../../../analytics/nl2sql/advanced/extra_fixture.sql) | 17 张完成单，含同秒交易、恰满 168 小时、多一秒、并列及零消费会员 | 13/15 | 9/15 |
| [截止日](../../../analytics/nl2sql/advanced/probe_cutoff.py) | 在另一份基础数据上仅追加 12 月 20 日零点的交易，只测 Q08 | 0/1 | 0/1 |

三类样例在正式首轮调用前已确定。首轮 Q08 在前两套数据均通过，到截止日样例才出现错误。第二轮 Q11 在基础数据通过，到扩展数据才漏行。因此，单独使用一套数据会高估正确率。

## 首轮错误与提示调整

[初版](../results/nl2sql-balanced/inputs/prompt_v1.txt)规定只读查询、SQL Server 语法、可用字段、输出顺序和中文解释。根据首轮四题的错误及一处别名问题，[第二版](../results/nl2sql-balanced/inputs/prompt_v2.txt)增加跨题通用的自检要求。

| 首轮发现 | 第二版增加的要求 | 第二轮效果 |
| --- | --- | --- |
| Q08 漏截止日 | 先限定时间范围再排名，按指定精度比较时长 | 增加了上界，但时间表达式无法执行 |
| Q09 整周未售时丢失日期 | 分别检查无记录、部分命中和全部命中时的输出 | 整周边界恢复，连续区间分组出错 |
| Q12 统计对象过宽、实付按明细重复累加 | 先定人群和统计单位，分开汇总不同层级的指标 | 会员范围及对照标记改善，展示金额仍重复 |
| Q13 重复累计同档销量 | 按组累计，每组只加一次，复核并列和阈值 | 同档去重，首次达到阈值的档位仍选错 |
| Q15 末列别名误写为前一周 | 输出前核对列名和含义 | 新别名正确，两轮数值都符合前一成交日口径 |

## 逐题执行与分析

“通过”表示所有适用样例都正确。“结果错”表示能执行但至少一组结果有误。“报错”表示 SQL Server 拒绝执行。点击单元格查看各轮原稿，点击题目查看独立参考 SQL。完整 SQL、说明、结果行和差异均收录于[逐题对照页](../results/nl2sql-balanced/comparison.html)。

| 题目 | 首轮 | 第二轮 | 主要核对证据 |
| --- | --- | --- | --- |
| [Q01 在售商品目录](../../../analytics/nl2sql/reference/Q01.sql) | [通过](../results/nl2sql-balanced/round1/Q01/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q01/raw.sql) | 同时检查商品和分类启用，缺货可见，两套样例各 6 行。 |
| [Q02 库存预警](../../../analytics/nl2sql/reference/Q02.sql) | [通过](../results/nl2sql-balanced/round1/Q02/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q02/raw.sql) | 库存严格小于下限，两套均 4 行。扩展时 1 号达到下限退出，3 号进入。 |
| [Q03 已完成销售单](../../../analytics/nl2sql/reference/Q03.sql) | [通过](../results/nl2sql-balanced/round1/Q03/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q03/raw.sql) | 每单一行，基础 7 行，扩展 17 行，草稿和取消单未计入。 |
| [Q04 供应商实际供货去重](../../../analytics/nl2sql/reference/Q05.sql) | [通过](../results/nl2sql-balanced/round1/Q04/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q04/raw.sql) | 按已入库单去重，分别返回 6 和 7 组供应商与商品组合。 |
| [Q05 近七日实收](../../../analytics/nl2sql/reference/Q06.sql) | [通过](../results/nl2sql-balanced/round1/Q05/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q05/raw.sql) | 含 12 月 19 日最后一秒，七日实收分别为 144.15、226.29 元。 |
| [Q06 销量前五](../../../analytics/nl2sql/reference/Q07.sql) | [通过](../results/nl2sql-balanced/round1/Q06/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q06/raw.sql) | 基础样例前两种商品都售出 25 件，ID 1 排在 3 之前。 |
| [Q07 分类折前销售额](../../../analytics/nl2sql/reference/Q08.sql) | [通过](../results/nl2sql-balanced/round1/Q07/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q07/raw.sql) | 直属分类分别合计 166.50、258.00 元，无直接销售的食品类保留为零。 |
| [Q08 七日复购](../../../analytics/nl2sql/advanced/reference/Q03.sql) | [结果错](../results/nl2sql-balanced/round1/Q08/raw.sql) | [报错](../results/nl2sql-balanced/round2/Q08/raw.sql) | 首轮把 20 日零点的订单算成 4 号顾客的次购。第二轮将两个 datetime2 相加，触发错误 8117。 |
| [Q09 最长连续零销量](../../../analytics/nl2sql/advanced/reference/Q04.sql) | [结果错](../results/nl2sql-balanced/round1/Q09/raw.sql) | [结果错](../results/nl2sql-balanced/round2/Q09/raw.sql) | 首轮把整周未售商品的起止日期清空。第二轮合并两种状态的相同组号，扩展数据中 2 号商品的最长区间从实际 2 天变成 5 天。 |
| [Q10 优惠分摊与尾差](../../../analytics/nl2sql/advanced/reference/Q06.sql) | [通过](../results/nl2sql-balanced/round1/Q10/raw.sql) | [报错](../results/nl2sql-balanced/round2/Q10/raw.sql) | 首轮分摊与尾差正确。第二轮混用分组和行排名，触发错误 8120。 |
| [Q11 并列搭档推荐](../../../analytics/nl2sql/advanced/reference/Q07.sql) | [通过](../results/nl2sql-balanced/round1/Q11/raw.sql) | [结果错](../results/nl2sql-balanced/round2/Q11/raw.sql) | 基础样例都正确，扩展样例应有 8 行，第二轮只返回 6 行。 |
| [Q12 会员消费与全体均值](../../../analytics/nl2sql/advanced/reference/Q08.sql) | [结果错](../results/nl2sql-balanced/round1/Q12/raw.sql) | [结果错](../results/nl2sql-balanced/round2/Q12/raw.sql) | 基础样例中 3 号顾客实付 104.50 元，两轮都算成 209.00 元。第二轮去掉了非会员，但实付展示仍受明细行数影响。 |
| [Q13 销量前 80% 分档](../../../analytics/nl2sql/advanced/reference/Q09.sql) | [结果错](../results/nl2sql-balanced/round1/Q13/raw.sql) | [结果错](../results/nl2sql-balanced/round2/Q13/raw.sql) | 基础样例中两种商品同档，累计应均为 50 件。首轮得 50、100，第二轮误选销量最低档，只返回 2 号商品，累计 58 件。 |
| [Q14 相似会员推荐](../../../analytics/nl2sql/advanced/reference/Q10.sql) | [通过](../results/nl2sql-balanced/round1/Q14/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q14/raw.sql) | 扩展样例 6 行，6 号会员同时推荐商品 1 和 5，各 2 票。 |
| [Q15 前一成交日中位数](../../../analytics/nl2sql/advanced/reference/Q12.sql) | [通过](../results/nl2sql-balanced/round1/Q15/raw.sql) | [通过](../results/nl2sql-balanced/round2/Q15/raw.sql) | 基础样例 12 月 19 日中位数为 10.825 元，前一成交日为 52.250 元，超过前值的订单为 0 笔。 |

## 两道由对变错的题

**Q10 优惠分摊。** 首轮在订单明细层按折前行金额、商品编号排序，选出尾差接收行。第二轮在 `OrderAdjust` 按订单分组后，又在窗口排序中引用未分组的 `LineAmount`、`ProductID`。SQL Server 返回 8120。订单汇总与明细排序应分开。扩展样例分摊优惠合计 11.01 元，折后实收合计 246.99 元。

**Q11 搭档推荐。** 首轮保留共同成交次数等于最大值的所有搭档。第二轮使用 `ROW_NUMBER` 并用商品编号打破并列，只留第 1 行。扩展数据中，商品 5 与 1、2、4 各共同成交 2 次，置信度都为 0.5000。第二轮只推荐 1，漏掉另外两种商品。商品编号只应用于最终显示顺序。

![Q11 扩展样例下两轮实际输出和参考值](../results/nl2sql-balanced/screenshots/Q11.png)

## 独立修订与复测

在两轮原始评分保存后，Codex 为第二轮的 6 道错题另写修订稿。按原始判据复测，**6 题共 13 组检查全部通过**。[复测记录](../results/nl2sql-balanced/round2/corrections.json)包含实际返回行及修订稿摘要。修订稿只用于证明改法，未发起第三轮模型请求，不计入准确率。截图来自已保存的 SQL Server 实测结果对照页。

| 题号 | 修订要点 | 实测截图 |
| --- | --- | --- |
| [Q08](../results/nl2sql-balanced/round2/Q08/correction.sql) | 用次日零点作不含上界，按秒判断复购 | [截止日](../results/nl2sql-balanced/screenshots/Q08.png) |
| [Q09](../results/nl2sql-balanced/round2/Q09/correction.sql) | 先排除有销量日期，再计算零销量连续段 | [零销量区间](../results/nl2sql-balanced/screenshots/Q09.png) |
| [Q10](../results/nl2sql-balanced/round2/Q10/correction.sql) | 在明细层保留唯一一次排名，计算尾差时保留分位精度 | [分组报错](../results/nl2sql-balanced/screenshots/Q10.png) |
| [Q11](../results/nl2sql-balanced/round2/Q11/correction.sql) | 只按共同成交次数做并列排名 | [并列漏行](../results/nl2sql-balanced/screenshots/Q11.png) |
| [Q12](../results/nl2sql-balanced/round2/Q12/correction.sql) | 商品种数取自明细，展示金额和均值判断同用订单合计 | [实收翻倍](../results/nl2sql-balanced/screenshots/Q12.png) |
| [Q13](../results/nl2sql-balanced/round2/Q13/correction.sql) | 销量降序累计后，在所有达标档中选销量最高的一档作为截止档 | [阈值错误](../results/nl2sql-balanced/screenshots/Q13.png) |

**结论。** 本次提示调整改善了部分子条件，整体正确率下降 13.3 个百分点。每题每版只采样一次，无法据此区分提示变化与模型生成波动的影响。后续检验可把“同档全保留”和“只取一行”分别做成小样例，结合 SQL Server 编译检查，并对已答对的题重复验证。
