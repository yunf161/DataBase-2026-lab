WITH SalesByCategory AS (
    SELECT p.CategoryID,
           SUM(si.LineAmount) AS TotalLineAmount
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    JOIN dbo.Product p ON p.ProductID = si.ProductID
    WHERE so.Status = 'COMPLETED'
    GROUP BY p.CategoryID
)
SELECT c.CategoryID,
       c.CategoryName,
       ISNULL(sc.TotalLineAmount, 0) AS TotalSales
FROM dbo.Category c
LEFT JOIN SalesByCategory sc ON sc.CategoryID = c.CategoryID
ORDER BY c.CategoryID;
