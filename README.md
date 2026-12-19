# 校园小卖部进销存系统

数据库系统实验课程 · 第 1–17 周 v3.0 整合项目及会员积分扩展

## 1. 项目范围

系统管理单个校园小卖部的商品、供应商、库存、采购单和销售单。销售结算和采购入库都会更新库存、记录流水，可通过订单编号核对每次变化。

| 角色 | 可完成的操作 |
| --- | --- |
| 顾客 | 浏览和筛选商品、维护购物车、提交或取消订单、查看自己的订单、积分余额及明细 |
| 店员 | 查看库存、开单、受理顾客订单、结算、查看销售统计 |
| 管理员 | 管理商品、盘点库存、处理采购入库、按预警生成补货草稿、查询流水和采购统计、核对并调整会员积分 |

会员保留原折扣，每单折后实付满 1 元积 1 分，结算后到账，暂不参与抵扣。支付方式仅作记录。销量预测和预测驱动的补货通过独立实验库运行。详细操作见[用户手册](docs/user-manual.md)，各周成果见[课程索引](coursework/README.md)。

## 2. 运行环境

- Windows、PowerShell、Python 3.10 及以上，建议使用 3.13 或 3.14。Flask、pyodbc 等依赖见[锁定清单](requirements-lock.txt)。
- SQL Server Developer 或 Express，安装 Microsoft ODBC Driver 18 for SQL Server。首次建库及隔离测试使用具备建库权限的 Windows 账号。
- 基础 SQL 和迁移验证另需支持 `-No` 参数的 `sqlcmd`。浏览器验收另需 Playwright Chromium。

以下命令均从仓库根目录执行。Express 示例使用 `.\SQLEXPRESS`，默认实例将其替换为 `.`。

## 3. 整体链路

```text
浏览器页面 → Flask 路由 → 业务校验 → 参数化查询与存储过程 → SQL Server
  顾客提交订单 → 店员结算 → 核算折扣 → 扣库存、写流水、完成订单并发放积分
  管理员建采购单或按预警补货 → 确认入库 → 加库存、写流水、采购单收货
自然语言问题 + 表结构 → 两轮提示及 SQL → 复核 → 隔离库执行 → 参考结果比较
合成订单 → 商品日销量 → 按时间切分 → 一元回归 → 预测与建议 → 采购入库 → 反馈与流水
```

提交购物车不预扣库存。数据库在结算时检查库存，按商品编号顺序更新。任何一项失败，整个业务事务回滚。详见[架构与权限](docs/architecture.md)、[调用示例与限制](docs/operations.md)、[API](docs/api.md)和[数据字典](docs/data-dictionary.md)。

| 目录 | 内容 |
| --- | --- |
| [app/](app/) | 页面、路由、业务逻辑、数据访问与异常处理 |
| [database/](database/README.md) | 表结构、历史迁移、视图、角色、函数、过程、触发器与事务 |
| [analytics/](analytics/) | 自然语言转 SQL、合成历史订单、按日销量、一元线性回归、预测入库与反馈 |
| [tools/](tools/) · [tests/](tests/) | 部署与打包工具、应用测试、数据库验证、双会话实验 |
| [docs/](docs/) | 系统文档及 [ER 图](docs/er/final-er.png)（[可编辑源文件](docs/er/final-er.drawio)） |
| [coursework/](coursework/README.md) | 各阶段的设计、报告、分工、AI 记录和验收证据 |
| [submissions/](submissions/README.md) | 原始提交包及校验值 |

## 4. 复现步骤

### 安装和建库

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m tools.setup_database --server ".\SQLEXPRESS" --database CampusStoreDB_W7_Lab
.\.venv\Scripts\python.exe -m tools.doctor --server ".\SQLEXPRESS"
```

初始化仅用于新库。它从冻结的 v0.1 SQL 建立独立副本，完成迁移并写入 `instance/settings.json`。如果同名库已存在，工具会拒绝覆盖。旧版 Web 库需按[升级步骤](database/README.md)先安装积分扩展，已升级的库可直接启动。新建第二个库请另选 `CampusStoreDB_W7_` 开头的库名，先保留原本机配置。部署顺序和旧库升级见[数据库说明](database/README.md)。

### 启动和体验

```powershell
.\.venv\Scripts\python.exe -m app --port 5070
```

打开 [本机应用](http://127.0.0.1:5070)。演示账号 `admin`、`staff`、`customer`、`customer2` 的本地实验密码均为 `Campus2026!`。先用 `customer` 加购并提交，再用 `staff` 对同一张待受理订单结算。回到 `customer` 的“我的积分”核对结算奖励。最后用 `admin` 在“会员积分”按账号查询或调账，详细演示见[积分操作手册](docs/user-manual.md#会员积分)。还可检查库存和流水，创建采购草稿并确认入库。

### 第四阶段实验

**自然语言转 SQL。** [两轮对照页](coursework/phase4/results/nl2sql-selected/comparison.html)可离线打开。以下命令读取已保存的题干、模板、模型答卷、复核和评分，核对 27 题，重建展示的 15 题。[阶段索引](coursework/phase4/README.md)列出模型调用、人工审核、隔离执行和评分的完整步骤。重新调用模型才需要密钥并可能产生费用。

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m analytics.nl2sql.selection
```

**销量预测与补货。** 在 CPython 3.14 环境使用以下命令。完整[程序结构、输入输出和验收步骤](coursework/phase4/README.md)及[实验报告](coursework/phase4/report/week17.md)可与[离线演示](coursework/phase4/results/week17/demo.html)对照。

```powershell
& $py -m pip install -r requirements-forecast.txt
& $py -m analytics.sales.build --server ".\SQLEXPRESS" --keep-database
& $py -m analytics.forecast.train_predict --server ".\SQLEXPRESS"
& $py -m analytics.restock.run --server ".\SQLEXPRESS" --prepare
& $py -m analytics.restock.run --server ".\SQLEXPRESS" --date 2026-12-20
```

第 15、16 周在 `CampusStoreDB_W7_Week15` 中构造 90 天历史并写回预测。第 17 周的 `--prepare` 在 `CampusStoreDB_W7_Week17` 中重新生成同一数据并训练两次，便于独立复现最新有效批次入库。已有同名库时跳过对应建库命令。`--date` 同日重复执行不会再次入库。结果分别写到 `output/week15`、`output/week16` 和 `output/week17`，不改 Web 配置。

### 验证和打包

第 17 周验收、含积分扩展的整合打包和独立校验如下。原始[第 17 周提交 b800075](https://github.com/yunf161/DataBase-2026-lab/commit/b80007538fb3607a79f3c617318fba7bb4584f68)保留了加入会员积分前的版本。打包使用 Git 暂存区的完整项目快照，排除本机配置、虚拟环境和输出目录。修改后请先暂存要交付的文件，有同名旧包时用 `--output` 指定新路径。

```powershell
.\.venv\Scripts\python.exe -m tests.analytics.verify_restock --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m tools.package_v3 --output output/v3.0-member-points.zip
.\.venv\Scripts\python.exe -m tools.package_v3 --verify output/v3.0-member-points.zip
```

以下命令用于前几阶段的应用验证及 v2.0 打包。另开 PowerShell 窗口。自动化验证使用独立临时库，结束后清理测试库。新结果写入 `output/`，历史记录保留在 `coursework/`。

```powershell
.\.venv\Scripts\python.exe -m tools.verify_database --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m tools.verify_concurrency --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m tools.verify_application --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m tools.package
.\.venv\Scripts\python.exe -m tools.verify_package --server ".\SQLEXPRESS"
```

只运行集成测试时给 `tools.verify_application` 加 `--skip-browser`。新包默认写入 `output/v2.0-week13.zip`，重复打包请使用新的 `--output-root` 并把对应的 `--zip` 和 `--output` 传给验证程序。分阶段步骤见[数据库原型](coursework/phase1/README.md)、[规范化与应用](coursework/phase2/README.md)、[事务与并发](coursework/phase3/README.md)。
