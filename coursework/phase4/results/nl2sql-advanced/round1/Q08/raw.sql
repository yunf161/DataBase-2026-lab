WITH MemberSpending AS (
    SELECT u.UserID,
           ISNULL(SUM(o.PayableAmount), 0) AS TotalPaid,
           COUNT(DISTINCT i.ProductID) AS ProductKinds
    FROM app.AppUser u
    LEFT JOIN app.SaleOwner so ON so.UserID = u.UserID
    LEFT JOIN dbo.SaleOrder o ON o.SaleID = so.SaleID AND o.Status = 'COMPLETED'
    LEFT JOIN dbo.SaleItem i ON i.SaleID = o.SaleID
    GROUP BY u.UserID
),
AvgSpending AS (
    SELECT CAST(AVG(TotalPaid) AS decimal(18,6)) AS AvgPaid
    FROM MemberSpending
)
SELECT m.UserID,
       m.ProductKinds AS 不同商品种数,
       CAST(m.TotalPaid AS decimal(12,2)) AS 累计实付金额,
       CASE WHEN m.TotalPaid > a.AvgPaid THEN 1 ELSE 0 END AS 是否高于平均
FROM MemberSpending m
CROSS JOIN AvgSpending a
ORDER BY m.UserID ASC;
