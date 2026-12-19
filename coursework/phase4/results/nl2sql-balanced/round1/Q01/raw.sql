SELECT p.ProductID, p.ProductName, p.SalePrice
FROM dbo.Product p
JOIN dbo.Category c ON c.CategoryID = p.CategoryID
WHERE p.Status = 1 AND c.Status = 1
ORDER BY p.ProductID;
