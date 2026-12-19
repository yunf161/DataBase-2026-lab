# 第一阶段 · v0.1 数据库原型

[业务边界和角色](design/week1-business.md) · [关系模式与样例](design/week2-schema.md) · [实验报告](report/第一阶段实验报告.docx) · [分工](report/小组分工.md) · [AI 记录](ai_log/)

校园小卖部由管理员维护商品，采购员建单并确认到货，收银员完成销售。采购入库增加库存，销售完成扣减库存，两类操作都留下库存流水。第一阶段用数据库角色和过程限制操作范围。

## 从空库复现

在仓库根目录打开 Windows PowerShell，确认实例正在运行、`sqlcmd` 可用、Windows 账号有建库权限。默认实例请用 `.` 替换 `.\SQLEXPRESS`。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\database\Verify-CampusStore.ps1 -ServerInstance ".\SQLEXPRESS"
```

[验证脚本](../../tests/database/Verify-CampusStore.ps1)创建独立的随机数据库，执行下列操作，完成后清理该库。

1. 按顺序运行[建库建表](../../database/schema/01_create_campus_store_database.sql)、[业务过程](../../database/procedures/02_business_procedures.sql)、[对象检查](../../tests/database/04_verify.sql)和[样例装载](../../database/seed/03_sample_data.sql)。
2. 建立[视图](../../database/views/view.sql)，检查[约束](../../database/schema/constraint.sql)，两次运行 [CRUD](../../database/queries/crud.sql) 检查演示能否重复执行。
3. 设置[角色](../../database/security/role.sql)，检查正常和越权操作，执行[多表查询](../../database/queries/query.sql)、[非法数据用例](../../tests/database/negative_cases.sql)及订单状态保护验证。

对照[历史截图](results/)检查建库、CRUD、视图、约束和角色测试。[冻结 SQL](../../database/migrations/baseline_v0.1/)专供后续版本迁移。需要逐字复现历史提交时，使用[原始第一阶段包](../../submissions/v0.1-week4.zip)内的说明与脚本。
