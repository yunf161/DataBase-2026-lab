WITH d AS (
    SELECT DATEADD(day, -6, CAST('2026-12-19' AS date)) AS StartDate,
           CAST('2026-12-19' AS date) AS EndDate
)
SELECT COALESCE(SUM(o.PayableAmount), 0) AS TotalPayable
FROM dbo.SaleOrder o
CROSS JOIN d
WHERE o.Status = 'COMPLETED'
  AND o.SaleTime >= d.StartDate
  AND o.SaleTime < DATEADD(day, 1, d.EndDate);
