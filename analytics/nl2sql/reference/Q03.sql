SELECT s.SaleNo, s.SaleTime, s.PayableAmount
FROM dbo.SaleOrder AS s
WHERE s.Status = 'COMPLETED'
ORDER BY s.SaleNo;
