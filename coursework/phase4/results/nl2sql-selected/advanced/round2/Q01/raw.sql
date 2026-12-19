WITH DateRange AS (
    SELECT CAST('2026-12-11' AS date) AS D
    UNION ALL
    SELECT DATEADD(day, 1, D) FROM DateRange WHERE D < CAST('2026-12-19' AS date)
),
DailyReceipt AS (
    SELECT CAST(so.SaleTime AS date) AS SaleDate,
           SUM(so.PayableAmount) AS Receipt
    FROM dbo.SaleOrder AS so
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= '2026-12-11'
      AND so.SaleTime < '2026-12-20'
    GROUP BY CAST(so.SaleTime AS date)
),
Daily AS (
    SELECT dr.D, ISNULL(r.Receipt, 0) AS Receipt
    FROM DateRange AS dr
    LEFT JOIN DailyReceipt AS r ON r.SaleDate = dr.D
)
SELECT D AS 日期,
       CAST(Receipt AS decimal(12,2)) AS 当日实收,
       CAST(ROUND(
           (Receipt
            + LAG(Receipt, 1, 0) OVER (ORDER BY D)
            + LAG(Receipt, 2, 0) OVER (ORDER BY D)) / 3.0
       , 2) AS decimal(12,2)) AS 三日均值
FROM Daily
WHERE D >= CAST('2026-12-13' AS date)
ORDER BY D
OPTION (MAXRECURSION 100);
