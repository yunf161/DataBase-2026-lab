SELECT p.ProductID, p.ProductName, p.SalePrice
FROM dbo.Product AS p
JOIN dbo.Category AS c ON c.CategoryID = p.CategoryID
WHERE p.Status = 1 AND c.Status = 1
ORDER BY p.ProductID;
