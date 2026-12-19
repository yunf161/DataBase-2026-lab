WITH DailySales AS (
    SELECT CAST(SaleTime AS date) AS SaleDate,
           SUM(PayableAmount) AS DailyAmount
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
      AND CAST(SaleTime AS date) BETWEEN '2026-12-11' AND '2026-12-19'
    GROUP BY CAST(SaleTime AS date)
),
DateRange AS (
    SELECT CAST('2026-12-13' AS date) AS TheDate
    UNION ALL
    SELECT DATEADD(day, 1, TheDate)
    FROM DateRange
    WHERE TheDate < CAST('2026-12-19' AS date)
),
Filled AS (
    SELECT d.TheDate,
           ISNULL(SUM(CASE WHEN ds.SaleDate = d.TheDate THEN ds.DailyAmount END), 0) AS DailyAmount,
           ISNULL(SUM(CASE WHEN ds.SaleDate BETWEEN DATEADD(day, -2, d.TheDate) AND d.TheDate THEN ds.DailyAmount END), 0) / 3.0 AS ThreeDayAvg
    FROM DateRange d
    LEFT JOIN DailySales ds ON ds.SaleDate BETWEEN DATEADD(day, -2, d.TheDate) AND d.TheDate
    GROUP BY d.TheDate
)
SELECT TheDate AS 日期,
       CAST(ROUND(DailyAmount, 2) AS decimal(12,2)) AS 当日实收,
       CAST(ROUND(ThreeDayAvg, 2) AS decimal(12,2)) AS 三日均值
FROM Filled
ORDER BY TheDate
OPTION (MAXRECURSION 100);
