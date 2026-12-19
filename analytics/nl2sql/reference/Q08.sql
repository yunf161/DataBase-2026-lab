WITH category_sales AS (
    SELECT p.CategoryID, SUM(i.LineAmount) AS GrossSales
    FROM dbo.SaleOrder AS s
    JOIN dbo.SaleItem AS i ON i.SaleID = s.SaleID
    JOIN dbo.Product AS p ON p.ProductID = i.ProductID
    WHERE s.Status = 'COMPLETED'
    GROUP BY p.CategoryID
)
SELECT c.CategoryID, c.CategoryName, COALESCE(cs.GrossSales, 0) AS GrossSales
FROM dbo.Category AS c
LEFT JOIN category_sales AS cs ON cs.CategoryID = c.CategoryID
ORDER BY c.CategoryID;
