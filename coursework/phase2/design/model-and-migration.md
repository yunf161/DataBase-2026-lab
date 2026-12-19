# 关系模型、规范化与迁移验证

## ER 图

**第三阶段最终版**　[查看完整 ER 图（PNG）](../../../docs/er/final-er.png) · [放大查看（SVG）](../../../docs/er/final-er.svg) · [下载可编辑源文件（draw.io，两页）](../../../docs/er/final-er.drawio)

最终图覆盖 10 张核心业务表、2 张应用表和 1 张库存审计表。上下两部分的同名表是同一实体。第十三周并发实验的辅助表不计入业务模型。

- [销售单折扣](../../../database/procedures/procedure.sql) `SaleOrder.DiscountRate` 为 `decimal(5,4)`，范围为 0 到 1。历史人工优惠订单可为空，优惠金额保存在 `DiscountAmount`。
- [库存审计](../../../database/triggers/trigger.sql) 绿色虚线表示触发器写入。插入、删除库存行或更改数量、预警下限时，触发器逐行记录变化。审计表中的商品、员工和账号编号没有外键约束，删除库存行后仍可查看历史记录。

**历史版本**

下图是第 6 周的 v1.0 ER 图（基于第 5 周布局；黄色为第 6 周修改的实体，蓝色虚线为新增的外键联系）。可下载[第 6 周源文件](normalization/week6-er.drawio)，或查看[第 5 周 v0.1 图](er/README.md)。

![v1.0 ER 图](normalization/week6-er.png)

主要联系（`a / b`：给定左端一行可对应右端 a 行，反向对应 b 行）：

| 联系 | 基数 | 实现 |
| --- | --- | --- |
| 分类 → 子分类（R01） | 0..N / 0..1 | `ParentID` 可空外键，触发器拒绝环 |
| 分类 → 商品（R02） | 0..N / 1..1 | `Product.CategoryID` 非空外键 |
| 供应商、员工 → 采购单（R03、R04） | 0..N / 1..1 | 采购单必有供应商和经办员工 |
| 采购单/销售单 → 明细（R05、R08） | 0..N / 1..1 | 草稿可无明细，确认或结算时必须至少一行；同一商品一单一行（`UNIQUE(订单ID, ProductID)`） |
| 商品 → 采购明细/销售明细（R06、R09） | 0..N / 1..1 | 订单与商品是 M:N，由明细表拆成两个 1:N |
| 商品 → 库存（R10） | 业务目标 1..1，库内实际 0..1 | `Inventory.ProductID` 既是主码又是外键；触发器在新增商品时补零库存 |
| 商品 → 库存流水（R11） | 0..N / 1..1 | 外键 |
| 员工 → 库存流水（R12） | 0..N / 0..1 | 经办员工可空 |
| 采购单 → 库存流水（R14，第 6 周新增） | 0..N / 0..1 | `InventoryLog.PurchaseID` 可空外键 |
| 销售单 → 库存流水（R15，第 6 周新增） | 0..N / 0..1 | `InventoryLog.SaleID` 可空外键 |

第 5 周曾拟议“会员”实体（R13），第 6 周按当时“不保存顾客身份”的业务边界取消，没有增加空壳表。第 7—9 周为网页登录和订单归属新增 `app.AppUser`、`app.SaleOwner`（含 `SubmittedAt`），不改变核心十表；最终关系见[应用层 ER 补充图](application/app-er.md)和[应用及第三阶段数据字典](../../../docs/data-dictionary.md)。

![最终应用层 ER 补充图](application/app-er.png)

## 依赖分析

函数依赖 `X → Y` 来自业务规则和约束，不是从样例数据猜出来的。

| 关系 | 候选码 | 主要函数依赖 |
| --- | --- | --- |
| Category / Supplier / Employee | 代理码、业务编号（如 CategoryCode） | 两个候选码分别决定全部属性 |
| Product | ProductID；SKU | 两个候选码决定全部属性；`Barcode` 可空，只在非空子集内唯一，不是码 |
| Inventory | ProductID | ProductID → Quantity, MinQuantity, UpdatedAt |
| PurchaseOrder / SaleOrder | ID；单号 | 候选码决定全部属性；SaleOrder 另有 (TotalAmount, DiscountAmount) → PayableAmount |
| PurchaseItem / SaleItem | 明细 ID；(订单 ID, ProductID) | 复合候选码决定全部属性；(Quantity, UnitCost/UnitPrice) → LineAmount |
| InventoryLog | LogID | LogID → 全部属性；(BeforeQuantity, ChangeQuantity) → AfterQuantity |

注意 `ProductID → SaleItem.UnitPrice` **不是**有效依赖：同一商品在不同订单可以不同价成交，商品当前售价不决定历史成交价。`Inventory.Quantity` 与订单总额还有“跨关系维护规则”：库存是已生效流水的当前快照，订单总额等于明细之和，它们靠事务维护，不是单表内的函数依赖。

## 更新异常

用一张教学宽表 `SaleFactWide(SaleNo, SaleTime, EmployeeNo, EmployeeName, SKU, ProductName, CategoryCode, CategoryName, Quantity, UnitPrice)`（一单一商品一行，码为 `(SaleNo, SKU)`）说明为什么要拆表。其中 SaleNo → SaleTime, EmployeeNo；SKU → ProductName, CategoryCode；EmployeeNo → EmployeeName；CategoryCode → CategoryName，这些依赖的决定因素都不是码，只满足 1NF。

| 异常 | 宽表中的表现 | 拆表后 |
| --- | --- | --- |
| 插入异常 | 没有任何销售记录的新商品、新员工、新分类无处可存 | 商品、员工、分类各有自己的表，可单独录入（新增商品由触发器补零库存） |
| 修改异常 | 分类改名要改每一条用过它的销售行，漏改就不一致 | 分类名只存在 `Category` 一行，商品用外键引用 |
| 删除异常 | 删掉某商品唯一的销售行，商品资料也随之丢失 | 删明细不影响商品；有交易引用的商品不能删，只能停用 |

现有 10 张表已经是独立实体，上述异常在实体之间不会出现；仍然存在的冗余是库存数量、订单总额、行金额和流水前后值，它们靠事务、触发器、计算列和 CHECK 约束维护（见 7.4）。

## 范式判断

1NF：字段原子。2NF：明细表虽有复合候选码 `(订单 ID, ProductID)`，数量和成交价不部分依赖其真子集，满足。3NF 要求每个非平凡依赖 `X → A` 的 X 是超码或 A 是主属性。

| 表 | 去掉派生字段后的基础属性关系 | 含计算列/审计字段的完整物理关系 | 处理 |
| --- | --- | --- | --- |
| Category、Supplier、Employee、Product、Inventory、PurchaseOrder | 3NF | 3NF | 保留；订单总额、库存快照作为受控的跨关系冗余 |
| PurchaseItem | 3NF（去掉 LineAmount） | **不满足**：(Quantity, UnitCost) → LineAmount，决定因素不是超码 | 保留持久化计算列，数据库计算，不能人为写入 |
| SaleOrder | 3NF（去掉 PayableAmount） | **不满足**：(TotalAmount, DiscountAmount) → PayableAmount | 保留计算列 |
| SaleItem | 3NF（去掉 LineAmount） | **不满足**：(Quantity, UnitPrice) → LineAmount | 保留成交价和计算列 |
| InventoryLog | 3NF（去掉 AfterQuantity） | **不满足**：(BeforeQuantity, ChangeQuantity) → AfterQuantity | 保留前后值作为审计，CHECK 约束校验 |

结论：基础业务属性关系在所列依赖下达到 3NF；**完整物理关系不能说十表全部达到 3NF**——计算列和审计前后值是有意保留的“受控反规范化”，换来查询简单、审计可追溯、不必每次扫描全部明细或流水，代价由事务、锁、触发器和 CHECK 来保证一致。

## 分解方案

宽表 `SaleFactWide` 按依赖逐步分解为 5 个关系，每个依赖都落在某个子关系内：

```mermaid
erDiagram
    EmployeeDemo ||--o{ SaleOrderDemo : "EmployeeNo"
    CategoryDemo ||--o{ ProductDemo : "CategoryCode"
    ProductDemo ||--o{ SaleItemDemo : "SKU"
    SaleOrderDemo ||--o{ SaleItemDemo : "SaleNo"
    EmployeeDemo {
        string EmployeeNo PK
        string EmployeeName
    }
    CategoryDemo {
        string CategoryCode PK
        string CategoryName
    }
    ProductDemo {
        string SKU PK
        string ProductName
        string CategoryCode FK
    }
    SaleOrderDemo {
        string SaleNo PK
        datetime SaleTime
        string EmployeeNo FK
    }
    SaleItemDemo {
        string SaleNo PK,FK
        string SKU PK,FK
        int Quantity
        decimal UnitPrice
    }
```

依次提取员工、分类、商品、订单头时，每一步分解的公共属性（EmployeeNo、CategoryCode、SKU、SaleNo）都决定被提取关系的全部属性，满足二元无损连接条件，逐次无损则整体无损；各依赖在对应子关系内直接保持，明细表的组合码依赖也保留。这是设计层面的证明，有限样例连接成功不能替代它。

**实际的迁移改造**不是继续拆表，而是修正一处真实缺陷：v0.1 的 `InventoryLog.BusinessNo` 是普通文本，数据库不能保证它指向真实订单。第 6 周把它替换为 `PurchaseID`、`SaleID` 两个可空外键，并用检查约束 `CK_InventoryLog_Source` 保证来源类型互斥且与 `ChangeType` 匹配，`CK_InventoryLog_Direction` 保证入库为正、出库为负；视图 `v_inventory_log_detail` 用 LEFT JOIN 把业务单号还原出来，完整流水仅管理员可读。

| ChangeType | PurchaseID | SaleID | ChangeQuantity |
| --- | --- | --- | --- |
| PURCHASE_IN / PURCHASE_RETURN | 必填 | 必须空 | 入库正、退货出库负 |
| SALE_OUT / SALE_RETURN | 必须空 | 必填 | 出库负、退货入库正 |
| STOCKTAKE_IN / STOCKTAKE_OUT | 必须空 | 必须空 | 入库正、出库负 |

## 为什么不机械拆表

对已经是独立实体的 10 张表继续拆分，只会增加连接和事务复杂度而得不到更少的异常；有计算列的表要拆，就得把“数量×单价”之类的结果搬到别处，反而要靠应用代码去同步。因此取舍是：不拆表，证明现有划分合理，保留有维护措施的冗余，只修复确实缺少约束的来源引用。

## 迁移与回归

迁移脚本在 `database/migrations/v0.1_to_v1.0/`：`baseline.sql`（迁移前采集基线）→ `migration.sql`（迁移）→ `regression.sql`（回归）。它们**只能在名称为 `CampusStoreDB_W6_*` 的 v0.1 数据库副本上运行**，会拒绝正式库和其他名称；迁移只能执行一次，重复迁移会被拒绝（错误 51610）。

**方式一：自动隔离验证（推荐）**。脚本从冻结的 v0.1 建一个随机命名的临时库，完成基线、迁移、回归和专项验证，结束后只删除自己创建的库：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tests\migration\Verify-Week6Migration.ps1 -ServerInstance "."
```

`-NoProfile -ExecutionPolicy Bypass -File` 的写法不受本机脚本执行策略影响，Windows PowerShell 5.1 即可运行（`.ps1` 文件带 UTF-8 BOM）。

**方式二：手工在副本上运行**。先在 SSMS 把 v0.1 的备份还原成新副本（如 `CampusStoreDB_W6_Group1`；副本已有结构和数据，不要再运行固定库名的 01 建库和 03 样例脚本），然后：

```powershell
sqlcmd -S . -E -No -b -f 65001 -d CampusStoreDB_W6_Group1 -i database\migrations\v0.1_to_v1.0\baseline.sql
sqlcmd -S . -E -No -b -f 65001 -d CampusStoreDB_W6_Group1 -i database\migrations\v0.1_to_v1.0\migration.sql
sqlcmd -S . -E -No -b -f 65001 -d CampusStoreDB_W6_Group1 -i database\migrations\v0.1_to_v1.0\regression.sql
```

迁移后不能重跑 v0.1 的 `02_business_procedures.sql`，否则会恢复已删除 `BusinessNo` 的写法。

**关键的前后结果**（2026-11-04 本机实际运行，完整输出见 [coursework/phase2/results/migration](../results/migration)）：

| 项目 | 迁移前（baseline） | 迁移后 |
| --- | --- | --- |
| 10 张业务表行数 | 分类 5、供应商 2、员工 3、商品 6、库存 6、采购单 3、采购明细 6、销售单 3、销售明细 5、流水 11 | 与基线差异 0 |
| 已收货采购总额 | 222.00 | 222.00 |
| 已完成销售原价总额 | 44.50 | 44.50 |
| 库存流水来源 | 文本 `BusinessNo`，无外键 | `PurchaseID`/`SaleID` 外键 + 来源、方向 CHECK |
| 业务单号显示 | 直接存储 | `v_inventory_log_detail` 还原，11 行与迁移前一致 |
| 越权与非法数据 | — | 非采购/销售角色读完整流水得错误 229；收银员直接改库存得错误 229；非法外键、来源冲突、方向错误均被拒绝 |
| 回归结果 | — | `regression.sql` 21 项全部通过；订单状态保护 8 项通过；迁移边界 3 项和异常路径清理 1 项通过 |

另有一份只读的[最终回归脚本](../../../tests/database/final_regression.sql)，在最终 W7 库上核对库存与流水、订单金额、销量统计、外键与流水来源、受限角色权限，每项输出预期值和实际值。
