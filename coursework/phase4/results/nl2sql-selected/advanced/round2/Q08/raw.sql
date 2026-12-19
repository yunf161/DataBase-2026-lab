WITH MemberSpend AS (
    SELECT
        u.UserID,
        SUM(o.PayableAmount) AS TotalPaid
    FROM app.AppUser AS u
    LEFT JOIN app.SaleOwner AS so
        ON so.UserID = u.UserID
    LEFT JOIN dbo.SaleOrder AS o
        ON o.SaleID = so.SaleID
        AND o.Status = 'COMPLETED'
        AND dbo.fn_IsMemberOrder(o.SaleID) = 1
    GROUP BY u.UserID
),
MemberProduct AS (
    SELECT
        u.UserID,
        COUNT(DISTINCT si.ProductID) AS ProductKinds
    FROM app.AppUser AS u
    LEFT JOIN app.SaleOwner AS so
        ON so.UserID = u.UserID
    LEFT JOIN dbo.SaleOrder AS o
        ON o.SaleID = so.SaleID
        AND o.Status = 'COMPLETED'
        AND dbo.fn_IsMemberOrder(o.SaleID) = 1
    LEFT JOIN dbo.SaleItem AS si
        ON si.SaleID = o.SaleID
    GROUP BY u.UserID
),
MemberAvg AS (
    SELECT AVG(CONVERT(decimal(19,6), TotalPaid)) AS AvgPaid
    FROM MemberSpend
)
SELECT
    ms.UserID,
    mp.ProductKinds,
    CONVERT(decimal(14,2), ISNULL(ms.TotalPaid, 0)) AS TotalPaid,
    CASE WHEN ISNULL(ms.TotalPaid, 0) > ma.AvgPaid THEN 1 ELSE 0 END AS AboveAvg
FROM MemberSpend AS ms
JOIN MemberProduct AS mp
    ON mp.UserID = ms.UserID
CROSS JOIN MemberAvg AS ma
ORDER BY ms.UserID ASC;
