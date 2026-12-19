WITH MemberSales AS (
    SELECT o.UserID, SUM(s.PayableAmount) AS TotalPaid
    FROM app.SaleOwner o
    JOIN app.AppUser u ON u.UserID = o.UserID AND u.RoleName = 'CUSTOMER'
    JOIN dbo.SaleOrder s ON s.SaleID = o.SaleID
    WHERE s.Status = 'COMPLETED'
      AND dbo.fn_IsMemberOrder(s.SaleID) = 1
    GROUP BY o.UserID
)
SELECT UserID, TotalPaid
FROM MemberSales
WHERE TotalPaid > 100
ORDER BY UserID;
