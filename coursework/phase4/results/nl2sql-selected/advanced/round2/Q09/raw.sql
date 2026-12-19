WITH ItemSales AS (
    SELECT si.ProductID,
           SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
),
Ranked AS (
    SELECT ProductID,
           TotalQty,
           SUM(TotalQty) OVER (PARTITION BY TotalQty) AS TierQty
    FROM ItemSales
),
Tiers AS (
    SELECT DISTINCT TotalQty,
           TierQty,
           SUM(TierQty) OVER (ORDER BY TotalQty DESC ROWS UNBOUNDED PRECEDING) AS CumQty,
           SUM(TierQty) OVER () AS GrandQty
    FROM Ranked
),
SelectedTiers AS (
    SELECT TotalQty,
           CumQty
    FROM Tiers
    WHERE CumQty <= GrandQty * 0.8
       OR TotalQty >= (
              SELECT MIN(TotalQty)
              FROM Tiers
              WHERE CumQty >= GrandQty * 0.8
          )
)
SELECT r.ProductID,
       r.TotalQty AS CumulativeQty,
       t.CumQty AS SelectedCumQty
FROM Ranked r
JOIN SelectedTiers t ON t.TotalQty = r.TotalQty
ORDER BY r.TotalQty DESC, r.ProductID ASC;
