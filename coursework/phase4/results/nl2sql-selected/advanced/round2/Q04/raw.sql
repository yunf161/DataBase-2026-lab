WITH Days AS (
    SELECT CAST('2026-12-13' AS date) AS DayDate
    UNION ALL
    SELECT DATEADD(day, 1, DayDate)
    FROM Days
    WHERE DayDate < '2026-12-19'
),
Products AS (
    SELECT ProductID FROM dbo.Product
),
DailySold AS (
    SELECT DISTINCT si.ProductID, CAST(so.SaleTime AS date) AS SaleDate
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= '2026-12-13'
      AND so.SaleTime < '2026-12-20'
),
ZeroDays AS (
    SELECT p.ProductID, d.DayDate
    FROM Products p
    CROSS JOIN Days d
    LEFT JOIN DailySold ds ON ds.ProductID = p.ProductID AND ds.SaleDate = d.DayDate
    WHERE ds.ProductID IS NULL
),
Grouped AS (
    SELECT ProductID, DayDate,
           DATEADD(day, -ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY DayDate), DayDate) AS Grp
    FROM ZeroDays
),
Streaks AS (
    SELECT ProductID, MIN(DayDate) AS StartDate, MAX(DayDate) AS EndDate,
           DATEDIFF(day, MIN(DayDate), MAX(DayDate)) + 1 AS ZeroDays
    FROM Grouped
    GROUP BY ProductID, Grp
),
Best AS (
    SELECT ProductID, StartDate, EndDate, ZeroDays,
           ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY ZeroDays DESC, StartDate ASC) AS rn
    FROM Streaks
)
SELECT p.ProductID,
       b.StartDate,
       b.EndDate,
       ISNULL(b.ZeroDays, 0) AS ZeroDays
FROM Products p
LEFT JOIN Best b ON b.ProductID = p.ProductID AND b.rn = 1
ORDER BY p.ProductID;
