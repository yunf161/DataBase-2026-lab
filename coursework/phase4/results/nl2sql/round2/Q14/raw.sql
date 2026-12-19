WITH CompletedLine AS (
    SELECT si.ProductID, si.Quantity
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
),
ProductSales AS (
    SELECT p.CategoryID, p.ProductID, p.ProductName, SUM(cl.Quantity) AS TotalQty
    FROM dbo.Product p
    JOIN CompletedLine cl ON cl.ProductID = p.ProductID
    GROUP BY p.CategoryID, p.ProductID, p.ProductName
),
Ranked AS (
    SELECT CategoryID, ProductID, ProductName, TotalQty,
           RANK() OVER (PARTITION BY CategoryID ORDER BY TotalQty DESC) AS rn
    FROM ProductSales
)
SELECT CategoryID, ProductID, ProductName, TotalQty
FROM Ranked
WHERE rn = 1
ORDER BY CategoryID, ProductID;
