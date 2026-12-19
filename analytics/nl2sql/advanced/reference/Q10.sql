WITH purchases AS (
    SELECT DISTINCT o.UserID, i.ProductID
    FROM app.SaleOwner o JOIN dbo.SaleOrder s ON s.SaleID=o.SaleID
    JOIN dbo.SaleItem i ON i.SaleID=s.SaleID
    WHERE s.Status='COMPLETED' AND dbo.fn_IsMemberOrder(s.SaleID)=1
), peers AS (
    SELECT DISTINCT a.UserID, b.UserID AS PeerID
    FROM purchases a JOIN purchases b ON b.ProductID=a.ProductID AND b.UserID<>a.UserID
), votes AS (
    SELECT h.UserID,p.ProductID,COUNT(*) AS Votes
    FROM peers h JOIN purchases p ON p.UserID=h.PeerID
    JOIN dbo.Product g ON g.ProductID=p.ProductID AND g.Status=1
    JOIN dbo.Category c ON c.CategoryID=g.CategoryID AND c.Status=1
    WHERE NOT EXISTS (SELECT 1 FROM purchases t WHERE t.UserID=h.UserID AND t.ProductID=p.ProductID)
    GROUP BY h.UserID,p.ProductID
)
SELECT a.UserID,a.ProductID,a.Votes FROM votes a
WHERE NOT EXISTS (SELECT 1 FROM votes b WHERE b.UserID=a.UserID AND b.Votes>a.Votes)
ORDER BY a.UserID,a.ProductID;
