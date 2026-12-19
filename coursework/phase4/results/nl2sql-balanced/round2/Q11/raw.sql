WITH CompletedItems AS (
    SELECT DISTINCT si.SaleID, si.ProductID
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
ItemOrderCnt AS (
    SELECT ProductID, COUNT(*) AS OrderCnt
    FROM CompletedItems
    GROUP BY ProductID
),
Pairs AS (
    SELECT a.ProductID AS A, b.ProductID AS B, COUNT(*) AS CoCnt
    FROM CompletedItems a
    JOIN CompletedItems b
      ON a.SaleID = b.SaleID
     AND a.ProductID <> b.ProductID
    GROUP BY a.ProductID, b.ProductID
),
Ranked AS (
    SELECT p.A, p.B, p.CoCnt,
           ROW_NUMBER() OVER (PARTITION BY p.A ORDER BY p.CoCnt DESC, p.B ASC) AS rn
    FROM Pairs p
)
SELECT r.A, r.B, r.CoCnt,
       CAST(ROUND(CAST(r.CoCnt AS decimal(10,4)) / x.OrderCnt, 4) AS decimal(5,4)) AS Confidence
FROM Ranked r
JOIN ItemOrderCnt x ON x.ProductID = r.A
WHERE r.rn = 1
ORDER BY r.A, r.B;
