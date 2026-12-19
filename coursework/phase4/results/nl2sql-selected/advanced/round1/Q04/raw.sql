WITH Dates AS (
    SELECT CAST('2026-12-13' AS date) AS SaleDate
    UNION ALL
    SELECT DATEADD(day, 1, SaleDate)
    FROM Dates
    WHERE SaleDate < '2026-12-19'
),
Sold AS (
    SELECT DISTINCT si.ProductID, CAST(so.SaleTime AS date) AS SaleDate
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= '2026-12-13'
      AND so.SaleTime < '2026-12-20'
),
Grid AS (
    SELECT p.ProductID, d.SaleDate,
           CASE WHEN s.ProductID IS NOT NULL THEN 1 ELSE 0 END AS HasSale
    FROM dbo.Product p
    CROSS JOIN Dates d
    LEFT JOIN Sold s ON s.ProductID = p.ProductID AND s.SaleDate = d.SaleDate
),
Flagged AS (
    SELECT ProductID, SaleDate, HasSale,
           SUM(CASE WHEN HasSale = 0 THEN 1 ELSE 0 END)
               OVER (PARTITION BY ProductID ORDER BY SaleDate
                     ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS ZeroGroup
    FROM Grid
),
Runs AS (
    SELECT ProductID, MIN(SaleDate) AS StartDate, MAX(SaleDate) AS EndDate,
           DATEDIFF(day, MIN(SaleDate), MAX(SaleDate)) + 1 AS ZeroDays
    FROM Flagged
    WHERE HasSale = 0
    GROUP BY ProductID, ZeroGroup
),
BestRun AS (
    SELECT ProductID, StartDate, EndDate, ZeroDays,
           ROW_NUMBER() OVER (PARTITION BY ProductID
                              ORDER BY ZeroDays DESC, StartDate ASC) AS rn
    FROM Runs
)
SELECT p.ProductID,
       br.StartDate,
       br.EndDate,
       ISNULL(br.ZeroDays, 0) AS ZeroDays
FROM dbo.Product p
LEFT JOIN BestRun br ON br.ProductID = p.ProductID AND br.rn = 1
ORDER BY p.ProductID;
