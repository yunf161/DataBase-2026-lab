WITH Purchases AS (
    SELECT o.UserID, s.SaleID, s.SaleTime,
           ROW_NUMBER() OVER (PARTITION BY o.UserID ORDER BY s.SaleTime ASC, s.SaleID ASC) AS rn
    FROM dbo.SaleOrder s
    JOIN app.SaleOwner o ON o.SaleID = s.SaleID
    JOIN app.AppUser u ON u.UserID = o.UserID
    WHERE s.Status = 'COMPLETED' AND u.RoleName = 'CUSTOMER'
)
SELECT u.UserID,
       p1.SaleID AS FirstSaleID,
       p1.SaleTime AS FirstSaleTime,
       p2.SaleID AS SecondSaleID,
       p2.SaleTime AS SecondSaleTime,
       CASE WHEN p2.SaleTime IS NOT NULL
             AND DATEDIFF(SECOND, p1.SaleTime, p2.SaleTime) <= 168 * 3600
            THEN 1 ELSE 0 END AS Repurchase7Days
FROM app.AppUser u
LEFT JOIN Purchases p1 ON p1.UserID = u.UserID AND p1.rn = 1
LEFT JOIN Purchases p2 ON p2.UserID = u.UserID AND p2.rn = 2
WHERE u.RoleName = 'CUSTOMER'
ORDER BY u.UserID ASC;
