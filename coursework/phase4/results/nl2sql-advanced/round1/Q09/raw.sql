WITH ProductSales AS (
    SELECT si.ProductID,
           SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
),
Ranked AS (
    SELECT ProductID,
           TotalQty,
           TotalQty AS TierQty,
           SUM(TotalQty) OVER (PARTITION BY TotalQty) AS TierTotal,
           SUM(TotalQty) OVER (ORDER BY TotalQty DESC) AS RunningTotal
    FROM ProductSales
),
Grand AS (
    SELECT SUM(TotalQty) AS GrandTotal
    FROM ProductSales
),
Cumulative AS (
    SELECT r.ProductID,
           r.TotalQty,
           SUM(r.TierTotal) OVER (ORDER BY r.TotalQty DESC) AS CumulativeSelected
    FROM (SELECT DISTINCT TotalQty, TierTotal FROM Ranked) d
    JOIN Ranked r ON r.TotalQty = d.TotalQty
)
SELECT c.ProductID,
       c.TotalQty AS CumulativeQty,
       c.CumulativeSelected AS CumulativeTotalQty
FROM Cumulative c
CROSS JOIN Grand g
WHERE c.CumulativeSelected - (SELECT MIN(CumulativeSelected)
                              FROM Cumulative c2
                              WHERE c2.TotalQty = c.TotalQty) < g.GrandTotal * 0.8
   OR c.TotalQty >= (SELECT MIN(TotalQty)
                     FROM Cumulative c3
                     WHERE c3.CumulativeSelected >= g.GrandTotal * 0.8)
ORDER BY c.TotalQty DESC, c.ProductID ASC;
