# 数据库部署与脚本索引

运行 Web 系统时，从项目根目录使用 [setup_database.py](../tools/setup_database.py) 初始化新库。数据库名须以 `CampusStoreDB_W7_` 开头，保留原有 W7 命名规则。不要将整个目录下的 SQL 依次执行。

## 新建独立应用库

```powershell
.\.venv\Scripts\python.exe -m tools.setup_database --server ".\SQLEXPRESS" --database CampusStoreDB_W7_Lab
```

| 顺序 | 输入及行为 |
| --- | --- |
| 1. 从原型建库 | 在随机命名的暂存库中按顺序装载[冻结版本](migrations/baseline_v0.1/)的 `01_create_campus_store_database.sql`、`02_business_procedures.sql`、`view.sql`、`role.sql` 和 `03_sample_data.sql` |
| 2. 迁移 | [baseline.sql](migrations/v0.1_to_v1.0/baseline.sql) 保存基线，[migration.sql](migrations/v0.1_to_v1.0/migration.sql) 将流水来源替换为采购单和销售单外键，完成后切换到目标库名 |
| 3. 网页支持 | 依次安装[账号与订单归属](migrations/application/01_accounts_orders.sql)、[采购](migrations/application/02_purchases.sql)和[提交、结算、盘点](migrations/application/03_order_workflow.sql) |
| 4. 程序对象 | 依次执行[函数](functions/function.sql)、[过程](procedures/procedure.sql)、[触发器](triggers/trigger.sql)、[会员积分表及读写接口](migrations/application/04_member_points.sql) |
| 5. 业务与查询 | 部署[订单事务](transactions/order_transaction.sql)、[入库事务](transactions/restock_transaction.sql)、[分类递归](queries/recursive_query.sql)和[应用包装过程](procedures/integration.sql) |
| 6. 本机使用 | 写入演示账号和本机配置。再次启动时直接运行应用 |

## 已有应用库升级

先备份并核实目标库。积分脚本在订单事务之前安装。重复升级保留积分，原已完成订单维持原状，原草稿在升级后完成结算时适用新规则。下面命令仅适用于已经部署第 7 周账号及订单归属结构的应用库副本，示例库名需换成实际目标。升级过程从第 8 周采购脚本开始重放增量，复用初始化工具的 `INCREMENT_SCRIPTS`。

```powershell
.\.venv\Scripts\python.exe -m tools.migrate_database --server ".\SQLEXPRESS" --database CampusStoreDB_W7_Lab
```

## 基础 SQL 和验证

[表与约束](schema/)、[初始业务过程](procedures/02_business_procedures.sql)、[视图](views/)、[角色](security/)、[样例数据](seed/)和[查询](queries/)保留第一阶段和后续演示用途。冻结版本用于复现迁移前的真实状态，不能用后续修订的同名脚本替换。部分旧脚本内含固定库名，优先使用[隔离验证](../coursework/phase1/README.md)。[维护脚本](maintenance/)会清空数据，不参与安装。

- [迁移验证与回归结果](../coursework/phase2/README.md)
- [第 10–13 周程序对象、事务与并发](../coursework/phase3/README.md)
- [双会话操作手册](../tests/concurrency/README.md)
- [最终模型](../docs/er/final-er.svg) · [字段说明](../docs/data-dictionary.md)

## 第四阶段独立实验库

按[第四阶段步骤](../coursework/phase4/README.md)在独立副本中安装[销量特征](../analytics/sales/feature_dataset.sql)、[预测表](../analytics/forecast/prediction.sql)和[预测补货入口](transactions/forecast_restock.sql)。`dbo.usp_ReceiveRestock` 兼容普通采购，预测入口则传入运行编号核验明细。第 17 周使用 `analytics.usp_ApplyForecastRestock` 统一选批、创建单据、调用入库并写反馈，完成后执行[只读核对](../analytics/restock/check_restock.sql)。这些分析对象无需部署到 Web 应用库。
