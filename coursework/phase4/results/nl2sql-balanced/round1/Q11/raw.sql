WITH CompletedItems AS (
    SELECT DISTINCT so.SaleID, si.ProductID
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
),
ItemOrderCount AS (
    SELECT ProductID, COUNT(DISTINCT SaleID) AS OrderCount
    FROM CompletedItems
    GROUP BY ProductID
),
PairCount AS (
    SELECT a.ProductID AS AProductID,
           b.ProductID AS BProductID,
           COUNT(DISTINCT a.SaleID) AS CoOrderCount
    FROM CompletedItems a
    JOIN CompletedItems b
      ON a.SaleID = b.SaleID
     AND a.ProductID <> b.ProductID
    GROUP BY a.ProductID, b.ProductID
),
MaxPair AS (
    SELECT AProductID, MAX(CoOrderCount) AS MaxCoOrderCount
    FROM PairCount
    GROUP BY AProductID
)
SELECT pc.AProductID AS A商品ID,
       pc.BProductID AS B商品ID,
       pc.CoOrderCount AS 共同成交订单数,
       CAST(ROUND(CAST(pc.CoOrderCount AS decimal(18, 10)) / ioc.OrderCount, 4) AS decimal(5, 4)) AS 置信度
FROM PairCount pc
JOIN MaxPair mp
  ON mp.AProductID = pc.AProductID
 AND mp.MaxCoOrderCount = pc.CoOrderCount
JOIN ItemOrderCount ioc
  ON ioc.ProductID = pc.AProductID
ORDER BY pc.AProductID, pc.BProductID;
