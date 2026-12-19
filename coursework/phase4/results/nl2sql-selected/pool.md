# 第 14 周 · 同一对提示模板下的完整结果

本页按实测结果从 27 题中选取 15 个教学案例。全部候选题的正确题数为 20 → 23。A、B 分别标明原题库和复杂题库，Q 编号仅用于展示。

A 对应[原题库](../nl2sql/inputs/questions.json)，B 对应[复杂题库](advanced/inputs/questions.json)。点击成绩可查看原始 SQL。两轮每题使用同一题干和同一样例，B03 另测截止日。选题不会改变任何原稿或得分。

| 来源 | 展示编号 | 问题 | 首轮 | 优化后 | 变化 |
| --- | --- | --- | --- | --- | --- |
| A01 | Q01 | 在售商品目录 | [正确](../nl2sql/round1/Q01/raw.sql) | [正确](../nl2sql/round2/Q01/raw.sql) | 保持正确 |
| A02 | Q02 | 库存预警 | [正确](../nl2sql/round1/Q02/raw.sql) | [正确](../nl2sql/round2/Q02/raw.sql) | 保持正确 |
| A03 | Q03 | 已完成销售单 | [正确](../nl2sql/round1/Q03/raw.sql) | [正确](../nl2sql/round2/Q03/raw.sql) | 保持正确 |
| A04 | — | 商品直属分类 | [正确](../nl2sql/round1/Q04/raw.sql) | [正确](../nl2sql/round2/Q04/raw.sql) | 保持正确 |
| A05 | Q04 | 供应商实际供货去重 | [正确](../nl2sql/round1/Q05/raw.sql) | [正确](../nl2sql/round2/Q05/raw.sql) | 保持正确 |
| A06 | Q05 | 近七日实收 | [正确](../nl2sql/round1/Q06/raw.sql) | [正确](../nl2sql/round2/Q06/raw.sql) | 保持正确 |
| A07 | Q06 | 销量前五 | [正确](../nl2sql/round1/Q07/raw.sql) | [正确](../nl2sql/round2/Q07/raw.sql) | 保持正确 |
| A08 | Q07 | 分类折前销售额 | [结果错](../nl2sql/round1/Q08/raw.sql) | [正确](../nl2sql/round2/Q08/raw.sql) | 改对 |
| A09 | — | 实付超过百元的会员 | [正确](../nl2sql/round1/Q09/raw.sql) | [正确](../nl2sql/round2/Q09/raw.sql) | 保持正确 |
| A10 | — | 会员订单与优惠 | [正确](../nl2sql/round1/Q10/raw.sql) | [正确](../nl2sql/round2/Q10/raw.sql) | 保持正确 |
| A11 | — | 近三十天未售商品 | [正确](../nl2sql/round1/Q11/raw.sql) | [正确](../nl2sql/round2/Q11/raw.sql) | 保持正确 |
| A12 | — | 高于平均销量的商品 | [正确](../nl2sql/round1/Q12/raw.sql) | [正确](../nl2sql/round2/Q12/raw.sql) | 保持正确 |
| A13 | — | 逐日累计实收 | [正确](../nl2sql/round1/Q13/raw.sql) | [正确](../nl2sql/round2/Q13/raw.sql) | 保持正确 |
| A14 | — | 各分类并列第一 | [正确](../nl2sql/round1/Q14/raw.sql) | [正确](../nl2sql/round2/Q14/raw.sql) | 保持正确 |
| A15 | — | 热销且低库存的商品 | [正确](../nl2sql/round1/Q15/raw.sql) | [正确](../nl2sql/round2/Q15/raw.sql) | 保持正确 |
| B01 | Q14 | 三日移动均值 | [正确](advanced/round1/Q01/raw.sql) | [结果错](advanced/round2/Q01/raw.sql) | 退步 |
| B02 | — | 最长连续成交 | [正确](advanced/round1/Q02/raw.sql) | [正确](advanced/round2/Q02/raw.sql) | 保持正确 |
| B03 | Q08 | 七日复购 | [结果错](advanced/round1/Q03/raw.sql) | [正确](advanced/round2/Q03/raw.sql) | 改对 |
| B04 | Q09 | 最长连续零销量 | [结果错](advanced/round1/Q04/raw.sql) | [正确](advanced/round2/Q04/raw.sql) | 改对 |
| B05 | — | 进销存对账 | [正确](advanced/round1/Q05/raw.sql) | [正确](advanced/round2/Q05/raw.sql) | 保持正确 |
| B06 | Q10 | 优惠分摊与尾差 | [正确](advanced/round1/Q06/raw.sql) | [结果错](advanced/round2/Q06/raw.sql) | 退步 |
| B07 | Q11 | 并列搭档推荐 | [结果错](advanced/round1/Q07/raw.sql) | [正确](advanced/round2/Q07/raw.sql) | 改对 |
| B08 | Q12 | 会员消费与全体均值 | [结果错](advanced/round1/Q08/raw.sql) | [结果错](advanced/round2/Q08/raw.sql) | 两轮均错 |
| B09 | Q13 | 销量前 80% 分档 | [结果错](advanced/round1/Q09/raw.sql) | [结果错](advanced/round2/Q09/raw.sql) | 两轮均错 |
| B10 | — | 相似会员推荐 | [正确](advanced/round1/Q10/raw.sql) | [正确](advanced/round2/Q10/raw.sql) | 保持正确 |
| B11 | — | 最高连续 24 小时实付 | [正确](advanced/round1/Q11/raw.sql) | [正确](advanced/round2/Q11/raw.sql) | 保持正确 |
| B12 | Q15 | 前一成交日中位数 | [结果错](advanced/round1/Q12/raw.sql) | [正确](advanced/round2/Q12/raw.sql) | 改对 |
