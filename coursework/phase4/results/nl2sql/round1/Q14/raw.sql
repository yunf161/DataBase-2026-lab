WITH CompletedSales AS (
    SELECT si.ProductID, si.Quantity
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
ProductSales AS (
    SELECT p.ProductID, p.ProductName, p.CategoryID, SUM(cs.Quantity) AS TotalQty
    FROM dbo.Product p
    JOIN CompletedSales cs ON cs.ProductID = p.ProductID
    GROUP BY p.ProductID, p.ProductName, p.CategoryID
),
CategoryProducts AS (
    SELECT ps.CategoryID, ps.ProductID, ps.ProductName, ps.TotalQty,
           RANK() OVER (PARTITION BY ps.CategoryID ORDER BY ps.TotalQty DESC) AS rk
    FROM ProductSales ps
    JOIN dbo.Category c ON c.CategoryID = ps.CategoryID
)
SELECT CategoryID, ProductID, ProductName, TotalQty
FROM CategoryProducts
WHERE rk = 1
ORDER BY CategoryID, ProductID;
