WITH ProductSales AS (
    SELECT si.ProductID,
           SUM(si.Quantity) AS SoldQty
    FROM dbo.SaleItem si
    INNER JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
),
TotalSales AS (
    SELECT SUM(SoldQty) AS TotalQty
    FROM ProductSales
),
Ranked AS (
    SELECT ProductID,
           SoldQty,
           SUM(SoldQty) OVER (PARTITION BY SoldQty) AS TierQty
    FROM ProductSales
),
Tiers AS (
    SELECT DISTINCT SoldQty, TierQty
    FROM Ranked
),
TierCum AS (
    SELECT SoldQty,
           TierQty,
           SUM(TierQty) OVER (ORDER BY SoldQty DESC
                              ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS CumQty
    FROM Tiers
),
SelectedTiers AS (
    SELECT tc.SoldQty,
           tc.CumQty
    FROM TierCum tc
    CROSS JOIN TotalSales t
    WHERE tc.CumQty <= t.TotalQty * 0.8
       OR tc.SoldQty = (
            SELECT MIN(tc2.SoldQty)
            FROM TierCum tc2
            CROSS JOIN TotalSales t2
            WHERE tc2.CumQty >= t2.TotalQty * 0.8
       )
)
SELECT r.ProductID,
       r.SoldQty AS CumulativeQty,
       st.CumQty AS StoreCumulativeQty
FROM Ranked r
INNER JOIN SelectedTiers st ON st.SoldQty = r.SoldQty
ORDER BY r.SoldQty DESC, r.ProductID ASC;
