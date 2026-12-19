WITH MemberTotal AS (
    SELECT o.UserID,
           SUM(s.PayableAmount) AS TotalPayable
    FROM app.SaleOwner o
    JOIN app.AppUser u ON u.UserID = o.UserID AND u.RoleName = 'CUSTOMER'
    JOIN dbo.SaleOrder s ON s.SaleID = o.SaleID AND s.Status = 'COMPLETED'
    WHERE dbo.fn_IsMemberOrder(o.SaleID) = 1
    GROUP BY o.UserID
)
SELECT UserID, TotalPayable
FROM MemberTotal
WHERE TotalPayable > 100
ORDER BY UserID;
