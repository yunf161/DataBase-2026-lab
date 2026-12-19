WITH Sales AS (
    SELECT o.PayableAmount
    FROM dbo.SaleOrder AS o
    WHERE o.Status = 'COMPLETED'
      AND o.SaleTime >= '2026-12-13'
      AND o.SaleTime < '2026-12-20'
)
SELECT COALESCE(SUM(s.PayableAmount), 0) AS TotalPayable
FROM Sales AS s;
