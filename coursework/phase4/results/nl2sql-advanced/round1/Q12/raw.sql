WITH DailyPay AS (
    SELECT CAST(SaleTime AS date) AS SaleDate,
           PayableAmount
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
),
Medians AS (
    SELECT SaleDate,
           1 AS SortKey,
           CAST(
               CASE
                   WHEN UpCnt % 2 = 1 THEN MAX(CASE WHEN UpRank = (UpCnt + 1) / 2 THEN PayableAmount END)
                   ELSE (MAX(CASE WHEN UpRank = UpCnt / 2 THEN PayableAmount END)
                         + MAX(CASE WHEN UpRank = UpCnt / 2 + 1 THEN PayableAmount END)) / 2.0
               END AS decimal(12,3)
           ) AS MedianPayable
    FROM (
        SELECT SaleDate, PayableAmount,
               ROW_NUMBER() OVER (PARTITION BY SaleDate ORDER BY PayableAmount) AS UpRank,
               COUNT(*) OVER (PARTITION BY SaleDate) AS UpCnt
        FROM DailyPay
    ) t
    GROUP BY SaleDate, UpCnt
    UNION ALL
    SELECT SaleDate, 2, NULL
    FROM (SELECT DISTINCT SaleDate FROM DailyPay) d
)
SELECT SaleDate,
       MedianPayable,
       LAG(MedianPayable) OVER (ORDER BY SaleDate) AS PrevMedianPayable,
       CntAbovePrevMedian
FROM (
    SELECT SaleDate,
           MAX(MedianPayable) AS MedianPayable,
           CASE
               WHEN LAG(MedianPayable) OVER (ORDER BY SaleDate) IS NULL THEN 0
               ELSE SUM(CASE WHEN PayableAmount > PrevMedian THEN 1 ELSE 0 END)
           END AS CntAbovePrevMedian
    FROM (
        SELECT m.SaleDate,
               m.MedianPayable,
               dp.PayableAmount,
               LAG(m.MedianPayable) OVER (ORDER BY m.SaleDate) AS PrevMedian
        FROM Medians m
        JOIN DailyPay dp ON dp.SaleDate = m.SaleDate
        WHERE m.SortKey = 1
    ) x
    GROUP BY SaleDate, MedianPayable
) y
ORDER BY SaleDate;
