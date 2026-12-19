WITH daily AS (
    SELECT CAST(s.SaleTime AS date) AS SaleDate, SUM(s.PayableAmount) AS DailyNetSales
    FROM dbo.SaleOrder AS s
    WHERE s.Status = 'COMPLETED'
    GROUP BY CAST(s.SaleTime AS date)
)
SELECT SaleDate, DailyNetSales,
       SUM(DailyNetSales) OVER (ORDER BY SaleDate ROWS UNBOUNDED PRECEDING) AS CumulativeNetSales
FROM daily
ORDER BY SaleDate;
