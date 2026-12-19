WITH CompletedItems AS (
    SELECT
        si.SaleID,
        si.ProductID,
        si.LineAmount,
        so.TotalAmount,
        so.DiscountAmount
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
RawAlloc AS (
    SELECT
        SaleID,
        ProductID,
        LineAmount,
        TotalAmount,
        DiscountAmount,
        CASE
            WHEN TotalAmount = 0 THEN CAST(0 AS decimal(12,2))
            ELSE CAST(ROUND(DiscountAmount * LineAmount / TotalAmount, 2) AS decimal(12,2))
        END AS RoundedAlloc
    FROM CompletedItems
),
SaleTotals AS (
    SELECT
        SaleID,
        MAX(TotalAmount) AS TotalAmount,
        MAX(DiscountAmount) AS DiscountAmount,
        SUM(RoundedAlloc) AS SumRounded
    FROM RawAlloc
    GROUP BY SaleID
),
MaxLine AS (
    SELECT
        SaleID,
        ProductID,
        ROW_NUMBER() OVER (PARTITION BY SaleID ORDER BY LineAmount DESC, ProductID ASC) AS rn
    FROM RawAlloc
),
FinalAlloc AS (
    SELECT
        r.SaleID,
        r.ProductID,
        r.LineAmount,
        CASE
            WHEN m.rn = 1
                THEN CAST(r.RoundedAlloc + (s.DiscountAmount - s.SumRounded) AS decimal(12,2))
            ELSE r.RoundedAlloc
        END AS AllocDiscount
    FROM RawAlloc r
    JOIN SaleTotals s ON s.SaleID = r.SaleID
    JOIN MaxLine m ON m.SaleID = r.SaleID AND m.ProductID = r.ProductID
)
SELECT
    p.ProductID,
    CAST(ISNULL(SUM(f.AllocDiscount), 0) AS decimal(12,2)) AS TotalAllocDiscount,
    CAST(ISNULL(SUM(f.LineAmount - f.AllocDiscount), 0) AS decimal(12,2)) AS TotalNetRevenue
FROM dbo.Product p
LEFT JOIN FinalAlloc f ON f.ProductID = p.ProductID
GROUP BY p.ProductID
ORDER BY p.ProductID;
