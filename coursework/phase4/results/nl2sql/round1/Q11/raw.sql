WITH RecentSales AS (
    SELECT DISTINCT si.ProductID
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= DATEADD(DAY, -29, CAST('2026-12-19' AS date))
      AND so.SaleTime < DATEADD(DAY, 1, CAST('2026-12-19' AS date))
)
SELECT p.ProductID, p.ProductName
FROM dbo.Product p
LEFT JOIN RecentSales rs ON p.ProductID = rs.ProductID
WHERE rs.ProductID IS NULL
ORDER BY p.ProductID;
