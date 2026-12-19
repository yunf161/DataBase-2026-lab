WITH q AS (
    SELECT s.SaleID,
           CAST(s.SaleTime AS date) AS SaleDate,
           s.PayableAmount
    FROM dbo.SaleOrder s
    WHERE s.Status = 'COMPLETED'
),
r AS (
    SELECT q.SaleID, q.SaleDate, q.PayableAmount,
           ROW_NUMBER() OVER (PARTITION BY q.SaleDate ORDER BY q.PayableAmount, q.SaleID) AS rn,
           COUNT(*) OVER (PARTITION BY q.SaleDate) AS cnt
    FROM q
),
d AS (
    SELECT DISTINCT SaleDate, cnt
    FROM r
),
m AS (
    SELECT r.SaleDate,
           CAST(AVG(CAST(r.PayableAmount AS decimal(14,6))) OVER (PARTITION BY r.SaleDate) AS decimal(14,6)) AS med
    FROM r
    WHERE r.cnt % 2 = 1
      AND r.rn = (r.cnt + 1) / 2
    UNION ALL
    SELECT r.SaleDate,
           CAST(AVG(CAST(r.PayableAmount AS decimal(14,6))) OVER (PARTITION BY r.SaleDate) AS decimal(14,6)) AS med
    FROM r
    WHERE r.cnt % 2 = 0
      AND r.rn IN (r.cnt / 2, r.cnt / 2 + 1)
),
med AS (
    SELECT SaleDate, CAST(AVG(med) AS decimal(14,6)) AS median_amount
    FROM m
    GROUP BY SaleDate
),
p AS (
    SELECT med.SaleDate,
           med.median_amount,
           LAG(med.median_amount) OVER (ORDER BY med.SaleDate) AS prev_median
    FROM med
)
SELECT p.SaleDate AS 结算日期,
       CAST(ROUND(p.median_amount, 3) AS decimal(14,3)) AS 当日中位数,
       CAST(ROUND(p.prev_median, 3) AS decimal(14,3)) AS 前一成交日中位数,
       CASE WHEN p.prev_median IS NULL THEN 0
            ELSE (SELECT COUNT(*)
                  FROM q
                  WHERE q.SaleDate = p.SaleDate
                    AND q.PayableAmount > p.prev_median)
       END AS 高于前一中位数笔数
FROM p
ORDER BY p.SaleDate;
