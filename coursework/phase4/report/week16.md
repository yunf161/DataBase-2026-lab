# 第 16 周 · 校园小卖部次日销量预测

[次日预测与建议量](../results/week16/prediction_result.csv) · [测试期逐日对照](../results/week16/test_predictions.csv) · [分商品误差](../results/week16/metrics.csv) · [运行记录](../results/week16/run_history.csv) · [事务验证](../results/week16/transaction_checks.json)

**2026 年 12 月 20 日建议补货 4 种商品，共 28 件。** 该日期是第 15 周合成数据截止日的下一天。第 16 周只写回预测及建议，尚未生成采购单或增加库存。

## 预测结果与计算方法

第 2 批预测基于 6 个商品分别拟合的模型。模型原始值在入库时保留 8 位小数，下表只展示 4 位。实际计算使用入库值，原值小于零时按零处理，向上取整得到备货所用的整数件数。安全库存采用现有 `dbo.Inventory.MinQuantity`，库存取预测写回时的 `Quantity`。两者都随批次保存。

| 商品 | 预测销量 | 向上取整 | 当前库存 | 安全库存 | 建议补货 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 可口可乐 | 5.2368 | 6 | 13 | 20 | **13** |
| 纸巾 | 1.9263 | 2 | 18 | 10 | 0 |
| 矿泉水 | 6.3000 | 7 | 28 | 15 | 0 |
| 薯片 | 4.0184 | 5 | 9 | 8 | **4** |
| 方便面 | 3.2763 | 4 | 4 | 5 | **5** |
| 黑色中性笔 | 1.5947 | 2 | 1 | 5 | **6** |

`建议量 = max(0, 向上取整(max(0, 原始预测)) + 安全库存 − 当前库存)`。例如，可口可乐要覆盖 6 瓶预计销量，并保留 20 瓶安全库存。现有 13 瓶，需补 13 瓶。矿泉水现有 28 瓶，已足够覆盖 7 瓶预计销量和 15 瓶安全库存。

## 数据和模型

```text
第 15 周独立库
  analytics.DatasetInfo + analytics.DailySales + analytics.SalesCalendar
     → 检查版本、摘要、商品日、空值、销量和日历
     → 每个商品分别拟合 LinearRegression
          前 72 天训练 → 后 18 天预测 → 对照实际销量与训练均值
          90 天重训   → 次日已知日型 → 读取 dbo.Inventory
     → SQL Server 保存本次运行、次日预测、库存快照、建议量与测试明细
     → 按 RunID 读回核验并导出
```

[训练入口](../../../analytics/forecast/train_predict.py)直接读取独立库 `CampusStoreDB_W7_Week15`。输入版本为 `campus-20261219-v1`，每个 SKU 连续 90 个自然日，共 540 行。按第 15 周导出顺序和编码重算 SHA-256，与 `DatasetInfo` 比对，并单独检查训练测试分界。销量口径是当日已完成销售订单的明细件数，零销量行也进入拟合。详见[第 15 周数据说明](week15.md)。

[一元线性回归](../../../analytics/forecast/model.py)使用 `销量 = 截距 + 斜率 × 日型指数`。根据校园门店的客流假设，将节假日、普通周末、实际工作日分别编码为 0、1、2。调休上班的周六归为工作日。预测日为星期日，指数为 1。模型只使用预测时已知的日历信息，销量是标签，补货时才读取库存。没有读取次日销量或未来入库计划。

- **测试评价**　每个商品单独使用 9 月 21 日至 12 月 1 日的 72 条记录拟合，随后一次性预测 12 月 2–19 日的 18 条记录。对照方法使用该商品的训练期平均销量，合计验证 108 个商品日。
- **次日预测**　完成测试预测后，用该商品截至 12 月 19 日的 90 条已知记录重新拟合，预测 12 月 20 日。测试模型系数保存在 `EvalIntercept`、`EvalSlope`，正式模型系数保存在 `Intercept`、`Slope`。例如可口可乐的次日预测为 1.76315789 + 3.47368421 × 1 ≈ 5.2368421 件。

## 测试集表现

| 方法 | 平均绝对误差 MAE（件） | 均方根误差 RMSE（件） |
| --- | ---: | ---: |
| 各商品训练期均值 | 2.1690 | 2.7441 |
| 按日型做一元回归 | 1.9531 | 2.4400 |

误差按非负小数预测计算，取整仅用于补货。12 月 2 日可口可乐实际售出 4 瓶，预测 8.9360 瓶，当天误差较大。整体 MAE 下降约 10%，但纸巾的 MAE 从 1.3981 增至 1.4041。完整记录见[108 行实际值与预测值](../results/week16/test_predictions.csv)。

日型指数假定相邻等级的销量增幅相同，同一商品在同类日期会给出相同预测。测试期没有法定假日，无法单独验证假期预测，合成数据的表现也不能直接代表真实门店。

## 写回、重跑和失败验证

[建表脚本](../../../analytics/forecast/prediction.sql)在 `analytics` 架构下建立三张表。`prediction_run` 记录批次、起止时间、预测日、模型版本、日型规则、数据摘要、训练范围、状态与失败原因。`prediction_result` 每批每商品一行，保留原值、非负值、上取整、库存和建议量。`prediction_test` 通过批次和商品关联正式结果，每行记录一天的实际值、预测值与对照基准。

先单独登记 `RUNNING`。6 行正式结果、108 行测试结果与成功状态在同一事务提交。写入失败时回滚，再单独记录 `FAILED` 及原因。运行记录和导出目录均按批次区分。

- **持久实验库**　[批次 1、2](../results/week16/run_history.csv)均成功，逐项对比两次运行的 6 条预测和 108 条测试结果，除编号外完全一致。所附 [第 2 批元数据](../results/week16/prediction_run.csv)与结果表共享同一数据版本。
- **临时验证库**　[验证程序](../../../tests/analytics/verify_forecast.py)在隔离副本模拟提交前中断，确认预测和测试明细均回滚为 0 行。同时模拟数据快照被修改，确认摘要校验阻止训练并记录原因。另检查负预测归零、整数不多进位和库存足够时建议为 0。验证库与持久库的运行编号分别计数。
- **第 17 周接口**　[只读验收 SQL](../../../analytics/forecast/check_prediction.sql)按数据版本、摘要、预测日期、成功状态和商品完整性筛选，按结束时间、运行编号倒序取最新批次。执行补货时还需核对实际业务日期、库存是否变化和单据是否已经处理。

## 复现步骤

在项目根目录使用 PowerShell。验证环境为 Windows、CPython 3.14、SQL Server Express、ODBC Driver 18 和 scikit-learn 1.8.0。沿用项目虚拟环境，先安装[预测依赖](../../../requirements-forecast.txt)。若尚无独立库，先按[第 15 周步骤](week15.md)加 `--keep-database` 建库，已有库无需重建。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-forecast.txt
& $py -m analytics.forecast.train_predict --server ".\SQLEXPRESS"
sqlcmd -S ".\SQLEXPRESS" -E -C -b -d CampusStoreDB_W7_Week15 -f 65001 -i analytics/forecast/check_prediction.sql
```

每次执行会产生新的 RunID，输出写入 `output/week16/run-<RunID>/`。验收命令会显示运行历史、最新有效批次、补货建议及测试明细。下列第一条命令离线复算提交文件。第二条需要本机建库权限，仅在新建的临时库内执行故障测试，结束后自动清理。

```powershell
& $py -m pytest tests/analytics/test_forecast_exports.py -q
& $py -m tests.analytics.verify_forecast --server ".\SQLEXPRESS"
```
