WITH MemberOrders AS (
    SELECT DISTINCT so.SaleID, o.UserID
    FROM dbo.SaleOrder so
    JOIN app.SaleOwner o ON o.SaleID = so.SaleID
    JOIN app.AppUser u ON u.UserID = o.UserID AND u.RoleName = 'CUSTOMER'
    WHERE so.Status = 'COMPLETED'
),
MemberProducts AS (
    SELECT DISTINCT mo.UserID, si.ProductID
    FROM MemberOrders mo
    JOIN dbo.SaleItem si ON si.SaleID = mo.SaleID
),
ActiveProducts AS (
    SELECT p.ProductID
    FROM dbo.Product p
    JOIN dbo.Category c ON c.CategoryID = p.CategoryID
    WHERE p.Status = 1 AND c.Status = 1
),
Votes AS (
    SELECT DISTINCT mp1.UserID AS MemberID, mp2.ProductID AS ProductID, mp2.UserID AS SimilarUserID
    FROM MemberProducts mp1
    JOIN MemberProducts mp2 ON mp2.ProductID <> mp1.ProductID
    JOIN MemberProducts sp ON sp.UserID = mp2.UserID AND sp.ProductID = mp1.ProductID
    JOIN ActiveProducts ap ON ap.ProductID = mp2.ProductID
    WHERE NOT EXISTS (
        SELECT 1 FROM MemberProducts own
        WHERE own.UserID = mp1.UserID AND own.ProductID = mp2.ProductID
    )
    AND mp1.UserID <> mp2.UserID
),
VoteCounts AS (
    SELECT MemberID, ProductID, COUNT(DISTINCT SimilarUserID) AS VoteCount
    FROM Votes
    GROUP BY MemberID, ProductID
),
Ranked AS (
    SELECT MemberID, ProductID, VoteCount,
           RANK() OVER (PARTITION BY MemberID ORDER BY VoteCount DESC) AS rn
    FROM VoteCounts
)
SELECT MemberID, ProductID, VoteCount
FROM Ranked
WHERE rn = 1
ORDER BY MemberID, ProductID;
