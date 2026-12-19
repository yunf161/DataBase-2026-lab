WITH ValidSales AS (
    SELECT so.SaleID, so.SaleTime, o.UserID,
           ROW_NUMBER() OVER (PARTITION BY o.UserID ORDER BY so.SaleTime, so.SaleID) AS rn
    FROM dbo.SaleOrder AS so
    INNER JOIN app.SaleOwner AS o ON o.SaleID = so.SaleID
    INNER JOIN app.AppUser AS u ON u.UserID = o.UserID
    WHERE so.Status = 'COMPLETED'
      AND u.RoleName = 'CUSTOMER'
      AND so.SaleTime < CAST('2026-12-20' AS datetime2(0))
)
SELECT u.UserID,
       f.SaleID AS FirstSaleID,
       f.SaleTime AS FirstSaleTime,
       s.SaleID AS SecondSaleID,
       s.SaleTime AS SecondSaleTime,
       CASE WHEN s.SaleID IS NOT NULL
             AND DATEDIFF(SECOND, f.SaleTime, s.SaleTime) <= 168 * 3600
            THEN 1 ELSE 0 END AS IsSevenDayRepeat
FROM app.AppUser AS u
LEFT JOIN ValidSales AS f ON f.UserID = u.UserID AND f.rn = 1
LEFT JOIN ValidSales AS s ON s.UserID = u.UserID AND s.rn = 2
WHERE u.RoleName = 'CUSTOMER'
ORDER BY u.UserID;
