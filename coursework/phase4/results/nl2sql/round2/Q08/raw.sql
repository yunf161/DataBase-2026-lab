WITH CompletedLine AS (
    SELECT si.ProductID, si.LineAmount
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
CategorySales AS (
    SELECT p.CategoryID, SUM(cl.LineAmount) AS Amount
    FROM dbo.Product p
    JOIN CompletedLine cl ON cl.ProductID = p.ProductID
    GROUP BY p.CategoryID
)
SELECT c.CategoryID,
       c.CategoryName,
       ISNULL(cs.Amount, 0) AS SalesAmount
FROM dbo.Category c
LEFT JOIN CategorySales cs ON cs.CategoryID = c.CategoryID
ORDER BY c.CategoryID;
