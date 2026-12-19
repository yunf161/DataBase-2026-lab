# 校园小卖部进销存系统

数据库系统实验课程 · v2.0 应用及第 14–16 周数据分析实验

## 1. 项目范围

系统管理单个校园小卖部的商品、供应商、库存、采购单和销售单。销售结算和采购入库都会更新库存、记录流水，可通过订单编号核对每次变化。

| 角色 | 可完成的操作 |
| --- | --- |
| 顾客 | 浏览和筛选商品、维护购物车、提交或取消订单、查看自己的订单 |
| 店员 | 查看库存、开单、受理顾客订单、结算、查看销售统计 |
| 管理员 | 管理商品、盘点库存、处理采购入库、按预警生成补货草稿、查询流水和采购统计 |

顾客账号下单享会员折扣。现版本只记录支付方式，未接入真实支付和会员积分。销量预测在独立实验库中运行。详细操作见[用户手册](docs/user-manual.md)，各周成果见[课程索引](coursework/README.md)。

## 2. 运行环境

- Windows、PowerShell、Python 3.10 及以上，建议使用 3.13 或 3.14。Flask、pyodbc 等依赖见[锁定清单](requirements-lock.txt)。
- SQL Server Developer 或 Express，安装 Microsoft ODBC Driver 18 for SQL Server。首次建库及隔离测试使用具备建库权限的 Windows 账号。
- 基础 SQL 和迁移验证另需支持 `-No` 参数的 `sqlcmd`。浏览器验收另需 Playwright Chromium。

以下命令均从仓库根目录执行。Express 示例使用 `.\SQLEXPRESS`，默认实例将其替换为 `.`。

## 3. 整体链路

```text
浏览器页面 → Flask 路由 → 业务校验 → 参数化查询与存储过程 → SQL Server
  顾客提交订单 → 店员结算 → 核算折扣 → 扣库存、写流水、订单完成
  管理员建采购单或按预警补货 → 确认入库 → 加库存、写流水、采购单收货
```

提交购物车不预扣库存。数据库在结算时检查库存，按商品编号顺序更新。任何一项失败，整个业务事务回滚。详见[架构与权限](docs/architecture.md)、[调用示例与限制](docs/operations.md)、[API](docs/api.md)和[数据字典](docs/data-dictionary.md)。

| 目录 | 内容 |
| --- | --- |
| [app/](app/) | 页面、路由、业务逻辑、数据访问与异常处理 |
| [database/](database/README.md) | 表结构、历史迁移、视图、角色、函数、过程、触发器与事务 |
| [analytics/](analytics/) | 自然语言转 SQL、合成历史订单、按日销量、一元线性回归与补货建议 |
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

初始化仅用于新库。它从冻结的 v0.1 SQL 建立独立副本，完成迁移并写入 `instance/settings.json`。如果同名库已存在，工具会拒绝覆盖。已有配置可跳过建库直接启动。新建第二个库请另选 `CampusStoreDB_W7_` 开头的库名，先保留原本机配置。部署顺序和旧库升级见[数据库说明](database/README.md)。

### 启动和体验

```powershell
.\.venv\Scripts\python.exe -m app --port 5070
```

打开 [本机应用](http://127.0.0.1:5070)。演示账号 `admin`、`staff`、`customer`、`customer2` 的本地实验密码均为 `Campus2026!`。先用 `customer` 加购并提交，再用 `staff` 对同一张待受理订单结算。最后用 `admin` 检查库存和流水，创建采购草稿并确认入库。

### 第四阶段实验

第 14 周可直接打开[两轮 SQL 对照页](coursework/phase4/results/nl2sql-selected/comparison.html)，[阶段索引](coursework/phase4/README.md)列出原始答卷和复现方法。第 15 周使用独立 SQL Server 副本生成小卖部 90 天的[销量数据集](coursework/phase4/report/week15.md)，不修改 Web 应用配置。

```powershell
.\.venv\Scripts\python.exe -m analytics.sales.build --server ".\SQLEXPRESS"
```

默认导出到 `output/week15/` 并清理副本。首次需要留库供后续预测使用时追加 `--keep-database`，生成 `CampusStoreDB_W7_Week15`，同名库已存在时不会覆盖。

第 16 周从上述持久库按商品预测次日销量，写回运行批次、预测结果与补货建议。以下命令使用经验证的 CPython 3.14 环境。每次运行追加独立批次，结果导出到 `output/week16/`，不改变库存。详见[预测报告与验收命令](coursework/phase4/report/week16.md)。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-forecast.txt
.\.venv\Scripts\python.exe -m analytics.forecast.train_predict --server ".\SQLEXPRESS"
```

### 验证和打包

另开 PowerShell 窗口。自动化验证使用独立临时库，结束后清理测试库。新结果写入 `output/`，历史记录保留在 `coursework/`。

```powershell
.\.venv\Scripts\python.exe -m tools.verify_database --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m tools.verify_concurrency --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m tools.verify_application --server ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m tools.package
.\.venv\Scripts\python.exe -m tools.verify_package --server ".\SQLEXPRESS"
```

只运行集成测试时给 `tools.verify_application` 加 `--skip-browser`。新包默认写入 `output/v2.0-week13.zip`，重复打包请使用新的 `--output-root` 并把对应的 `--zip` 和 `--output` 传给验证程序。分阶段步骤见[数据库原型](coursework/phase1/README.md)、[规范化与应用](coursework/phase2/README.md)、[事务与并发](coursework/phase3/README.md)。
