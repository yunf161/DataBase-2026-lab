SELECT c.CategoryID,
       c.CategoryName,
       ISNULL(SUM(si.LineAmount), 0) AS PreDiscountSales
FROM dbo.Category AS c
LEFT JOIN dbo.Product AS p
    ON p.CategoryID = c.CategoryID
LEFT JOIN dbo.SaleItem AS si
    ON si.ProductID = p.ProductID
LEFT JOIN dbo.SaleOrder AS so
    ON so.SaleID = si.SaleID
   AND so.Status = 'COMPLETED'
GROUP BY c.CategoryID, c.CategoryName
ORDER BY c.CategoryID;
