WITH DateRange AS (
    SELECT DATEADD(DAY, -29, CAST('2026-12-19' AS date)) AS StartDate,
           CAST('2026-12-19' AS date) AS EndDate
),
SoldProducts AS (
    SELECT DISTINCT si.ProductID
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    CROSS JOIN DateRange dr
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= dr.StartDate
      AND so.SaleTime < DATEADD(DAY, 1, dr.EndDate)
)
SELECT p.ProductID, p.ProductName
FROM dbo.Product p
WHERE NOT EXISTS (
    SELECT 1 FROM SoldProducts sp WHERE sp.ProductID = p.ProductID
)
ORDER BY p.ProductID;
