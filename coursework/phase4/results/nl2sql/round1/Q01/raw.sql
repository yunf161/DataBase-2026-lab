SELECT p.ProductID, p.ProductName, p.SalePrice
FROM dbo.Product AS p
INNER JOIN dbo.Category AS c ON p.CategoryID = c.CategoryID
WHERE p.Status = 1 AND c.Status = 1
ORDER BY p.ProductID;
