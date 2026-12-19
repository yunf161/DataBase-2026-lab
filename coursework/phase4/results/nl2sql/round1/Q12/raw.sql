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
