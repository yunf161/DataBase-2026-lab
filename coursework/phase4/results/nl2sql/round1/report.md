# 自然语言转 SQL 实验 · 第 1 轮

统计仅使用模型原始查询。正确率以全部题目为分母。文字说明单独检查，修订稿的运行结果不计入成绩。

| 轮次 | 总题数 | 可执行 | 结果正确 | 正确率 | 附文字说明 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 15 | 15 | 14 | 93.3% | 13 |

## Q01　顾客目前能在商品目录中看到哪些在售商品？缺货商品仍可展示。依次返回商品 ID、商品名称和当前售价。

**可执行 · 结果正确**

核对方法　对照顾客目录，商品和直属分类都应处于启用状态。逐项核对商品标识、名称和目录价，不能因库存为零而遗漏商品。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：商品与分类均启用，未按库存过滤，保留缺货商品

模型说明　查询 dbo.Product 与 dbo.Category，按 CategoryID 关联；筛选商品和所属分类均为启用状态（Status = 1）即“在售”，不依据库存过滤，缺货商品仍返回；输出 ProductID、ProductName、SalePrice，并按 ProductID 升序排列。

### [模型原始 SQL](Q01/raw.sql)

```sql
SELECT p.ProductID, p.ProductName, p.SalePrice
FROM dbo.Product AS p
INNER JOIN dbo.Category AS c ON p.CategoryID = c.CategoryID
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：库存与预警下限按严格小于判断，保留零库存

模型说明　查询 dbo.Inventory 表，筛选现存量严格小于预警下限的记录（含库存为零的情况），返回商品 ID、库存量和预警下限，并按商品 ID 排序。

### [模型原始 SQL](Q02/raw.sql)

```sql
SELECT ProductID, Quantity, MinQuantity
FROM dbo.Inventory
WHERE Quantity < MinQuantity
ORDER BY ProductID;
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：按 COMPLETED 筛选，销售单头直接给出单号、结算时间、实收

模型说明　使用 dbo.SaleOrder 表，筛选 Status 为 COMPLETED 的订单，返回销售单号、结算时间和实收金额，按结算时间、销售单号排序。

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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：按 CategoryID 关联直属分类，保留停用商品

模型说明　使用 dbo.Product 与 dbo.Category，按 CategoryID 左连接以保留包括停用商品在内的所有商品，返回商品 ID、商品名称、直属分类 ID 和分类名称，并按 ProductID 升序排列。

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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：仅计 RECEIVED 采购单，按供应商和商品去重

模型说明　查询涉及 \`dbo.Supplier\`、\`dbo.PurchaseOrder\`、\`dbo.PurchaseItem\` 和 \`dbo.Product\` 四张表。通过 \`SupplierID\` 连接供应商与采购单，通过 \`PurchaseID\` 连接采购单与采购明细，通过 \`ProductID\` 连接采购明细与商品。筛选条件为采购单状态 \`Status = &#x27;RECEIVED&#x27;\`，即只统计已入库的采购单。使用 \`DISTINCT\` 去除同一供应商多次交付相同商品产生的重复记录，最终按供应商 ID、供应商名称、商品 ID 和商品名称返回，并按供应商 ID、商品 ID 排序。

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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：以整单实收汇总，左闭右开日期覆盖 12 月 13 日至 19 日，无成交补零

模型说明　使用 dbo.SaleOrder 表统计实收金额 PayableAmount，筛选 Status 为 COMPLETED 且 SaleTime 落在 2026-12-13 至 2026-12-19（含首尾）的已完成订单，按整单汇总 PayableAmount，并用 ISNULL 保证无销售时返回 0。

### [模型原始 SQL](Q06/raw.sql)

```sql
SELECT ISNULL(SUM(so.PayableAmount), 0) AS TotalPayable
FROM dbo.SaleOrder AS so
WHERE so.Status = 'COMPLETED'
  AND so.SaleTime >= DATEADD(DAY, -6, CAST('2026-12-19' AS date))
  AND so.SaleTime < DATEADD(DAY, 1, CAST('2026-12-19' AS date));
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：只计已完成订单的明细件数，销量降序后按商品 ID 升序取前五

模型说明　使用 \`SaleOrder\`、\`SaleItem\` 和 \`Product\` 三张表：\`SaleOrder.SaleID = SaleItem.SaleID\` 关联订单与明细，\`SaleItem.ProductID = Product.ProductID\` 关联商品；仅筛选 \`SaleOrder.Status = &#x27;COMPLETED&#x27;\` 的已完成订单（不限日期，统计全部历史）；按商品分组统计明细件数 \`SUM(SaleItem.Quantity)\` 作为累计销量，排除无销量商品，按销量降序、商品 ID 升序排序并取前五行。

### [模型原始 SQL](Q07/raw.sql)

```sql
SELECT TOP (5)
    p.ProductID,
    p.ProductName,
    SUM(si.Quantity) AS TotalQuantity
FROM dbo.SaleOrder AS so
INNER JOIN dbo.SaleItem AS si ON si.SaleID = so.SaleID
INNER JOIN dbo.Product AS p ON p.ProductID = si.ProductID
WHERE so.Status = 'COMPLETED'
GROUP BY p.ProductID, p.ProductName
HAVING SUM(si.Quantity) > 0
ORDER BY SUM(si.Quantity) DESC, p.ProductID ASC;
```

**实际结果**

| ProductID | ProductName | TotalQuantity |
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

**可执行 · 未通过正确性检查**

核对方法　核对已完成订单中的成交单价乘件数，按商品直属分类加总。分类数应等于分类表行数，各分类合计应等于全店已完成销售单的原价总额。

审核记录　外连接后对未按完成状态筛选的明细金额求和，计入了已取消订单和草稿。应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：订单头状态仅限制外连接的右侧，未阻止未完成的明细参与求和。模型未附文字说明

模型说明　未提供独立的文字说明。

### [模型原始 SQL](Q08/raw.sql)

```sql
SELECT c.CategoryID,
       c.CategoryName,
       ISNULL(SUM(si.LineAmount), 0) AS PreDiscountSales
FROM dbo.Category AS c
LEFT JOIN dbo.Product AS p
    ON p.CategoryID = c.CategoryID
LEFT JOIN dbo.SaleItem AS si
    ON si.ProductID = p.ProductID
LEFT JOIN dbo.SaleOrder AS so
    ON so.SaleID = si.SaleID
   AND so.Status = 'COMPLETED'
GROUP BY c.CategoryID, c.CategoryName
ORDER BY c.CategoryID;
```

**实际结果**

| CategoryID | CategoryName | PreDiscountSales |
| --- | --- | --- |
| 1 | 食品 | 0.00 |
| 2 | 饮料 | 151.50 |
| 3 | 零食 | 18.00 |
| 4 | 日用品 | 30.00 |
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

### [独立修订稿](Q08/correction.sql)

```sql
-- Codex 复核稿。保留所有分类，只有匹配到已完成订单的明细才计入金额。
SELECT c.CategoryID, c.CategoryName,
       SUM(CASE WHEN so.SaleID IS NOT NULL THEN si.LineAmount ELSE 0 END) AS PreDiscountSales
FROM dbo.Category AS c
LEFT JOIN dbo.Product AS p ON p.CategoryID = c.CategoryID
LEFT JOIN dbo.SaleItem AS si ON si.ProductID = p.ProductID
LEFT JOIN dbo.SaleOrder AS so ON so.SaleID = si.SaleID AND so.Status = 'COMPLETED'
GROUP BY c.CategoryID, c.CategoryName
ORDER BY c.CategoryID;
```

**实际结果**

| CategoryID | CategoryName | PreDiscountSales |
| --- | --- | --- |
| 1 | 食品 | 0.00 |
| 2 | 饮料 | 137.50 |
| 3 | 零食 | 18.00 |
| 4 | 日用品 | 5.00 |
| 5 | 文具 | 6.00 |

修订结果与参考值一致。

## Q09　哪些会员的历史累计实付金额严格超过 100 元？每位会员只列一行，依次返回用户 ID 和累计实付金额。

**可执行 · 结果正确**

核对方法　按网上顾客的订单归属逐单累计已完成订单的实收金额。排除店员开出的散客单，不能对单笔订单设置 100 元门槛，累计恰好 100 元也不入选。

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：先按顾客汇总实付再比较 100 元门槛。账号角色和会员函数重复校验，不影响口径

模型说明　用到 app.SaleOwner、app.AppUser、dbo.SaleOrder 三表：SaleOwner 通过 SaleID 关联 SaleOrder、通过 UserID 关联 AppUser，仅取 RoleName 为 CUSTOMER 的账号；筛选已完成订单且 \`dbo.fn\_IsMemberOrder(SaleID) = 1\`（会员订单）；按用户汇总整单折后实收 PayableAmount，取累计严格超过 100 元的会员，每位会员一行，按用户 ID 升序返回用户 ID 与累计实付金额。

### [模型原始 SQL](Q09/raw.sql)

```sql
WITH MemberTotal AS (
    SELECT o.UserID,
           SUM(s.PayableAmount) AS TotalPayable
    FROM app.SaleOwner o
    JOIN app.AppUser u ON u.UserID = o.UserID AND u.RoleName = 'CUSTOMER'
    JOIN dbo.SaleOrder s ON s.SaleID = o.SaleID AND s.Status = 'COMPLETED'
    WHERE dbo.fn_IsMemberOrder(o.SaleID) = 1
    GROUP BY o.UserID
)
SELECT UserID, TotalPayable
FROM MemberTotal
WHERE TotalPayable > 100
ORDER BY UserID;
```

**实际结果**

| UserID | TotalPayable |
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：用会员函数判断，按已完成订单逐单计数并汇总优惠，无匹配时补零。模型未附文字说明

模型说明　未提供独立的文字说明。

### [模型原始 SQL](Q10/raw.sql)

```sql
SELECT
    ISNULL(SUM(CASE WHEN dbo.fn_IsMemberOrder(so.SaleID) = 1 THEN 1 ELSE 0 END), 0) AS 会员订单数,
    ISNULL(SUM(CASE WHEN dbo.fn_IsMemberOrder(so.SaleID) = 1 THEN so.DiscountAmount ELSE 0 END), 0) AS 优惠总额
FROM dbo.SaleOrder AS so
WHERE so.Status = N'COMPLETED';
```

**实际结果**

| 会员订单数 | 优惠总额 |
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：按 11 月 20 日至 12 月 19 日的成交商品集合排除，保留停用和从未成交的商品

模型说明　查询使用 dbo.Product、dbo.SaleItem 和 dbo.SaleOrder 三张表：通过 SaleItem.SaleID 关联 SaleOrder，筛出状态为 COMPLETED 且 SaleTime 落在 2026-11-20 至 2026-12-19（含当天，共 30 个自然日）的订单，取销售明细中出现过的商品 ID 作为“近期有销售”的集合，再用 LEFT JOIN 找出未出现在该集合中的全部商品（包括从未销售和停用的商品），按 ProductID 升序返回商品 ID 和名称。

### [模型原始 SQL](Q11/raw.sql)

```sql
WITH RecentSales AS (
    SELECT DISTINCT si.ProductID
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= DATEADD(DAY, -29, CAST('2026-12-19' AS date))
      AND so.SaleTime < DATEADD(DAY, 1, CAST('2026-12-19' AS date))
)
SELECT p.ProductID, p.ProductName
FROM dbo.Product p
LEFT JOIN RecentSales rs ON p.ProductID = rs.ProductID
WHERE rs.ProductID IS NULL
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：先补齐未售商品再算小数平均值，保留严格大于平均值的商品

模型说明　统计已完成订单（SaleOrder.Status = &#x27;COMPLETED&#x27;）中各商品明细件数之和；以 dbo.Product 为基表左连接销量汇总，使未售商品计为 0，停用商品全部参与；对所有商品的累计销量取平均，再筛选累计销量严格高于该平均值的商品，返回商品 ID、商品名称和累计销量并按商品 ID 升序排列。

### [模型原始 SQL](Q12/raw.sql)

```sql
WITH SalesByProduct AS (
    SELECT si.ProductID, SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
),
AllProducts AS (
    SELECT p.ProductID, p.ProductName,
           ISNULL(sp.TotalQty, 0) AS TotalQty
    FROM dbo.Product p
    LEFT JOIN SalesByProduct sp ON sp.ProductID = p.ProductID
),
AvgQty AS (
    SELECT AVG(TotalQty * 1.0) AS AvgTotalQty FROM AllProducts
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：先按结算日汇总整单实收，再按日期累计，不重复计算同一订单

模型说明　查询使用 dbo.SaleOrder 表，筛选 Status 为 COMPLETED 的已完成订单，按 SaleTime 的自然日期分组统计当日实收金额（PayableAmount 求和）；再用窗口函数按日期升序计算截至当天的历史累计实收金额，并按日期从早到晚输出。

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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：按直属分类分区并仅以销量排名，使用 RANK 保留所有并列第一

模型说明　用到了 dbo.SaleOrder、dbo.SaleItem、dbo.Product、dbo.Category 四张表：SaleItem 与 SaleOrder 按 SaleID 连接，筛选 Status = &#x27;COMPLETED&#x27; 的已完成订单并按商品汇总明细件数得到累计销量；再与 Product 按 ProductID 连接取得商品及其直属分类，并关联 Category 确认分类存在且有销售。使用 RANK() 按分类分区、按累计销量降序排名，仅保留每个分类排名第一（含并列）的商品，最后按分类 ID、商品 ID 排序输出。

### [模型原始 SQL](Q14/raw.sql)

```sql
WITH CompletedSales AS (
    SELECT si.ProductID, si.Quantity
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
ProductSales AS (
    SELECT p.ProductID, p.ProductName, p.CategoryID, SUM(cs.Quantity) AS TotalQty
    FROM dbo.Product p
    JOIN CompletedSales cs ON cs.ProductID = p.ProductID
    GROUP BY p.ProductID, p.ProductName, p.CategoryID
),
CategoryProducts AS (
    SELECT ps.CategoryID, ps.ProductID, ps.ProductName, ps.TotalQty,
           RANK() OVER (PARTITION BY ps.CategoryID ORDER BY ps.TotalQty DESC) AS rk
    FROM ProductSales ps
    JOIN dbo.Category c ON c.CategoryID = ps.CategoryID
)
SELECT CategoryID, ProductID, ProductName, TotalQty
FROM CategoryProducts
WHERE rk = 1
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

审核记录　应用户委托由 Codex 复核，未记录组员人工核对。Codex 核对意见：在近 7 天已完成明细上先汇总，再检查销量至少 3 件以及库存低于下限，排序符合题意

模型说明　用到 dbo.SaleOrder 与 dbo.SaleItem 按 SaleID 连接统计已完成订单在 2026-12-13 至 2026-12-19（含当天）的明细销量；再与 dbo.Product、dbo.Inventory 按 ProductID 关联，筛选 7 天销量不少于 3 件且现存量严格小于预警下限的商品，按销量降序、商品 ID 升序返回。

### [模型原始 SQL](Q15/raw.sql)

```sql
WITH Sales7 AS (
    SELECT si.ProductID, SUM(si.Quantity) AS Qty7
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= DATEADD(DAY, -6, CAST('2026-12-19' AS date))
      AND so.SaleTime < DATEADD(DAY, 1, CAST('2026-12-19' AS date))
    GROUP BY si.ProductID
)
SELECT p.ProductID, p.ProductName, s.Qty7 AS SalesQty7, i.Quantity AS Quantity, i.MinQuantity
FROM Sales7 s
JOIN dbo.Product p ON p.ProductID = s.ProductID
JOIN dbo.Inventory i ON i.ProductID = p.ProductID
WHERE s.Qty7 >= 3
  AND i.Quantity < i.MinQuantity
ORDER BY s.Qty7 DESC, p.ProductID ASC;
```

**实际结果**

| ProductID | ProductName | SalesQty7 | Quantity | MinQuantity |
| --- | --- | --- | --- | --- |
| 1 | 可口可乐 | 22 | 6 | 20 |
| 6 | 黑色中性笔 | 3 | 0 | 5 |

**参考结果**

| ProductID | ProductName | SoldQuantity | Quantity | MinQuantity |
| --- | --- | --- | --- | --- |
| 1 | 可口可乐 | 22 | 6 | 20 |
| 6 | 黑色中性笔 | 3 | 0 | 5 |

未提交修订稿。
