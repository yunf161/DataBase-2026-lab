WITH MemberSpend AS (
    SELECT
        u.UserID,
        ISNULL(SUM(o.PayableAmount), 0) AS TotalPayable,
        COUNT(DISTINCT i.ProductID) AS ProductKinds
    FROM app.AppUser u
    LEFT JOIN app.SaleOwner so ON so.UserID = u.UserID
    LEFT JOIN dbo.SaleOrder o
        ON o.SaleID = so.SaleID
        AND o.Status = 'COMPLETED'
        AND dbo.fn_IsMemberOrder(o.SaleID) = 1
    LEFT JOIN dbo.SaleItem i ON i.SaleID = o.SaleID
    GROUP BY u.UserID
),
AvgSpend AS (
    SELECT AVG(CAST(TotalPayable AS decimal(19,6))) AS AvgPayable
    FROM MemberSpend
)
SELECT
    m.UserID,
    m.ProductKinds AS 不同商品种数,
    CAST(m.TotalPayable AS decimal(12,2)) AS 累计实付金额,
    CASE WHEN m.TotalPayable > a.AvgPayable THEN 1 ELSE 0 END AS 是否高于平均
FROM MemberSpend m
CROSS JOIN AvgSpend a
ORDER BY m.UserID;
