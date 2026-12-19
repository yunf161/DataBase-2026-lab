WITH ValidItems AS (
    SELECT so.SaleID, si.ProductID
    FROM dbo.SaleOrder AS so
    JOIN dbo.SaleItem AS si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
),
MemberItems AS (
    SELECT DISTINCT v.UserID, v.ItemProductID
    FROM (
        SELECT su.UserID, vi.ProductID AS ItemProductID
        FROM ValidItems AS vi
        JOIN app.SaleOwner AS so2 ON so2.SaleID = vi.SaleID
        JOIN app.AppUser AS su ON su.UserID = so2.UserID
        WHERE su.RoleName = 'CUSTOMER'
    ) AS v
),
BoughtProducts AS (
    SELECT DISTINCT su.UserID, vi.ProductID
    FROM ValidItems AS vi
    JOIN app.SaleOwner AS so2 ON so2.SaleID = vi.SaleID
    JOIN app.AppUser AS su ON su.UserID = so2.UserID
    WHERE su.RoleName = 'CUSTOMER'
),
ActiveProducts AS (
    SELECT p.ProductID
    FROM dbo.Product AS p
    JOIN dbo.Category AS c ON c.CategoryID = p.CategoryID
    WHERE p.Status = 1 AND c.Status = 1
),
Votes AS (
    SELECT m.UserID AS MemberID, cand.ProductID, COUNT(DISTINCT sim.UserID) AS VoteCount
    FROM MemberItems AS m
    JOIN MemberItems AS sim
      ON sim.ItemProductID = m.ItemProductID
     AND sim.UserID <> m.UserID
    JOIN BoughtProducts AS cand
      ON cand.UserID = sim.UserID
    JOIN ActiveProducts AS ap ON ap.ProductID = cand.ProductID
    WHERE NOT EXISTS (
        SELECT 1 FROM BoughtProducts AS own
        WHERE own.UserID = m.UserID AND own.ProductID = cand.ProductID
    )
    GROUP BY m.UserID, cand.ProductID
),
MaxVotes AS (
    SELECT MemberID, ProductID, VoteCount
    FROM (
        SELECT MemberID, ProductID, VoteCount,
               RANK() OVER (PARTITION BY MemberID ORDER BY VoteCount DESC) AS rk
        FROM Votes
    ) AS t
    WHERE rk = 1
)
SELECT m.MemberID, mv.ProductID AS RecommendedProductID, mv.VoteCount
FROM MaxVotes AS mv
JOIN (
    SELECT DISTINCT su.UserID AS MemberID
    FROM dbo.SaleOrder AS so
    JOIN dbo.SaleItem AS si ON si.SaleID = so.SaleID
    JOIN app.SaleOwner AS o ON o.SaleID = so.SaleID
    JOIN app.AppUser AS su ON su.UserID = o.UserID
    WHERE so.Status = 'COMPLETED' AND su.RoleName = 'CUSTOMER'
) AS m ON m.MemberID = mv.MemberID
ORDER BY mv.MemberID, RecommendedProductID
