WITH DailyOrders AS (
    SELECT
        CAST(SaleTime AS date) AS SaleDate,
        PayableAmount
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
      AND SaleTime >= '2026-12-19'
      AND SaleTime < DATEADD(day, 1, CAST('2026-12-19' AS date))
),
-- 按题目要求“有成交的每一天”：不额外限定实验日，保留所有有已完成订单的日期
AllDailyOrders AS (
    SELECT
        CAST(SaleTime AS date) AS SaleDate,
        PayableAmount
    FROM dbo.SaleOrder
    WHERE Status = 'COMPLETED'
),
Ranked AS (
    SELECT
        SaleDate,
        PayableAmount,
        ROW_NUMBER() OVER (PARTITION BY SaleDate ORDER BY PayableAmount) AS rn,
        COUNT(*) OVER (PARTITION BY SaleDate) AS cnt
    FROM AllDailyOrders
),
DailyMedian AS (
    SELECT
        SaleDate,
        CAST(
            AVG(CASE WHEN rn IN ((cnt + 1) / 2, (cnt + 2) / 2) THEN CAST(PayableAmount AS decimal(18, 6)) END)
            AS decimal(18, 3)
        ) AS MedianPayable
    FROM Ranked
    GROUP BY SaleDate
),
WithPrev AS (
    SELECT
        SaleDate,
        MedianPayable,
        LAG(MedianPayable) OVER (ORDER BY SaleDate) AS PrevMedian
    FROM DailyMedian
)
SELECT
    w.SaleDate AS 结算日期,
    w.MedianPayable AS 当日中位数,
    w.PrevMedian AS 前一有成交日中位数,
    CASE
        WHEN w.PrevMedian IS NULL THEN 0
        ELSE (
            SELECT COUNT(*)
            FROM AllDailyOrders d
            WHERE d.SaleDate = w.SaleDate
              AND d.PayableAmount > w.PrevMedian
        )
    END AS 高于前一中位数的笔数
FROM WithPrev w
ORDER BY w.SaleDate;
