-- Codex 复核修订，单独验证，不计入模型得分。明细只计算种数，展示金额与均值判断都采用按单累计的实付。
WITH MemberSpend AS (
    SELECT
        u.UserID,
        COUNT(DISTINCT si.ProductID) AS DistinctProductCount
    FROM app.AppUser AS u
    LEFT JOIN app.SaleOwner AS so ON so.UserID = u.UserID
    LEFT JOIN dbo.SaleOrder AS o ON o.SaleID = so.SaleID AND o.Status = 'COMPLETED'
    LEFT JOIN dbo.SaleItem AS si ON si.SaleID = o.SaleID
    WHERE u.RoleName = 'CUSTOMER'
    GROUP BY u.UserID
),
MemberTotal AS (
    SELECT
        u.UserID,
        (SELECT SUM(o.PayableAmount)
         FROM app.SaleOwner AS so
         JOIN dbo.SaleOrder AS o ON o.SaleID = so.SaleID AND o.Status = 'COMPLETED'
         WHERE so.UserID = u.UserID) AS TotalPayable
    FROM app.AppUser AS u
    WHERE u.RoleName = 'CUSTOMER'
)
SELECT
    ms.UserID,
    ms.DistinctProductCount,
    ISNULL(mt.TotalPayable, 0) AS TotalPayable,
    CASE WHEN ISNULL(mt.TotalPayable, 0) > (SELECT AVG(ISNULL(t.TotalPayable, 0)) FROM MemberTotal AS t)
         THEN 1 ELSE 0 END AS IsAboveAverage
FROM MemberSpend AS ms
JOIN MemberTotal AS mt ON mt.UserID = ms.UserID
ORDER BY ms.UserID;
