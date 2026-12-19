SELECT COALESCE(SUM(so.PayableAmount), 0) AS TotalPayable
FROM dbo.SaleOrder AS so
WHERE so.Status = 'COMPLETED'
  AND so.SaleTime >= '2026-12-13 00:00:00'
  AND so.SaleTime < '2026-12-20 00:00:00';
