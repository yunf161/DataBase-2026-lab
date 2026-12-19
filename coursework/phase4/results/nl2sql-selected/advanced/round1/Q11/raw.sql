WITH MemberOrders AS (
    SELECT o.SaleID,
           o.SaleTime,
           o.PayableAmount,
           u.UserID AS MemberID
    FROM dbo.SaleOrder AS o
    INNER JOIN app.SaleOwner AS so ON so.SaleID = o.SaleID
    INNER JOIN app.AppUser AS u ON u.UserID = so.UserID
    WHERE o.Status = 'COMPLETED'
      AND u.RoleName = 'CUSTOMER'
),
WindowStats AS (
    SELECT m.MemberID,
           e.SaleTime AS WindowEnd,
           COUNT(DISTINCT o.SaleID) AS OrderCount,
           SUM(o.PayableAmount) AS TotalPayable
    FROM (SELECT DISTINCT MemberID, SaleTime FROM MemberOrders) AS e
    INNER JOIN MemberOrders AS m
        ON m.MemberID = e.MemberID
       AND m.SaleTime > DATEADD(HOUR, -24, e.SaleTime)
       AND m.SaleTime <= e.SaleTime
    INNER JOIN dbo.SaleOrder AS o ON o.SaleID = m.SaleID
    GROUP BY m.MemberID, e.SaleTime
),
Ranked AS (
    SELECT MemberID,
           WindowEnd,
           OrderCount,
           TotalPayable,
           ROW_NUMBER() OVER (PARTITION BY MemberID
                              ORDER BY TotalPayable DESC, WindowEnd ASC) AS rn
    FROM WindowStats
)
SELECT MemberID,
       WindowEnd,
       OrderCount,
       TotalPayable
FROM Ranked
WHERE rn = 1
ORDER BY MemberID;
