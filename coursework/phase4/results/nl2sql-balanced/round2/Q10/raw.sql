WITH CompletedItem AS
(
    SELECT
        si.SaleID,
        si.ProductID,
        si.LineAmount,
        so.TotalAmount,
        so.DiscountAmount
    FROM dbo.SaleItem AS si
    INNER JOIN dbo.SaleOrder AS so
        ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
ItemShare AS
(
    SELECT
        SaleID,
        ProductID,
        LineAmount,
        TotalAmount,
        DiscountAmount,
        CASE
            WHEN TotalAmount = 0 THEN CAST(0.00 AS decimal(12,2))
            ELSE CAST(ROUND(DiscountAmount * LineAmount / TotalAmount, 2) AS decimal(12,2))
        END AS RoundedDiscount
    FROM CompletedItem
),
OrderAdjust AS
(
    SELECT
        SaleID,
        DiscountAmount,
        SUM(RoundedDiscount) AS SumRoundedDiscount,
        ROW_NUMBER() OVER (
            PARTITION BY SaleID
            ORDER BY LineAmount DESC, ProductID ASC
        ) AS RowNum
    FROM ItemShare
    GROUP BY SaleID, DiscountAmount
),
OrderRow AS
(
    SELECT
        s.SaleID,
        s.ProductID,
        s.LineAmount,
        s.RoundedDiscount,
        ROW_NUMBER() OVER (
            PARTITION BY s.SaleID
            ORDER BY s.LineAmount DESC, s.ProductID ASC
        ) AS PickRowNum,
        o.DiscountAmount - o.SumRoundedDiscount AS Residual
    FROM ItemShare AS s
    INNER JOIN OrderAdjust AS o
        ON o.SaleID = s.SaleID
),
Allocated AS
(
    SELECT
        ProductID,
        SaleID,
        LineAmount,
        RoundedDiscount + CASE
            WHEN PickRowNum = 1 THEN Residual
            ELSE CAST(0.00 AS decimal(12,2))
        END AS AllocatedDiscount
    FROM OrderRow
),
PerProduct AS
(
    SELECT
        ProductID,
        SUM(AllocatedDiscount) AS TotalDiscount,
        SUM(LineAmount - AllocatedDiscount) AS TotalNetReceipt
    FROM Allocated
    GROUP BY ProductID
)
SELECT
    p.ProductID,
    CAST(ISNULL(pp.TotalDiscount, 0.00) AS decimal(18,2)) AS TotalAllocatedDiscount,
    CAST(ISNULL(pp.TotalNetReceipt, 0.00) AS decimal(18,2)) AS TotalNetReceipt
FROM dbo.Product AS p
LEFT JOIN PerProduct AS pp
    ON pp.ProductID = p.ProductID
ORDER BY p.ProductID ASC;
