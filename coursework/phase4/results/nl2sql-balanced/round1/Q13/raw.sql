WITH ProductSales AS (
    SELECT
        si.ProductID,
        SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
),
QtyTiers AS (
    SELECT
        ProductID,
        TotalQty,
        DENSE_RANK() OVER (ORDER BY TotalQty DESC) AS TierRank
    FROM ProductSales
),
TierSum AS (
    SELECT
        ProductID,
        TotalQty,
        TierRank,
        SUM(TotalQty) OVER (PARTITION BY TierRank) AS TierQty
    FROM QtyTiers
),
RunningTier AS (
    SELECT
        ProductID,
        TotalQty,
        TierRank,
        SUM(TierQty) OVER (ORDER BY TierRank ROWS UNBOUNDED PRECEDING) AS CumulativeQty
    FROM TierSum
),
GrandTotal AS (
    SELECT SUM(TotalQty) AS TotalQty FROM ProductSales
),
Cutoff AS (
    SELECT MIN(TierRank) AS MaxTierRank
    FROM RunningTier rt
    CROSS JOIN GrandTotal g
    WHERE rt.CumulativeQty >= g.TotalQty * 0.8
)
SELECT
    rt.ProductID,
    rt.TotalQty,
    rt.CumulativeQty
FROM RunningTier rt
CROSS JOIN Cutoff c
WHERE rt.TierRank <= c.MaxTierRank
ORDER BY rt.TotalQty DESC, rt.ProductID ASC;
