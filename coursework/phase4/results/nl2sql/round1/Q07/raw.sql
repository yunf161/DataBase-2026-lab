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
