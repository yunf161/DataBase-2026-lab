SELECT SaleNo, SaleTime, PayableAmount
FROM dbo.SaleOrder
WHERE Status = 'COMPLETED'
ORDER BY SaleTime, SaleNo;
