# 第 15 周 · 校园小卖部商品每日销量

[完整数据集](../results/week15/dataset.csv) · [训练集](../results/week15/train.csv) · [测试集](../results/week15/test.csv) · [质量检查](../results/week15/quality.json) · [AI 使用记录](../ai_log/week15.md)

**预测目标是每种商品次日售出的件数。** 本周用校园小卖部的 6 种在售商品构造了 90 天合成订单，覆盖 2026 年 9 月 21 日至 12 月 19 日。数据版本为 `campus-20261219-v1`。训练和评价模型安排在第 16 周。

| 数据 | 日期（含首尾） | 天数 | 商品日行数 | 成交件数 | 零销量行 |
| --- | --- | ---: | ---: | ---: | ---: |
| 训练集 | 09-21 至 12-01 | 72 | 432 | 2,164 | 40 |
| 测试集 | 12-02 至 12-19 | 18 | 108 | 593 | 1 |
| 全集 | 09-21 至 12-19 | 90 | 540 | 2,757 | 41 |

所有商品共用一个时间分界点，约按 8∶2 切分。同一天的全部商品进入同一集合。按训练集、测试集的次序拼接可还原完整数据。12 月 20 日只有已知日历，没有虚构当天销量。

## 数据来源与统计口径

**商品范围。** 在独立的 v2.0 副本中，冻结商品和直属分类均启用、具备库存记录的 SKU。期初库存为零的中性笔也参与统计。统一用库存计数单位，每瓶饮料、每包纸巾、每支笔都按一件统计。

**销售口径。** 仅计 `SaleOrder.Status = 'COMPLETED'`，按结算时间 `SaleTime` 归入本地自然日，并对 `SaleItem.Quantity` 求和。统计时间从 9 月 21 日零点起，到 12 月 20 日零点前。先按日期和商品汇总，再把日历与商品范围组合，左连接成交量，缺失补零。多件商品不能按一张订单只计一次。

**合成过程。** [生成程序](../../../analytics/sales/history.py)用固定种子 20261219，工作日每日构造 15–23 张成交单，普通周末 8–13 张，假期 3–7 张。模拟 10 月 1 日校园门店休业，当日仅有未成交记录，6 种商品都应保留一行零销量。每张单随机选 1–3 种不同商品，每种 1–3 件。额外加入草稿和取消单。迁移自带的演示单统一移至窗口以前，只在本次新建的副本操作。

**节假日。** 按[国务院办公厅关于 2026 年部分节假日安排的通知](https://www.beijing.gov.cn/zhengce/zhengcefagui/202511/t20251104_4258873.html)标记 9 月 25–27 日中秋节、10 月 1–7 日国庆节和 10 月 10 日调休上班。日均统计优先按假期、实际工作日划分，其余才算普通周末。以下差异由校园客流假设产生，不能用于推断真实店铺客流。

| 日型 | 日数 | 全店成交件数 | 全店日均件数 |
| --- | ---: | ---: | ---: |
| 工作日（含调休） | 60 | 2,262 | 37.70 |
| 普通周末 | 20 | 394 | 19.70 |
| 节假日 | 10 | 101 | 10.10 |

**库存与业务事务。** 每周首日先安排一次采购，按合成销售计划保证有货。13 张采购单和 1,442 张销售单按业务时间顺序加载，调用 `dbo.usp_ReceiveRestock` 入库和 `dbo.usp_CompleteOrder` 结算。订单业务时间固定到实验日，底层审计时间保留实际执行时间。统计使用订单业务时间。采购计划含模拟需求信息，采购量和期末库存均不作历史预测特征。

## 文件与字段

| 文件 | 粒度与字段含义 |
| --- | --- |
| [orders.csv](../results/week15/orders.csv) | 每张销售单一行。`SaleNo` 单号，`SaleTime` 业务时间，`Status` 订单状态，`TotalAmount`、`DiscountAmount`、`PayableAmount` 为折前、优惠、折后金额（元） |
| [order_items.csv](../results/week15/order_items.csv) | 每单每商品一行。以 `SaleNo` 关联单头，`ProductID` 关联商品，`Quantity` 为件数，`UnitPrice`、`LineAmount` 为单价和行金额 |
| [receipts.csv](../results/week15/receipts.csv) | 每张已入库采购单的商品行，含采购单号、入库时间、商品编号、入库件数和单位成本 |
| [products.csv](../results/week15/products.csv) | 商品编号、编码、名称、单位、期初库存、累计入库、期末库存、预警下限。供库存核对和后续补货参考 |
| [calendar.csv](../results/week15/calendar.csv) | 90 天历史加次日的日历属性，`HolidayName` 在非假期留空 |

完整集、训练集和测试集使用同一列顺序，按 `SaleDate` 和 `ProductID` 升序。CSV 使用带 BOM 的 UTF-8 编码。

| 字段 | 定义 |
| --- | --- |
| `SaleDate`、`ProductID` | 自然日和商品 ID，组成唯一键 |
| `SKU`、`ProductName` | 项目中的商品编码和名称 |
| `WeekdayNo` | 周一为 1，周日为 7 |
| `IsWeekend` | 自然周六、周日为 1，即使调休也保留 1 |
| `IsHoliday` | 放假区间内为 1 |
| `IsMakeupDay`、`IsWorkday` | 调休上班标志和实际工作日标志。10 月 10 日是周六，两列均为 1 |
| `UnitsSold` | 当日该商品的已成交件数，允许为 0，是要预测的标签 |

## 质量核验

- 原始销售明细共 2,228 行。1,403 张已完成单入账，21 张草稿中的 46 件和 18 张取消单中的 34 件已排除。
- [SQL 验收脚本](../../../analytics/sales/quality_checks.sql)按日调用第 10 周 `dbo.fn_SalesSummary`，对照 540 个商品日，并核对 `InventoryLog` 的实际出库量。[离线测试](../../../tests/analytics/test_sales_exports.py)独立从订单 CSV 重算，检查主键、日期连续、标志、补零、时间拆分和库存平衡。
- 6 个 SKU 均满足“期初库存 + 入库件数 − 成交件数 = 期末库存”。例如可口可乐为 27 + 631 − 645 = 13 瓶，预警下限为 20 瓶。
- 日期维度没有重叠。假期只出现在训练期，本次测试集无法单独验证节假日预测效果。第 16 周若使用滞后销量，须只读取目标日期之前已知的记录。

## 复现与后续读取

按[项目首页](../../../README.md)安装依赖，在仓库根目录打开 PowerShell。使用可以创建 SQL Server 实验库的 Windows 账号。生成、核验和清理临时库均由程序完成。默认结果写入 `output/week15/`，如不同版本的文件已存在，可用 `--output` 指定新目录。

```powershell
.\.venv\Scripts\python.exe -m analytics.sales.build --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m pytest tests/analytics/test_sales_exports.py -q
```

如需第一次建立可供第 16、17 周继续使用的持久实验库，运行以下命令。同名库已存在会停止，复用当前库时无需再建。程序不修改 Web 应用连接设置。

```powershell
.\.venv\Scripts\python.exe -m analytics.sales.build --server ".\SQLEXPRESS" --keep-database
sqlcmd -S ".\SQLEXPRESS" -E -C -b -d CampusStoreDB_W7_Week15 -f 65001 -i analytics/sales/quality_checks.sql
```

[入口程序](../../../analytics/sales/build.py)按顺序执行[日历与范围](../../../analytics/sales/calendar.sql)、[合成计划](../../../analytics/sales/history.py)、[单据入库与结算](../../../analytics/sales/load_history.sql)、[日销量汇总](../../../analytics/sales/feature_dataset.sql)、[只读核验](../../../analytics/sales/quality_checks.sql)及[导出](../../../analytics/sales/export.py)。[质量记录](../results/week15/quality.json)包含所有 CSV 的 SHA-256 摘要。

数据库 `CampusStoreDB_W7_Week15` 内，`analytics.DatasetInfo` 保存版本和完整集摘要，`analytics.DailySales` 保存固定快照并多一列 `SplitName`，取值为 `train` 或 `test`。`analytics.v_DailySales` 是按源表重新计算的视图。次日日期属性在 `analytics.SalesCalendar` 中，实际补货时再读取 `dbo.Inventory.Quantity` 和 `MinQuantity`。
