WITH MemberBuy AS (
    SELECT DISTINCT ao.UserID, si.ProductID
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    JOIN app.SaleOwner ao ON ao.SaleID = so.SaleID
    JOIN app.AppUser au ON au.UserID = ao.UserID
    WHERE so.Status = 'COMPLETED'
      AND au.RoleName = 'CUSTOMER'
),
OnSale AS (
    SELECT p.ProductID
    FROM dbo.Product p
    JOIN dbo.Category c ON c.CategoryID = p.CategoryID
    WHERE p.Status = 1 AND c.Status = 1
),
Similar AS (
    SELECT DISTINCT a.UserID AS MemberID, b.UserID AS SimilarID
    FROM MemberBuy a
    JOIN MemberBuy b ON b.ProductID = a.ProductID
    WHERE a.UserID <> b.UserID
),
Candidate AS (
    SELECT s.MemberID, mb.ProductID AS ProductID, COUNT(DISTINCT s.SimilarID) AS VoteCount
    FROM Similar s
    JOIN MemberBuy mb ON mb.UserID = s.SimilarID
    JOIN OnSale o ON o.ProductID = mb.ProductID
    WHERE NOT EXISTS (
        SELECT 1 FROM MemberBuy x
        WHERE x.UserID = s.MemberID AND x.ProductID = mb.ProductID
    )
    GROUP BY s.MemberID, mb.ProductID
),
Ranked AS (
    SELECT MemberID, ProductID, VoteCount,
           RANK() OVER (PARTITION BY MemberID ORDER BY VoteCount DESC) AS rn
    FROM Candidate
)
SELECT MemberID, ProductID, VoteCount
FROM Ranked
WHERE rn = 1
ORDER BY MemberID, ProductID;
