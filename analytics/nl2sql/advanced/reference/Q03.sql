WITH Ranked AS (
    SELECT o.UserID, s.SaleID, s.SaleTime,
           ROW_NUMBER() OVER (PARTITION BY o.UserID ORDER BY s.SaleTime, s.SaleID) AS rn
    FROM app.SaleOwner AS o
    JOIN dbo.SaleOrder AS s ON s.SaleID = o.SaleID
    WHERE s.Status = 'COMPLETED' AND s.SaleTime < '20261220'
)
SELECT u.UserID, a.SaleID AS FirstSaleID, a.SaleTime AS FirstTime,
       b.SaleID AS SecondSaleID, b.SaleTime AS SecondTime,
       CASE WHEN b.SaleTime <= DATEADD(hour, 168, a.SaleTime) THEN 1 ELSE 0 END AS Repeat7Days
FROM app.AppUser AS u
LEFT JOIN Ranked AS a ON a.UserID = u.UserID AND a.rn = 1
LEFT JOIN Ranked AS b ON b.UserID = u.UserID AND b.rn = 2
WHERE u.RoleName = 'CUSTOMER'
ORDER BY u.UserID;
