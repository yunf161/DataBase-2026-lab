# 自然语言转 SQL 实验 · 第 2 轮

统计仅使用模型原始查询。正确率以全部题目为分母。文字说明单独检查，修订稿的运行结果不计入成绩。

| 轮次 | 总题数 | 可执行 | 结果正确 | 正确率 | 附文字说明 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 15 | 15 | 14 | 93.3% | 13 |
| 2 | 15 | 15 | 15 | 100.0% | 15 |

## 两轮差异

第二轮改对了 Q08。

没有首轮正确、第二轮错误的题目。

## Q01　顾客目前能在商品目录中看到哪些在售商品？缺货商品仍可展示。依次返回商品 ID、商品名称和当前售价。

**可执行 · 结果正确**

核对方法　对照顾客目录，商品和直属分类都应处于启用状态。逐项核对商品标识、名称和目录价，不能因库存为零而遗漏商品。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：通过商品与分类的双启用条件筛选在售商品，未对库存设置下限

模型说明　从 \`dbo.Product\` 出发关联 \`dbo.Category\`，筛选商品及所属分类均为启用（Status=1）的记录，不关联库存表，因此无库存或在低于下限/缺货的商品仍会返回。

[首轮记录](../round1/Q01/raw.sql)　正确

### [模型原始 SQL](Q01/raw.sql)

```sql
SELECT p.ProductID, p.ProductName, p.SalePrice
FROM dbo.Product AS p
JOIN dbo.Category AS c ON c.CategoryID = p.CategoryID
WHERE p.Status = 1 AND c.Status = 1
ORDER BY p.ProductID;
```

**实际结果**

| ProductID | ProductName | SalePrice |
| --- | --- | --- |
| 1 | 可口可乐 | 3.50 |
| 2 | 纸巾 | 5.00 |
| 3 | 矿泉水 | 2.00 |
| 4 | 薯片 | 4.00 |
| 5 | 方便面 | 5.00 |
| 6 | 黑色中性笔 | 2.00 |

**参考结果**

| ProductID | ProductName | SalePrice |
| --- | --- | --- |
| 1 | 可口可乐 | 3.50 |
| 2 | 纸巾 | 5.00 |
| 3 | 矿泉水 | 2.00 |
| 4 | 薯片 | 4.00 |
| 5 | 方便面 | 5.00 |
| 6 | 黑色中性笔 | 2.00 |

未提交修订稿。

## Q02　查出库存量严格低于预警下限的所有商品，包含库存为零且低于下限的商品。依次返回商品 ID、库存量和预警下限。

**可执行 · 结果正确**

核对方法　逐行比较库存表中的现存量和预警下限。两者相等时不报警，缺货且下限大于零时报警。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：库存表按商品编号关联商品，以严格小于筛选，库存为零不会被排除

模型说明　说明：以 \`Inventory\` 为库存记录主体并连接 \`Product\` 取商品 ID，仅筛选现存量严格小于预警下限的商品；库存为零且下限大于零者自然被包含，按商品 ID 升序返回三列。

[首轮记录](../round1/Q02/raw.sql)　正确

### [模型原始 SQL](Q02/raw.sql)

```sql
SELECT p.ProductID,
       i.Quantity,
       i.MinQuantity
FROM dbo.Inventory AS i
JOIN dbo.Product AS p ON p.ProductID = i.ProductID
WHERE i.Quantity < i.MinQuantity
ORDER BY p.ProductID;
```

**实际结果**

| ProductID | Quantity | MinQuantity |
| --- | --- | --- |
| 1 | 6 | 20 |
| 2 | 5 | 10 |
| 6 | 0 | 5 |
| 7 | 0 | 10 |

**参考结果**

| ProductID | Quantity | MinQuantity |
| --- | --- | --- |
| 1 | 6 | 20 |
| 2 | 5 | 10 |
| 6 | 0 | 5 |
| 7 | 0 | 10 |

未提交修订稿。

## Q03　列出所有已完成的销售订单，每单一行，依次返回销售单号、结算时间和实收金额。

**可执行 · 结果正确**

核对方法　以已完成销售单的单号清单核对行数和唯一性。每单实收为该单原价总额减优惠金额，结算时间保留到秒。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：只查已完成订单，实收采用订单头 PayableAmount

模型说明　说明：直接读取 dbo.SaleOrder，筛选 Status 为 COMPLETED 的已完成订单，每单一行返回单号、结算时间和整单实收金额 PayableAmount。

[首轮记录](../round1/Q03/raw.sql)　正确

### [模型原始 SQL](Q03/raw.sql)

```sql
SELECT SaleNo, SaleTime, PayableAmount
FROM dbo.SaleOrder
WHERE Status = 'COMPLETED'
ORDER BY SaleTime, SaleNo;
```

**实际结果**

| SaleNo | SaleTime | PayableAmount |
| --- | --- | --- |
| SO-W14-1 | 2026-11-19T23:59:59 | 5.00 |
| SO-DEMO-001 | 2026-12-12T23:59:59 | 10.00 |
| SO-DEMO-002 | 2026-12-13T00:00:00 | 18.00 |
| SO-W14-2 | 2026-12-17T11:15:00 | 52.25 |
| SO-W14-3 | 2026-12-18T11:15:00 | 52.25 |
| SO-W14-4 | 2026-12-19T09:15:00 | 6.65 |
| SO-DEMO-003 | 2026-12-19T23:59:59 | 15.00 |

**参考结果**

| SaleNo | SaleTime | PayableAmount |
| --- | --- | --- |
| SO-DEMO-001 | 2026-12-12T23:59:59 | 10.00 |
| SO-DEMO-002 | 2026-12-13T00:00:00 | 18.00 |
| SO-DEMO-003 | 2026-12-19T23:59:59 | 15.00 |
| SO-W14-1 | 2026-11-19T23:59:59 | 5.00 |
| SO-W14-2 | 2026-12-17T11:15:00 | 52.25 |
| SO-W14-3 | 2026-12-18T11:15:00 | 52.25 |
| SO-W14-4 | 2026-12-19T09:15:00 | 6.65 |

未提交修订稿。

## Q04　每种商品的直属分类是什么？包括停用商品，依次返回商品 ID、商品名称、直属分类 ID 和分类名称。

**可执行 · 结果正确**

核对方法　商品表中每个商品只出现一次，核对其分类外键及对应名称。上级分类不能替代直属分类。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：使用左连接保留所有商品，直接关联所属分类，没有排除停用项

模型说明　说明：以 \`dbo.Product\` 为主表左连接 \`dbo.Category\`，按 \`CategoryID\` 取每种商品的直属分类；不筛选商品或分类状态，因此停用商品也全部返回，并按商品 ID 升序排列。

[首轮记录](../round1/Q04/raw.sql)　正确

### [模型原始 SQL](Q04/raw.sql)

```sql
SELECT p.ProductID, p.ProductName, p.CategoryID, c.CategoryName
FROM dbo.Product AS p
LEFT JOIN dbo.Category AS c ON c.CategoryID = p.CategoryID
ORDER BY p.ProductID;
```

**实际结果**

| ProductID | ProductName | CategoryID | CategoryName |
| --- | --- | --- | --- |
| 1 | 可口可乐 | 2 | 饮料 |
| 2 | 纸巾 | 4 | 日用品 |
| 3 | 矿泉水 | 2 | 饮料 |
| 4 | 薯片 | 3 | 零食 |
| 5 | 方便面 | 3 | 零食 |
| 6 | 黑色中性笔 | 5 | 文具 |
| 7 | 停售练习本 | 5 | 文具 |

**参考结果**

| ProductID | ProductName | CategoryID | CategoryName |
| --- | --- | --- | --- |
| 1 | 可口可乐 | 2 | 饮料 |
| 2 | 纸巾 | 4 | 日用品 |
| 3 | 矿泉水 | 2 | 饮料 |
| 4 | 薯片 | 3 | 零食 |
| 5 | 方便面 | 3 | 零食 |
| 6 | 黑色中性笔 | 5 | 文具 |
| 7 | 停售练习本 | 5 | 文具 |

未提交修订稿。

## Q05　各供应商曾有哪些商品实际入库？同一供应商多次交付相同商品只列一次，依次返回供应商 ID、供应商名称、商品 ID 和商品名称。

**可执行 · 结果正确**

核对方法　从已收货的采购单逐单核对明细，按供应商 ID 和商品 ID 去重。草稿和取消的采购单不能证明商品已交付。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：对已入库供应商、商品组合去重，草稿采购单不计入

模型说明　说明：从供应商表连接采购单、采购明细和商品表，仅保留采购单状态为 RECEIVED（已入库）的记录，用 DISTINCT 让同一供应商的同一商品只出现一次，按供应商 ID、商品 ID 升序返回供应商 ID、供应商名称、商品 ID 和商品名称。

[首轮记录](../round1/Q05/raw.sql)　正确

### [模型原始 SQL](Q05/raw.sql)

```sql
SELECT DISTINCT
    s.SupplierID,
    s.SupplierName,
    p.ProductID,
    p.ProductName
FROM dbo.Supplier AS s
JOIN dbo.PurchaseOrder AS po
    ON po.SupplierID = s.SupplierID
JOIN dbo.PurchaseItem AS pi
    ON pi.PurchaseID = po.PurchaseID
JOIN dbo.Product AS p
    ON p.ProductID = pi.ProductID
WHERE po.Status = 'RECEIVED'
ORDER BY s.SupplierID, p.ProductID;
```

**实际结果**

| SupplierID | SupplierName | ProductID | ProductName |
| --- | --- | --- | --- |
| 1 | 校园供货商 | 1 | 可口可乐 |
| 1 | 校园供货商 | 2 | 纸巾 |
| 2 | 食品批发商 | 3 | 矿泉水 |
| 2 | 食品批发商 | 4 | 薯片 |
| 2 | 食品批发商 | 5 | 方便面 |
| 2 | 食品批发商 | 6 | 黑色中性笔 |

**参考结果**

| SupplierID | SupplierName | ProductID | ProductName |
| --- | --- | --- | --- |
| 1 | 校园供货商 | 1 | 可口可乐 |
| 1 | 校园供货商 | 2 | 纸巾 |
| 2 | 食品批发商 | 3 | 矿泉水 |
| 2 | 食品批发商 | 4 | 薯片 |
| 2 | 食品批发商 | 5 | 方便面 |
| 2 | 食品批发商 | 6 | 黑色中性笔 |

未提交修订稿。

## Q06　截至 2026 年 12 月 19 日，含当天在内的最近 7 个自然日，全店一共实收了多少钱？只返回一个金额，没有销售时返回 0。

**可执行 · 结果正确**

核对方法　核对 12 月 13 日零点至 12 月 20 日零点之前的已完成订单。每单实收只累计一次，不能因订单含多种商品而重复计入。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：从 12 月 13 日起至 20 日零点前，汇总已完成的整单实收，无成交补零

模型说明　说明：统计 \`dbo.SaleOrder\` 中状态为\`COMPLETED\`、销售时间落在 2026-12-13 至 2026-12-19（含）内的订单，按整单 \`PayableAmount\` 直接求和（每单一行，不关联明细，避免重复累计），无销售时通过 \`COALESCE\` 返回 0。

[首轮记录](../round1/Q06/raw.sql)　正确

### [模型原始 SQL](Q06/raw.sql)

```sql
WITH Sales AS (
    SELECT o.PayableAmount
    FROM dbo.SaleOrder AS o
    WHERE o.Status = 'COMPLETED'
      AND o.SaleTime >= '2026-12-13'
      AND o.SaleTime < '2026-12-20'
)
SELECT COALESCE(SUM(s.PayableAmount), 0) AS TotalPayable
FROM Sales AS s;
```

**实际结果**

| TotalPayable |
| --- |
| 144.15 |

**参考结果**

| NetSales |
| --- |
| 144.15 |

未提交修订稿。

## Q07　历史销量最高的五种商品是什么？只考虑有销量的商品，依次返回商品 ID、商品名称和累计销量。按销量从高到低排列，销量相同时商品 ID 小的优先，最多五行。

**可执行 · 结果正确**

核对方法　按商品加总所有已完成销售明细的件数，不能用明细行数代替。复核前五名和第五名处的并列顺序。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：先聚合有效明细件数再取前五，并列时按商品编号升序

模型说明　说明：以已完成订单（SaleOrder.Status = &#x27;COMPLETED&#x27;）的销售明细 SaleItem 按商品汇总 Quantity 作为累计销量，关联 Product 取商品名称，仅保留销量大于 0 的商品，按销量降序、商品 ID 升序取前五行。

[首轮记录](../round1/Q07/raw.sql)　正确

### [模型原始 SQL](Q07/raw.sql)

```sql
WITH SalesAgg AS (
    SELECT si.ProductID, SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleItem AS si
    JOIN dbo.SaleOrder AS so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
)
SELECT TOP (5) p.ProductID, p.ProductName, a.TotalQty
FROM SalesAgg AS a
JOIN dbo.Product AS p ON p.ProductID = a.ProductID
WHERE a.TotalQty > 0
ORDER BY a.TotalQty DESC, p.ProductID ASC;
```

**实际结果**

| ProductID | ProductName | TotalQty |
| --- | --- | --- |
| 1 | 可口可乐 | 25 |
| 3 | 矿泉水 | 25 |
| 6 | 黑色中性笔 | 3 |
| 4 | 薯片 | 2 |
| 5 | 方便面 | 2 |

**参考结果**

| ProductID | ProductName | SoldQuantity |
| --- | --- | --- |
| 1 | 可口可乐 | 25 |
| 3 | 矿泉水 | 25 |
| 6 | 黑色中性笔 | 3 |
| 4 | 薯片 | 2 |
| 5 | 方便面 | 2 |

![Q07 已保存的实际结果展示页，非 SSMS 截图](screenshots/Q07.png)

未提交修订稿。

## Q08　各商品分类的历史折前销售额是多少？只统计直接归属该分类的商品，不向上级汇总。所有分类均要列出，没有销售的记 0。依次返回分类 ID、分类名称和折前销售额。

**可执行 · 结果正确**

核对方法　核对已完成订单中的成交单价乘件数，按商品直属分类加总。分类数应等于分类表行数，各分类合计应等于全店已完成销售单的原价总额。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：先在 CompletedLine 中过滤已完成订单，再按分类汇总并左连接全量分类，既排除无效金额又保留空分类

模型说明　说明：以 \`Category\` 全表为主，左连接由 \`SaleItem\` 关联已完成 \`SaleOrder\` 后按商品所属分类汇总的 \`LineAmount\`，从而列出所有分类并将无销售的分类记为 0；只计直接归属该分类的商品明细，不向上级汇总。

[首轮记录](../round1/Q08/raw.sql)　未通过

### [模型原始 SQL](Q08/raw.sql)

```sql
WITH CompletedLine AS (
    SELECT si.ProductID, si.LineAmount
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
CategorySales AS (
    SELECT p.CategoryID, SUM(cl.LineAmount) AS Amount
    FROM dbo.Product p
    JOIN CompletedLine cl ON cl.ProductID = p.ProductID
    GROUP BY p.CategoryID
)
SELECT c.CategoryID,
       c.CategoryName,
       ISNULL(cs.Amount, 0) AS SalesAmount
FROM dbo.Category c
LEFT JOIN CategorySales cs ON cs.CategoryID = c.CategoryID
ORDER BY c.CategoryID;
```

**实际结果**

| CategoryID | CategoryName | SalesAmount |
| --- | --- | --- |
| 1 | 食品 | 0.00 |
| 2 | 饮料 | 137.50 |
| 3 | 零食 | 18.00 |
| 4 | 日用品 | 5.00 |
| 5 | 文具 | 6.00 |

**参考结果**

| CategoryID | CategoryName | GrossSales |
| --- | --- | --- |
| 1 | 食品 | 0.00 |
| 2 | 饮料 | 137.50 |
| 3 | 零食 | 18.00 |
| 4 | 日用品 | 5.00 |
| 5 | 文具 | 6.00 |

![Q08 已保存的实际结果展示页，非 SSMS 截图](screenshots/Q08.png)

未提交修订稿。

## Q09　哪些会员的历史累计实付金额严格超过 100 元？每位会员只列一行，依次返回用户 ID 和累计实付金额。

**可执行 · 结果正确**

核对方法　按网上顾客的订单归属逐单累计已完成订单的实收金额。排除店员开出的散客单，不能对单笔订单设置 100 元门槛，累计恰好 100 元也不入选。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：按顾客累计已完成订单的实付总额，金额门槛应用于汇总后，重复会员判定不改变结果

模型说明　说明：从 \`app.SaleOwner\` 关联 \`app.AppUser\` 与 \`dbo.SaleOrder\`，仅取创建账号为 CUSTOMER 且 \`fn\_IsMemberOrder\` 为 1 的已完成订单，按整单 \`PayableAmount\` 每单只累加一次；按用户分组后筛选累计实付严格大于 100 元的会员。

[首轮记录](../round1/Q09/raw.sql)　正确

### [模型原始 SQL](Q09/raw.sql)

```sql
WITH MemberSales AS (
    SELECT o.UserID, SUM(s.PayableAmount) AS TotalPaid
    FROM app.SaleOwner o
    JOIN app.AppUser u ON u.UserID = o.UserID AND u.RoleName = 'CUSTOMER'
    JOIN dbo.SaleOrder s ON s.SaleID = o.SaleID
    WHERE s.Status = 'COMPLETED'
      AND dbo.fn_IsMemberOrder(s.SaleID) = 1
    GROUP BY o.UserID
)
SELECT UserID, TotalPaid
FROM MemberSales
WHERE TotalPaid > 100
ORDER BY UserID;
```

**实际结果**

| UserID | TotalPaid |
| --- | --- |
| 3 | 104.50 |

**参考结果**

| UserID | PaidTotal |
| --- | --- |
| 3 | 104.50 |

未提交修订稿。

## Q10　全店历史上完成了多少笔会员订单？这些订单的全部优惠合计多少元，包括叠加的满额优惠？依次返回订单数和优惠总额，没有符合条件的订单时两项均为 0。

**可执行 · 结果正确**

核对方法　核对会员身份和销售单状态，每个合格单号只计一次。用这些订单的原价总额减去实收总额复核优惠总额。散客有优惠也不计入。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：按已完成会员订单统计笔数和整单优惠，空集合时返回两个零，已补上说明

模型说明　说明：从 \`dbo.SaleOrder\` 中筛选状态为 \`COMPLETED\` 且经 \`dbo.fn\_IsMemberOrder\` 判定为会员订单的记录，按整单统计订单数并对每单的 \`DiscountAmount\` 求和（整单优惠每单只计一次，已包含叠加优惠），无符合条件订单时返回 0 和 0。

[首轮记录](../round1/Q10/raw.sql)　正确

### [模型原始 SQL](Q10/raw.sql)

```sql
SELECT
    COUNT(o.SaleID) AS MemberOrderCount,
    ISNULL(SUM(o.DiscountAmount), 0) AS TotalDiscountAmount
FROM dbo.SaleOrder AS o
WHERE o.Status = 'COMPLETED'
  AND dbo.fn_IsMemberOrder(o.SaleID) = 1;
```

**实际结果**

| MemberOrderCount | TotalDiscountAmount |
| --- | --- |
| 3 | 5.85 |

**参考结果**

| OrderCount | DiscountTotal |
| --- | --- |
| 3 | 5.85 |

未提交修订稿。

## Q11　截至 2026 年 12 月 19 日，含当天在内的最近 30 个自然日里，哪些商品一件也没卖出？包括从未卖出过的商品和停用商品，依次返回商品 ID 和商品名称。

**可执行 · 结果正确**

核对方法　从所有商品中排除 11 月 20 日零点至 12 月 20 日零点之前出现在已完成销售单中的商品。只在更早日期售出或仅出现在取消单、草稿里的商品仍应保留。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：以固定日期前 29 天为起点，用 NOT EXISTS 排除近 30 天有成交的商品

模型说明　说明：以固定业务日 2026-12-19 为截止，取含当天在内的 30 个自然日（2026-11-20 至 2026-12-19，左闭右开至次日零点），仅统计 Status 为 COMPLETED 的销售单明细中出现的商品；从完整商品表出发，用 NOT EXISTS 保留该区间内无任何销售件数的商品（含从未卖出及停用商品），按商品 ID 排序。

[首轮记录](../round1/Q11/raw.sql)　正确

### [模型原始 SQL](Q11/raw.sql)

```sql
WITH DateRange AS (
    SELECT DATEADD(DAY, -29, CAST('2026-12-19' AS date)) AS StartDate,
           CAST('2026-12-19' AS date) AS EndDate
),
SoldProducts AS (
    SELECT DISTINCT si.ProductID
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    CROSS JOIN DateRange dr
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= dr.StartDate
      AND so.SaleTime < DATEADD(DAY, 1, dr.EndDate)
)
SELECT p.ProductID, p.ProductName
FROM dbo.Product p
WHERE NOT EXISTS (
    SELECT 1 FROM SoldProducts sp WHERE sp.ProductID = p.ProductID
)
ORDER BY p.ProductID;
```

**实际结果**

| ProductID | ProductName |
| --- | --- |
| 2 | 纸巾 |
| 7 | 停售练习本 |

**参考结果**

| ProductID | ProductName |
| --- | --- |
| 2 | 纸巾 |
| 7 | 停售练习本 |

未提交修订稿。

## Q12　哪些商品的历史累计销量严格高于所有商品的平均累计销量？计算平均值时，未售商品按 0 计入，停用商品也参与。依次返回商品 ID、商品名称和累计销量。

**可执行 · 结果正确**

核对方法　用已完成销售明细的总件数除以全部商品数得到平均值，保留小数再比较。不要按订单明细求平均，也不要排除零销量商品。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：对完整商品集合左连接销量并补零，以 decimal 计算平均值并严格比较

模型说明　说明：先按已完成订单汇总各商品明细销量，再从全部商品（含未售和停用商品，未售按 0）出发左连接，计算全商品平均累计销量，最后返回累计销量严格高于该平均值的商品。

[首轮记录](../round1/Q12/raw.sql)　正确

### [模型原始 SQL](Q12/raw.sql)

```sql
WITH SalesQty AS (
    SELECT si.ProductID, SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
),
AllProducts AS (
    SELECT p.ProductID, p.ProductName, ISNULL(q.TotalQty, 0) AS TotalQty
    FROM dbo.Product p
    LEFT JOIN SalesQty q ON q.ProductID = p.ProductID
),
AvgQty AS (
    SELECT AVG(CAST(TotalQty AS decimal(19,4))) AS AvgTotalQty
    FROM AllProducts
)
SELECT a.ProductID, a.ProductName, a.TotalQty
FROM AllProducts a
CROSS JOIN AvgQty g
WHERE a.TotalQty > g.AvgTotalQty
ORDER BY a.ProductID;
```

**实际结果**

| ProductID | ProductName | TotalQty |
| --- | --- | --- |
| 1 | 可口可乐 | 25 |
| 3 | 矿泉水 | 25 |

**参考结果**

| ProductID | ProductName | SoldQuantity |
| --- | --- | --- |
| 1 | 可口可乐 | 25 |
| 3 | 矿泉水 | 25 |

未提交修订稿。

## Q13　按日期从早到晚列出全店有成交的每一天。依次返回结算日期（不含时分秒）、当日实收金额和截至当天的历史累计实收金额。

**可执行 · 结果正确**

核对方法　按结算日期合并同日的已完成销售单，逐日核对累计值。相邻两行的累计差应等于后一天的实收，最后一行的累计值应等于全部已完成订单的实收总额。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：按结算日汇总，再按日期升序做窗口累计，有多张订单的同一天仅列一条

模型说明　说明：从 dbo.SaleOrder 中筛选已完成（COMPLETED）订单，按 SaleTime 的日期分组求整单实收 PayableAmount 的日合计（每条订单只计一次），再用窗口函数按日期累计得到截至当天的历史累计实收；未完成或已取消订单不参与。

[首轮记录](../round1/Q13/raw.sql)　正确

### [模型原始 SQL](Q13/raw.sql)

```sql
WITH DailySales AS (
    SELECT
        CAST(SaleTime AS date) AS SaleDate,
        SUM(PayableAmount) AS DailyAmount
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
    GROUP BY CAST(SaleTime AS date)
)
SELECT
    SaleDate,
    DailyAmount,
    SUM(DailyAmount) OVER (ORDER BY SaleDate ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS CumulativeAmount
FROM DailySales
ORDER BY SaleDate;
```

**实际结果**

| SaleDate | DailyAmount | CumulativeAmount |
| --- | --- | --- |
| 2026-11-19 | 5.00 | 5.00 |
| 2026-12-12 | 10.00 | 15.00 |
| 2026-12-13 | 18.00 | 33.00 |
| 2026-12-17 | 52.25 | 85.25 |
| 2026-12-18 | 52.25 | 137.50 |
| 2026-12-19 | 21.65 | 159.15 |

**参考结果**

| SaleDate | DailyNetSales | CumulativeNetSales |
| --- | --- | --- |
| 2026-11-19 | 5.00 | 5.00 |
| 2026-12-12 | 10.00 | 15.00 |
| 2026-12-13 | 18.00 | 33.00 |
| 2026-12-17 | 52.25 | 85.25 |
| 2026-12-18 | 52.25 | 137.50 |
| 2026-12-19 | 21.65 | 159.15 |

![Q13 已保存的实际结果展示页，非 SSMS 截图](screenshots/Q13.png)

未提交修订稿。

## Q14　每个有销售的分类中，历史累计销量最高的商品有哪些？按商品直属分类比较，不向上级汇总，并列第一的商品全部保留。依次返回分类 ID、商品 ID、商品名称和累计销量。

**可执行 · 结果正确**

核对方法　先按商品加总已完成销售明细的件数，再逐个直属分类核对最大销量。返回所有达到该最大值的商品，不能只留一个并列冠军，也不能给零销量分类选出冠军。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：只在有效销售明细中按商品汇总，再按分类分区以 RANK 保留全部并列第一

模型说明　以已完成订单的销售明细按商品汇总累计件数，再按商品直属分类用 RANK 求销量并列第一，仅返回有销售记录的分类及对应商品。

[首轮记录](../round1/Q14/raw.sql)　正确

### [模型原始 SQL](Q14/raw.sql)

```sql
WITH CompletedLine AS (
    SELECT si.ProductID, si.Quantity
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
),
ProductSales AS (
    SELECT p.CategoryID, p.ProductID, p.ProductName, SUM(cl.Quantity) AS TotalQty
    FROM dbo.Product p
    JOIN CompletedLine cl ON cl.ProductID = p.ProductID
    GROUP BY p.CategoryID, p.ProductID, p.ProductName
),
Ranked AS (
    SELECT CategoryID, ProductID, ProductName, TotalQty,
           RANK() OVER (PARTITION BY CategoryID ORDER BY TotalQty DESC) AS rn
    FROM ProductSales
)
SELECT CategoryID, ProductID, ProductName, TotalQty
FROM Ranked
WHERE rn = 1
ORDER BY CategoryID, ProductID;
```

**实际结果**

| CategoryID | ProductID | ProductName | TotalQty |
| --- | --- | --- | --- |
| 2 | 1 | 可口可乐 | 25 |
| 2 | 3 | 矿泉水 | 25 |
| 3 | 4 | 薯片 | 2 |
| 3 | 5 | 方便面 | 2 |
| 4 | 2 | 纸巾 | 1 |
| 5 | 6 | 黑色中性笔 | 3 |

**参考结果**

| CategoryID | ProductID | ProductName | SoldQuantity |
| --- | --- | --- | --- |
| 2 | 1 | 可口可乐 | 25 |
| 2 | 3 | 矿泉水 | 25 |
| 3 | 4 | 薯片 | 2 |
| 3 | 5 | 方便面 | 2 |
| 4 | 2 | 纸巾 | 1 |
| 5 | 6 | 黑色中性笔 | 3 |

未提交修订稿。

## Q15　截至 2026 年 12 月 19 日，含当天在内的最近 7 个自然日里，哪些商品卖出了至少 3 件，而且当前库存严格低于预警下限？依次返回商品 ID、商品名称、这 7 天的销量、当前库存和预警下限。按销量降序排列，同销量按商品 ID 升序排列。

**可执行 · 结果正确**

核对方法　将 12 月 13 日至 19 日已完成销售单按商品统计的件数与库存预警清单取交集。销量恰为 3 件时合格，库存恰好等于下限时不合格。库存是当前快照，不能跨明细重复加总。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：统计固定近 7 天逐商品销量，筛选至少 3 件且低于库存下限的商品，同销量按商品编号升序

模型说明　说明：以 SaleOrder.Status=&#x27;COMPLETED&#x27; 且 SaleTime 落在 2026-12-13 至 2026-12-19（含边界，左闭右开至 12-20）的明细按 SaleItem.Quantity 汇总商品销量；连接 Product 与 Inventory，筛选销量≥3 且现存量严格小于 MinQuantity 的商品，按销量降序、商品 ID 升序输出。

[首轮记录](../round1/Q15/raw.sql)　正确

### [模型原始 SQL](Q15/raw.sql)

```sql
WITH RecentSales AS (
    SELECT si.ProductID,
           SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= '2026-12-13'
      AND so.SaleTime < '2026-12-20'
    GROUP BY si.ProductID
)
SELECT p.ProductID,
       p.ProductName,
       rs.TotalQty AS SalesQty,
       i.Quantity AS CurrentStock,
       i.MinQuantity
FROM dbo.Product p
JOIN dbo.Inventory i ON i.ProductID = p.ProductID
JOIN RecentSales rs ON rs.ProductID = p.ProductID
WHERE rs.TotalQty >= 3
  AND i.Quantity < i.MinQuantity
ORDER BY rs.TotalQty DESC, p.ProductID ASC;
```

**实际结果**

| ProductID | ProductName | SalesQty | CurrentStock | MinQuantity |
| --- | --- | --- | --- | --- |
| 1 | 可口可乐 | 22 | 6 | 20 |
| 6 | 黑色中性笔 | 3 | 0 | 5 |

**参考结果**

| ProductID | ProductName | SoldQuantity | Quantity | MinQuantity |
| --- | --- | --- | --- | --- |
| 1 | 可口可乐 | 22 | 6 | 20 |
| 6 | 黑色中性笔 | 3 | 0 | 5 |

未提交修订稿。
