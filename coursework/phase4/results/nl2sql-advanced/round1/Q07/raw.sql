WITH CompletedItems AS (
    SELECT DISTINCT
        so.SaleID,
        si.ProductID
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
),
ProductSaleCounts AS (
    SELECT
        ProductID,
        COUNT(DISTINCT SaleID) AS SaleCount
    FROM CompletedItems
    GROUP BY ProductID
),
PairCounts AS (
    SELECT
        a.ProductID AS ProductA,
        b.ProductID AS ProductB,
        COUNT(DISTINCT a.SaleID) AS CoCount
    FROM CompletedItems a
    JOIN CompletedItems b
        ON a.SaleID = b.SaleID
       AND a.ProductID <> b.ProductID
    GROUP BY a.ProductID, b.ProductID
),
RankedPairs AS (
    SELECT
        pc.ProductA,
        pc.ProductB,
        pc.CoCount,
        ROW_NUMBER() OVER (PARTITION BY pc.ProductA ORDER BY pc.CoCount DESC) AS rn
    FROM PairCounts pc
)
SELECT
    rp.ProductA AS A_ProductID,
    rp.ProductB AS B_ProductID,
    rp.CoCount AS 共同成交订单数,
    CAST(ROUND(CAST(rp.CoCount AS decimal(18, 10)) / psc.SaleCount, 4) AS decimal(5, 4)) AS 置信度
FROM RankedPairs rp
JOIN ProductSaleCounts psc ON psc.ProductID = rp.ProductA
WHERE rp.rn = 1
ORDER BY rp.ProductA, rp.ProductB;
