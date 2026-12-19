SELECT COALESCE(SUM(s.PayableAmount), 0) AS NetSales
FROM dbo.SaleOrder AS s
WHERE s.Status = 'COMPLETED'
  AND s.SaleTime >= '20261213'
  AND s.SaleTime < '20261220';
