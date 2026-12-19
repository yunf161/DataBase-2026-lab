SELECT COUNT(*) AS OrderCount, COALESCE(SUM(s.DiscountAmount), 0) AS DiscountTotal
FROM dbo.SaleOrder AS s
WHERE s.Status = 'COMPLETED' AND dbo.fn_IsMemberOrder(s.SaleID) = 1;
