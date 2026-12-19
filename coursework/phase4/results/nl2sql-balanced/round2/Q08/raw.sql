WITH RankedOrders AS (
    SELECT
        u.UserID,
        so.SaleID,
        so.SaleTime,
        ROW_NUMBER() OVER (
            PARTITION BY u.UserID
            ORDER BY so.SaleTime ASC, so.SaleID ASC
        ) AS rn
    FROM app.AppUser AS u
    INNER JOIN app.SaleOwner AS o ON o.UserID = u.UserID
    INNER JOIN dbo.SaleOrder AS so ON so.SaleID = o.SaleID
    WHERE u.RoleName = 'CUSTOMER'
      AND so.Status = 'COMPLETED'
      AND so.SaleTime <= CAST('2026-12-19' AS datetime2(0)) + CAST('23:59:59' AS datetime2(0))
)
SELECT
    u.UserID,
    f.SaleID AS FirstSaleID,
    f.SaleTime AS FirstSaleTime,
    s.SaleID AS SecondSaleID,
    s.SaleTime AS SecondSaleTime,
    CASE
        WHEN s.SaleID IS NOT NULL
         AND DATEDIFF(SECOND, f.SaleTime, s.SaleTime) <= 168 * 3600
        THEN 1
        ELSE 0
    END AS IsSevenDayRepeat
FROM app.AppUser AS u
LEFT JOIN RankedOrders AS f ON f.UserID = u.UserID AND f.rn = 1
LEFT JOIN RankedOrders AS s ON s.UserID = u.UserID AND s.rn = 2
WHERE u.RoleName = 'CUSTOMER'
ORDER BY u.UserID;
