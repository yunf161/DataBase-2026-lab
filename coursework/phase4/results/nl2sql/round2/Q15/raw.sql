WITH RecentSales AS (
    SELECT si.ProductID,
           SUM(si.Quantity) AS TotalQty
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= '2026-12-13'
      AND so.SaleTime < '2026-12-20'
    GROUP BY si.ProductID
)
SELECT p.ProductID,
       p.ProductName,
       rs.TotalQty AS SalesQty,
       i.Quantity AS CurrentStock,
       i.MinQuantity
FROM dbo.Product p
JOIN dbo.Inventory i ON i.ProductID = p.ProductID
JOIN RecentSales rs ON rs.ProductID = p.ProductID
WHERE rs.TotalQty >= 3
  AND i.Quantity < i.MinQuantity
ORDER BY rs.TotalQty DESC, p.ProductID ASC;
