SELECT p.ProductID, p.ProductName, p.CategoryID, c.CategoryName
FROM dbo.Product AS p
LEFT JOIN dbo.Category AS c ON c.CategoryID = p.CategoryID
ORDER BY p.ProductID;
