WITH member_orders AS (
    SELECT u.UserID, o.SaleID, o.PayableAmount
    FROM app.AppUser AS u
    JOIN app.SaleOwner AS own ON own.UserID = u.UserID
    JOIN dbo.SaleOrder AS o ON o.SaleID = own.SaleID
    WHERE u.RoleName = 'CUSTOMER' AND o.Status = 'COMPLETED'
), spending AS (
    SELECT UserID, SUM(PayableAmount) AS PaidTotal
    FROM member_orders
    GROUP BY UserID
), variety AS (
    SELECT m.UserID, COUNT(DISTINCT i.ProductID) AS DistinctProducts
    FROM member_orders AS m
    JOIN dbo.SaleItem AS i ON i.SaleID = m.SaleID
    GROUP BY m.UserID
), members AS (
    SELECT u.UserID, COALESCE(v.DistinctProducts, 0) AS DistinctProducts,
           COALESCE(s.PaidTotal, 0) AS PaidTotal
    FROM app.AppUser AS u
    LEFT JOIN spending AS s ON s.UserID = u.UserID
    LEFT JOIN variety AS v ON v.UserID = u.UserID
    WHERE u.RoleName = 'CUSTOMER'
)
SELECT UserID, DistinctProducts, PaidTotal,
       CASE WHEN PaidTotal * COUNT_BIG(*) OVER () > SUM(PaidTotal) OVER ()
            THEN 1 ELSE 0 END AS AboveAverage
FROM members
ORDER BY UserID;
