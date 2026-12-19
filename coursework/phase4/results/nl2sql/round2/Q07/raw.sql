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
