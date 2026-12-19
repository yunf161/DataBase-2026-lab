SELECT TOP (5) p.ProductID, p.ProductName, SUM(CAST(i.Quantity AS bigint)) AS SoldQuantity
FROM dbo.SaleOrder AS s
JOIN dbo.SaleItem AS i ON i.SaleID = s.SaleID
JOIN dbo.Product AS p ON p.ProductID = i.ProductID
WHERE s.Status = 'COMPLETED'
GROUP BY p.ProductID, p.ProductName
ORDER BY SoldQuantity DESC, p.ProductID;
