SELECT
    ISNULL(SUM(CASE WHEN dbo.fn_IsMemberOrder(so.SaleID) = 1 THEN 1 ELSE 0 END), 0) AS 会员订单数,
    ISNULL(SUM(CASE WHEN dbo.fn_IsMemberOrder(so.SaleID) = 1 THEN so.DiscountAmount ELSE 0 END), 0) AS 优惠总额
FROM dbo.SaleOrder AS so
WHERE so.Status = N'COMPLETED';
