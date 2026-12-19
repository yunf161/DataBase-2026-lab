WITH MemberOrders AS (
    SELECT DISTINCT so.SaleID, ao.UserID
    FROM dbo.SaleOrder so
    JOIN app.SaleOwner ao ON ao.SaleID = so.SaleID
    JOIN app.AppUser au ON au.UserID = ao.UserID
    WHERE so.Status = 'COMPLETED'
      AND au.RoleName = 'CUSTOMER'
      AND dbo.fn_IsMemberOrder(so.SaleID) = 1
),
MemberPurchases AS (
    SELECT DISTINCT mo.UserID, si.ProductID
    FROM MemberOrders mo
    JOIN dbo.SaleItem si ON si.SaleID = mo.SaleID
),
SimilarPairs AS (
    SELECT DISTINCT m1.UserID AS MemberID, m2.UserID AS OtherMemberID
    FROM MemberPurchases m1
    JOIN MemberPurchases m2 ON m1.ProductID = m2.ProductID
                            AND m1.UserID <> m2.UserID
),
CandidateVotes AS (
    SELECT sp.MemberID, mp.ProductID AS RecommendedProductID,
           COUNT(DISTINCT sp.OtherMemberID) AS VoteCount
    FROM SimilarPairs sp
    JOIN MemberPurchases mp ON mp.UserID = sp.OtherMemberID
    JOIN dbo.Product p ON p.ProductID = mp.ProductID
    JOIN dbo.Category c ON c.CategoryID = p.CategoryID
    WHERE p.Status = 1
      AND c.Status = 1
      AND NOT EXISTS (
          SELECT 1
          FROM MemberPurchases own
          WHERE own.UserID = sp.MemberID
            AND own.ProductID = mp.ProductID
      )
    GROUP BY sp.MemberID, mp.ProductID
),
Ranked AS (
    SELECT MemberID, RecommendedProductID, VoteCount,
           MAX(VoteCount) OVER (PARTITION BY MemberID) AS MaxVotes
    FROM CandidateVotes
)
SELECT MemberID, RecommendedProductID, VoteCount
FROM Ranked
WHERE VoteCount = MaxVotes
ORDER BY MemberID, RecommendedProductID;
