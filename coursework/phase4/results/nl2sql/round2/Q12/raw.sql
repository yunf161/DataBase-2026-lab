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
