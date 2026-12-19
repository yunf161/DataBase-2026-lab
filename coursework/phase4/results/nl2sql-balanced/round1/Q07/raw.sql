WITH SalesByCategory AS (
    SELECT p.CategoryID,
           SUM(si.LineAmount) AS GrossSales
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON si.SaleID = so.SaleID
    JOIN dbo.Product p ON si.ProductID = p.ProductID
    WHERE so.Status = 'COMPLETED'
    GROUP BY p.CategoryID
)
SELECT c.CategoryID,
       c.CategoryName,
       ISNULL(s.GrossSales, 0) AS GrossSales
FROM dbo.Category c
LEFT JOIN SalesByCategory s ON c.CategoryID = s.CategoryID
ORDER BY c.CategoryID;
