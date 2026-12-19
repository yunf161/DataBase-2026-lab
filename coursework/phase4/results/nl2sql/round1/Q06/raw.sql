SELECT ISNULL(SUM(so.PayableAmount), 0) AS TotalPayable
FROM dbo.SaleOrder AS so
WHERE so.Status = 'COMPLETED'
  AND so.SaleTime >= DATEADD(DAY, -6, CAST('2026-12-19' AS date))
  AND so.SaleTime < DATEADD(DAY, 1, CAST('2026-12-19' AS date));
