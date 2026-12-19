# 校园小卖部 v2.0 查询上下文

数据库使用 SQL Server。下表是本实验可查的列。PK 表示主键，→ 表示外键指向目标表的同名主键。所有以 ID 结尾的列均为 bigint。金额单位为元。

## 商品、库存和采购

| 表 | 列、类型与含义 |
| --- | --- |
| dbo.Category | CategoryID PK，CategoryName nvarchar(50) 分类名（如饮料），Status bit 是否启用 |
| dbo.Product | ProductID PK，SKU varchar(30) 唯一商品编码（如 P0001），ProductName nvarchar(100) 商品名（如可口可乐），CategoryID → dbo.Category，SalePrice decimal(10,2) 当前售价，Status bit 是否启用 |
| dbo.Inventory | ProductID PK → dbo.Product，Quantity int 现存量，MinQuantity int 库存预警下限，两者均非负 |
| dbo.Supplier | SupplierID PK，SupplierName nvarchar(100) 供应商名 |
| dbo.PurchaseOrder | PurchaseID PK，SupplierID → dbo.Supplier，Status varchar(20) 取 DRAFT 草稿、RECEIVED 已入库、CANCELLED 已取消 |
| dbo.PurchaseItem | PurchaseItemID PK，PurchaseID → dbo.PurchaseOrder，ProductID → dbo.Product，Quantity int 采购件数，正数。同一采购单内商品不重复 |

在售指商品和所属分类均启用（1 启用、0 停用）。低于库存下限指现存量严格小于预警下限。供应商的实际供货以已入库采购单的明细为准。

## 销售和会员

| 表 | 列、类型与含义 |
| --- | --- |
| dbo.SaleOrder | SaleID PK，SaleNo varchar(30) 唯一单号，SaleTime datetime2(0) 完成时写入结算时间，Status varchar(20) 取 DRAFT 草稿、COMPLETED 已完成、CANCELLED 已取消 |
| dbo.SaleOrder 的金额列 | TotalAmount 折前总额、DiscountAmount 整单优惠、PayableAmount 折后实收（总额减优惠）均为 decimal(12,2)。DiscountRate decimal(5,4) 为减免比例，范围 0 至 1，0.05 表示减 5%，历史人工优惠订单可为空 |
| dbo.SaleItem | SaleItemID PK，SaleID → dbo.SaleOrder，ProductID → dbo.Product，Quantity int 销售件数，正数。UnitPrice decimal(10,2) 成交单价，LineAmount decimal(12,2) 为件数乘成交单价。同一销售单内商品不重复 |
| app.SaleOwner | SaleID PK → dbo.SaleOrder，UserID → app.AppUser，表示创建订单的账号编号。历史订单可能没有归属行 |
| app.AppUser | UserID PK，RoleName varchar(20) 取 CUSTOMER 顾客、STAFF 店员、ADMIN 管理员 |

销售统计只计已完成订单，按 SaleTime 的自然日归属。销量按明细件数统计，商品和分类的折前销售额取明细行金额。实收与优惠按整单记录，每单只计一次。

会员订单由 CUSTOMER 账号创建，店员代开的散客单和无归属的历史订单均不计为会员订单。标量函数 `dbo.fn_IsMemberOrder(SaleID)` 返回 bit，会员订单为 1，其他有效订单为 0，订单不存在时为 NULL。
