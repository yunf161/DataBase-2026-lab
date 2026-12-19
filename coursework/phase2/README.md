# 第二阶段 · v1.0 规范化、迁移与 Web 应用

[实验报告](report/第二阶段实验报告.docx) · [分工](report/小组分工.md) · [AI 记录](ai_log/) · [应用操作手册](../../docs/user-manual.md)

## 设计与迁移

第 5 周从 10 张原型表反推实体、标识及联系，记录[业务规则](design/er/business-rules.md)和[问题清单](design/er/v0.1-issues.md)。第 6 周将库存流水里的文本单号改为采购单或销售单外键，保留历史成交价和库存快照，分别由明细和事务维护。

![第 6 周数据库 ER 图](design/normalization/week6-er.png)

[可编辑 ER 图](design/normalization/week6-er.drawio) · [函数依赖](design/normalization/functional-dependencies.md) · [更新异常与范式分析](design/normalization/normalization-analysis.md) · [分解方案、无损连接和依赖保持](design/normalization/target-schema.md) · [迁移前后对照](design/model-and-migration.md)

## 项目结构与运行

```text
app/templates 和 app/static  →  app/routes.py
                                  ↓
                            app/services.py
                                  ↓
                 app/repositories.py 和 app/database.py
                                  ↓
           SQL Server 业务表、视图、过程、约束与数据库角色
```

需要 Windows、SQL Server、ODBC Driver 18、sqlcmd、Python 3.10 以上。在项目根目录按[安装步骤](../../README.md)创建虚拟环境并装好依赖。先在独立副本运行[迁移脚本](../../database/migrations/v0.1_to_v1.0/migration.sql)与[回归脚本](../../database/migrations/v0.1_to_v1.0/regression.sql)，再初始化应用库。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\migration\Verify-Week6Migration.ps1 -ServerInstance ".\SQLEXPRESS"
.\.venv\Scripts\python.exe -m tools.setup_database --server ".\SQLEXPRESS" --database CampusStoreDB_W7_Stage2Demo
.\.venv\Scripts\python.exe -m app --port 5070
```

建库命令只在首次运行时执行，现有同名库会被拒绝。当前代码在迁移后还会安装第 10–12 周脚本。严格重现第 9 周版本时请解压 [v1.0 原包](../../submissions/v1.0-final.zip)并使用其自带说明。

## 验收

打开 [Web 系统](http://127.0.0.1:5070)，演示密码均为 `Campus2026!`。用 `customer` 加购并提交，`staff` 核对订单和结算，`admin` 检查库存、采购和流水。验证未登录、越权、重复 SKU、库存不足等错误。详见[应用层 ER 图](design/application/app-er.md)、[权限与异常](../../docs/architecture.md)、[迁移结果](results/migration/key-results.md)、[第 7 周](results/week7/)和[第 8 周](results/week8/)的截图与记录。

当前应用验收命令为 `python -m tools.verify_application --server ".\SQLEXPRESS"`，需在已安装依赖及 Chromium 的虚拟环境中执行。
