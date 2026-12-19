WITH baskets AS (
    SELECT DISTINCT i.SaleID, i.ProductID
    FROM dbo.SaleOrder AS o
    JOIN dbo.SaleItem AS i ON i.SaleID = o.SaleID
    WHERE o.Status = 'COMPLETED'
), frequencies AS (
    SELECT ProductID, COUNT_BIG(*) AS OrdersWithProduct
    FROM baskets
    GROUP BY ProductID
), pairs AS (
    SELECT a.ProductID AS ProductA, b.ProductID AS ProductB,
           COUNT_BIG(*) AS JointOrders
    FROM baskets AS a
    JOIN baskets AS b ON b.SaleID = a.SaleID AND b.ProductID <> a.ProductID
    GROUP BY a.ProductID, b.ProductID
), scored AS (
    SELECT ProductA, ProductB, JointOrders,
           MAX(JointOrders) OVER (PARTITION BY ProductA) AS BestCount
    FROM pairs
)
SELECT s.ProductA, s.ProductB, s.JointOrders,
       CAST(CAST(s.JointOrders AS decimal(19, 0)) / f.OrdersWithProduct
            AS decimal(5, 4)) AS Confidence
FROM scored AS s
JOIN frequencies AS f ON f.ProductID = s.ProductA
WHERE s.JointOrders = s.BestCount
ORDER BY s.ProductA, s.ProductB;
