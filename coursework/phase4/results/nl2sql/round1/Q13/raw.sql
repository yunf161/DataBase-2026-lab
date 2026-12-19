WITH DailySales AS (
    SELECT
        CAST(SaleTime AS date) AS SaleDate,
        SUM(PayableAmount) AS DailyAmount
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
    GROUP BY CAST(SaleTime AS date)
)
SELECT
    SaleDate,
    DailyAmount,
    SUM(DailyAmount) OVER (ORDER BY SaleDate ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS CumulativeAmount
FROM DailySales
ORDER BY SaleDate;
