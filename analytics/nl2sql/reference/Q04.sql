SELECT p.ProductID, p.ProductName, c.CategoryID, c.CategoryName
FROM dbo.Product AS p
JOIN dbo.Category AS c ON c.CategoryID = p.CategoryID
ORDER BY p.ProductID;
