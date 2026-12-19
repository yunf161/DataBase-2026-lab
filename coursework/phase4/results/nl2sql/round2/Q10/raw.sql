SELECT
    COUNT(o.SaleID) AS MemberOrderCount,
    ISNULL(SUM(o.DiscountAmount), 0) AS TotalDiscountAmount
FROM dbo.SaleOrder AS o
WHERE o.Status = 'COMPLETED'
  AND dbo.fn_IsMemberOrder(o.SaleID) = 1;
