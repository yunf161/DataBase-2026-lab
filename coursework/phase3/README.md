# 第三阶段 · v2.0 数据库编程、业务事务和并发

[阶段报告](report/第三阶段实验报告.docx) · [分工](report/小组分工.md) · [AI 记录](ai_log/) · [结果索引](results/README.md)

## 1. 对象与部署顺序

见[逐项说明](design/README.md)和[完整建库顺序](../../database/README.md)。以迁移后的 Web 应用库为起点，依次加载以下脚本。

| 顺序 | 文件与职责 |
| --- | --- |
| 1 | [function.sql](../../database/functions/function.sql) 计算补货量、销售汇总、会员身份和折扣 |
| 2 | [procedure.sql](../../database/procedures/procedure.sql) 实现销售统计、库存调整和按预警建补货草稿 |
| 3 | [trigger.sql](../../database/triggers/trigger.sql) 审计库存变化，检查订单完成规则 |
| 4 | [order_transaction.sql](../../database/transactions/order_transaction.sql) 完成订单，[restock_transaction.sql](../../database/transactions/restock_transaction.sql) 确认入库 |
| 5 | [recursive_query.sql](../../database/queries/recursive_query.sql) 遍历分类层级，[integration.sql](../../database/procedures/integration.sql) 接入应用 |
| 验证 | [window_query.sql](../../database/queries/window_query.sql) 核对排名、累计和最近三天的平均实收 |

## 2. 测试数据与事务复现

在装有项目依赖的环境中，从源码根目录运行以下命令。默认 SQL Server 实例可将 `.\SQLEXPRESS` 替换为 `.`。两条命令均会创建独立测试库、装载基础数据并在结束时清理。新结果分别写入 `output/database/` 和 `output/concurrency/`。

```powershell
.\.venv\Scripts\python.exe -m tools.verify_database --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m tools.verify_concurrency --server ".\SQLEXPRESS"
```

- **订单完成**。锁定订单，核对状态、明细、商品和支付方式，汇总需求并计算折扣，按商品编号升序扣库存、写流水，最后保存经办人、金额和完成状态。
- **补货入库**。准备采购草稿和明细，检查商品、单据、数量及库存上限，按相同顺序加库存并写流水，最后保存金额、收货时间和状态。
- **回滚与重试**。执行[事务用例](../../tests/database/test_week12.sql)，在库存和流水写入后主动触发失败，核对订单、库存及流水全部恢复。重复调用已完成的业务不得再次改变库存。[核对记录](results/week10-12/summary.json)

## 3. 双会话实验

自动验证见上方第二条命令。手动复现时，给第一条命令加 `--keep`，记下保留的测试库名。SSMS 中打开 A、B 两个业务窗口和观察窗口 O，全部切到同一测试库。按[会话操作表](../../tests/concurrency/README.md)逐步执行，不能整份连续运行 A、B 脚本。

1. O 执行 [00_setup.sql](../../tests/concurrency/00_setup.sql)，记录各窗口的会话编号、隔离级别和 RCSI 设置。每轮用 [01_reset.sql](../../tests/concurrency/01_reset.sql) 恢复 P 的库存 10、Q 的库存 8。
2. A 扣 P 两件暂不提交，B 尝试补 P 五件，O 用 [observe.sql](../../tests/concurrency/observe.sql) 查看阻塞。A 提交时 P 最终为 13，A 回滚时为 15。
3. 分别对照脏读、已提交读、不可重复读与可重复读。反向访问 P、Q 观察死锁 1205，再按统一顺序取锁复测。
4. 两个会话各买 P 六件，检查只有一单完成、余量为 4。记录状态后按手册执行 [99_cleanup.sql](../../tests/concurrency/99_cleanup.sql)，确认事务已清理。

[双会话证据](results/week13/summary.json) · [浏览器与集成测试](results/application/summary.json) · [原包复现记录](results/week13/package-smoke.json)
