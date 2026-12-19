WITH Calendar AS (
    SELECT DATEADD(day, d.n, CONVERT(date, '20261211')) AS SaleDate
    FROM (VALUES (0),(1),(2),(3),(4),(5),(6),(7),(8)) AS d(n)
), Daily AS (
    SELECT c.SaleDate, COALESCE(SUM(s.PayableAmount), 0) AS DailyPaid
    FROM Calendar AS c
    LEFT JOIN dbo.SaleOrder AS s
        ON s.SaleTime >= c.SaleDate AND s.SaleTime < DATEADD(day, 1, c.SaleDate)
       AND s.Status = 'COMPLETED'
    GROUP BY c.SaleDate
), Rolling AS (
    SELECT SaleDate, DailyPaid,
           AVG(DailyPaid) OVER (ORDER BY SaleDate ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS MeanAmount
    FROM Daily
)
SELECT SaleDate, DailyPaid, CAST(ROUND(MeanAmount, 2) AS decimal(38, 2)) AS Mean3Days
FROM Rolling
WHERE SaleDate >= '20261213'
ORDER BY SaleDate;
