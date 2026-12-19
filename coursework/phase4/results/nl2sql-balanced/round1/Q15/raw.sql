WITH Daily AS (
    SELECT CAST(SaleTime AS date) AS SaleDate,
           COUNT(*) AS OrderCnt
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
    GROUP BY CAST(SaleTime AS date)
),
Ordered AS (
    SELECT SaleID,
           CAST(SaleTime AS date) AS SaleDate,
           PayableAmount,
           ROW_NUMBER() OVER (PARTITION BY CAST(SaleTime AS date)
                              ORDER BY PayableAmount) AS rn,
           COUNT(*) OVER (PARTITION BY CAST(SaleTime AS date)) AS cnt
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
),
Medians AS (
    SELECT SaleDate,
           CASE WHEN cnt % 2 = 1
                THEN MAX(CASE WHEN rn = (cnt + 1) / 2 THEN PayableAmount END)
                ELSE (MAX(CASE WHEN rn = cnt / 2 THEN PayableAmount END)
                    + MAX(CASE WHEN rn = cnt / 2 + 1 THEN PayableAmount END)) / 2.0
           END AS MedianAmt
    FROM Ordered
    GROUP BY SaleDate, cnt
),
WithPrev AS (
    SELECT SaleDate,
           MedianAmt,
           LAG(MedianAmt) OVER (ORDER BY SaleDate) AS PrevMedian
    FROM Medians
)
SELECT CONVERT(varchar(10), d.SaleDate, 23) AS 结算日期,
       CAST(CAST(ROUND(d.MedianAmt, 3) AS decimal(12, 3)) AS decimal(12, 3)) AS 当日中位数,
       CAST(CAST(ROUND(d.PrevMedian, 3) AS decimal(12, 3)) AS decimal(12, 3)) AS 前一成交日中位数,
       ISNULL(SUM(CASE WHEN d.PrevMedian IS NOT NULL AND o.PayableAmount > d.PrevMedian THEN 1 ELSE 0 END), 0) AS 高于前一周中位数笔数
FROM WithPrev d
JOIN dbo.SaleOrder o
  ON o.Status = 'COMPLETED'
 AND CAST(o.SaleTime AS date) = d.SaleDate
GROUP BY d.SaleDate, d.MedianAmt, d.PrevMedian
ORDER BY d.SaleDate ASC;
