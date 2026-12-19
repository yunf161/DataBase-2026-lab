WITH CompletedOrders AS (
    SELECT DISTINCT si.SaleID, si.ProductID
    FROM dbo.SaleItem AS si
    INNER JOIN dbo.SaleOrder AS so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
OrderProductCount AS (
    SELECT SaleID, COUNT(*) AS ProductCnt
    FROM CompletedOrders
    GROUP BY SaleID
),
Pairs AS (
    SELECT a.ProductID AS A, b.ProductID AS B, COUNT(DISTINCT a.SaleID) AS CoCnt
    FROM CompletedOrders AS a
    INNER JOIN CompletedOrders AS b
        ON a.SaleID = b.SaleID
       AND a.ProductID <> b.ProductID
    GROUP BY a.ProductID, b.ProductID
),
OrderCntA AS (
    SELECT ProductID, COUNT(DISTINCT SaleID) AS OrderCnt
    FROM CompletedOrders
    GROUP BY ProductID
),
Ranked AS (
    SELECT p.A, p.B, p.CoCnt,
           RANK() OVER (PARTITION BY p.A ORDER BY p.CoCnt DESC) AS rnk
    FROM Pairs AS p
)
SELECT r.A AS ProductIDA,
       r.B AS ProductIDB,
       r.CoCnt AS CoOrderCount,
       CAST(ROUND(CAST(r.CoCnt AS decimal(10,4)) / CAST(oa.OrderCnt AS decimal(10,4)), 4) AS decimal(5,4)) AS Confidence
FROM Ranked AS r
INNER JOIN OrderCntA AS oa ON oa.ProductID = r.A
WHERE r.rnk = 1
ORDER BY r.A, r.B;
