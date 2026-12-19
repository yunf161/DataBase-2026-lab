# 数据字典：应用架构与第三阶段增量

第三阶段实体见[原 ER 图](er/final-er.svg)，含积分的关系见[扩展关系图](architecture.md#新增关系)。第 7–9 周的关系演进见[应用层 ER 补充图](../coursework/phase2/design/application/app-er.md)。

十张核心业务表的字段见[第二周关系模式](../coursework/phase1/design/week2-schema.md)和[v1.0 数据字典](../coursework/phase2/design/normalization/data-dictionary.md)，
第三阶段新增的业务字段和审计表见下文。`app` 架构由 [database/migrations/application/01_accounts_orders.sql](../database/migrations/application/01_accounts_orders.sql) 创建，
第九周增量 [database/migrations/application/03_order_workflow.sql](../database/migrations/application/03_order_workflow.sql) 只在 `app.SaleOwner` 上增加 `SubmittedAt` 并重建视图和过程。
这两份脚本只能在名称为 `CampusStoreDB_W7_*` 的库上运行。

## app.AppUser

应用账号，与员工表分开：员工是经营职责，账号是登录身份。顾客没有员工记录。

| 字段 | 类型 | 空值 | 键/约束 | 含义 |
| --- | --- | --- | --- | --- |
| UserID | bigint identity | 否 | PK | 账号编号，不等同于 EmployeeID |
| Username | varchar(40) | 否 | UNIQUE | 登录用户名 |
| PasswordHash | varchar(255) | 否 |  | Werkzeug 带盐的 scrypt 哈希，不保存明文 |
| DisplayName | nvarchar(50) | 否 |  | 页面显示名称 |
| RoleName | varchar(20) | 否 | `CK_AppUser_Role` | `ADMIN`、`STAFF` 或 `CUSTOMER` |
| EmployeeID | bigint | 是 | FK → dbo.Employee；非空时唯一（过滤唯一索引 `UX_AppUser_Employee`） | 员工账号必填，顾客必须为空（由 `CK_AppUser_Role` 保证） |
| Status | bit | 否 | 默认 1 | 1 启用、0 停用；每次请求都会重新核对 |
| CreatedAt | datetime2(0) | 否 | 默认 `SYSDATETIME()` | 创建时间 |

`app.AppUser` 只有 `WebAuth` 可以 `SELECT`；`WebAdmin`、`WebStaff`、`WebCustomer` 被显式 `DENY SELECT`。

## app.SaleOwner

订单归属，一张订单至多一个归属；第七周之前的旧订单没有归属行，不猜测归属。

| 字段 | 类型 | 空值 | 键/约束 | 含义 |
| --- | --- | --- | --- | --- |
| SaleID | bigint | 否 | PK，FK → dbo.SaleOrder | 订单编号 |
| UserID | bigint | 否 | FK → app.AppUser；索引 `IX_SaleOwner_User(UserID, SaleID)` | 创建订单的账号，由后端从会话取得 |
| CreatedAt | datetime2(0) | 否 | 默认 `SYSDATETIME()` | 创建时间 |
| SubmittedAt | datetime2(0) | 是 | 第九周新增，无默认值 | 顾客提交订单的时间。空：仍在购物车（或员工自己的草稿）；非空：已提交、待店员受理。只由 `app.SubmitSale` 写入，提交后顾客不能再修改明细 |

`SubmittedAt` 不是订单状态：`dbo.SaleOrder.Status` 仍只有 `DRAFT`、`COMPLETED`、`CANCELLED`。升级脚本用 `IF COL_LENGTH(...) IS NULL ALTER TABLE ... ADD`，可重复执行；已有订单的该列为 NULL。

## dbo.SaleOrder 新增字段

| 字段 | 类型 | 空值 | 约束 | 含义 |
| --- | --- | --- | --- | --- |
| DiscountRate | decimal(5,4) | 是 | CK_SaleOrder_DiscountRate，非空时取值 0 至 1，无默认值 | 订单结算时写入实际折扣率。历史人工优惠订单保留 NULL 及原有 DiscountAmount。已结束订单的折扣不可修改 |

脚本见 [database/procedures/procedure.sql](../database/procedures/procedure.sql) 和[订单完成事务](../database/transactions/order_transaction.sql)。

## dbo.InventoryAudit

| 字段 | 类型 | 空值 | 约束与含义 |
| --- | --- | --- | --- |
| AuditID | bigint IDENTITY | 否 | 主键 |
| ProductID | bigint | 否 | 商品历史编号 |
| OperationType | varchar(12) | 否 | CK_InventoryAudit_Type，取 INSERT、INCREASE、DECREASE、MODIFY、DELETE |
| BeforeQuantity、AfterQuantity | int | 是 | 变更前后库存。新增时无前值，删除时无后值 |
| ChangeQuantity | int | 否 | 数量变化。只修改预警下限时为 0 |
| BeforeMinQuantity、AfterMinQuantity | int | 是 | 变更前后预警下限 |
| OperatorEmployeeID、AppUserID | bigint | 是 | 经办员工和 Web 账号历史编号。某些 SQL 操作没有关联身份 |
| DatabaseUser、LoginName | sysname | 否 | 触发时的数据库用户和原始登录名 |
| OperatedAt | datetime2(3) | 否 | DF_InventoryAudit_OperatedAt，默认 SYSDATETIME() |

索引 IX_InventoryAudit_Product 按 ProductID、AuditID 建立，便于查询商品审计。商品、员工和账号编号均无外键，供历史追溯。库存数据变更与审计记录具有相同事务边界。定义见[库存审计触发器](../database/triggers/trigger.sql)。

## 视图

| 视图 | 使用者 | 说明 |
| --- | --- | --- |
| app.v_Catalog | 三角色 | 商品与库存数量；顾客只看到商品和分类都启用的商品 |
| app.v_Categories | 三角色 | 启用分类 |
| app.v_CategoryScope | 三角色 | 分类与其自身及全部子孙分类的对应关系，用于按分类查询商品（第九周） |
| app.v_Cashiers | 三角色 | 启用且职责为收银或管理员的员工编号，供顾客订单指派 |
| app.v_Inventory | 管理员、店员 | 库存数量、预警下限和 `stock_status` |
| app.v_OrderAccess | 三角色 | 订单可见性：管理员/店员看全部，其他身份按会话中的 `WebUserID` 过滤；已完成订单才返回 `payable_amount`；含 `submitted_at` 和 `is_customer_order`（第九周） |
| app.v_OrderItems | 三角色 | 订单明细，通过 `v_OrderAccess` 再次过滤 |
| app.v_InventoryLog | 管理员 | 库存流水，来自 `dbo.v_inventory_log_detail`（第九周） |
| app.v_Suppliers | 管理员 | 启用的供应商（第八周） |
| app.v_PurchaseOrders | 管理员 | 采购单及明细合计（第八周） |
| app.v_PurchaseItems | 管理员 | 采购明细（第八周） |
| app.v_DailySales | 管理员、店员 | 每日已完成销售汇总，封装第一阶段的 `dbo.v_daily_sales`（第九周） |
| app.v_ProductSales | 管理员、店员 | 商品销量与销售额，封装 `dbo.v_product_sales` 并补分类名（第九周） |
| app.v_SupplierPurchases | 管理员 | 供应商已入库采购汇总，封装 `dbo.v_supplier_purchases`（第九周） |

## 过程

| 过程 | 角色 | 说明 |
| --- | --- | --- |
| app.CreateSaleDraft | 三角色 | 新建草稿并写归属 |
| app.WriteSaleItem / DeleteSaleItem / UpdateSaleDraft | 三角色 | 草稿明细和支付信息；提交后顾客不能再改（错误 51811） |
| app.CancelSaleDraft | 三角色 | 取消草稿 |
| app.DeleteUnusedProduct | 管理员 | 安全删除无库存、无引用的商品 |
| app.SubmitSale | 顾客 | 提交订单（第九周） |
| app.SettleSale | 管理员、店员 | 结算，第三阶段调用 `dbo.usp_CompleteOrder` |
| app.AdjustInventory | 管理员 | 调用 `dbo.usp_AdjustInventory` 盘点并写流水，支持修正旧版超限余额 |
| app.CreatePurchaseDraft / WritePurchaseItem / DeletePurchaseItem / CancelPurchaseDraft | 管理员 | 采购草稿和明细维护（第八周） |
| app.ConfirmPurchase | 管理员 | 确认入库，第三阶段调用 `dbo.usp_ReceiveRestock` |
| app.CreateRestockDraft | 管理员 | 调用 dbo.usp_CreateRestockOrder，按预警生成采购草稿 |

## 数据库角色与用户

`WebAuthRole`、`WebAdminRole`、`WebStaffRole`、`WebCustomerRole` 分别包含同名去掉 `Role` 的无登录用户（`CREATE USER ... WITHOUT LOGIN`）。
四个角色都不是 `db_owner`，也没有 `dbo.Inventory.Quantity` 的 `UPDATE` 权限。

## 会员积分扩展

[增量脚本](../database/migrations/application/04_member_points.sql)新增 `app.MemberPointEntry`。

| 字段 | SQL Server 类型 | 含义 |
| --- | --- | --- |
| EntryID | bigint identity | 记账主键，同会员按此排序 |
| UserID | bigint | 所属顾客，外键指向 AppUser |
| Kind、Delta | varchar(8)、bigint | EARN 表示按实付取整，ADJUST 表示管理员非零调整 |
| BalanceAfter | bigint | 变动后的余额，变动前后均限制在 0 到 9007199254740991，保证浏览器整数精度 |
| SaleID | bigint，可空 | EARN 必填，外键指向 SaleOrder，非空值唯一 |
| AdminID、RequestID | bigint、uniqueidentifier，可空 | ADJUST 必填，管理员外键指向 AppUser，非空请求号唯一 |
| Reason、CreatedAt | nvarchar(100)、datetime2(3) | 会员可见的原因和数据库记账时间 |

`app.v_PointMembers` 返回启用顾客及余额。`app.v_PointEntries` 仅显示积分有变动的记录。`app.v_OrderAccess.points_earned` 关联结算所得积分，空值表示没有结算奖励记录。
