WITH DateList AS (
    SELECT CAST('2026-12-13' AS date) AS D
    UNION ALL
    SELECT DATEADD(day, 1, D)
    FROM DateList
    WHERE D < '2026-12-19'
),
Products AS (
    SELECT ProductID FROM dbo.Product
),
SoldDays AS (
    SELECT DISTINCT si.ProductID, CAST(so.SaleTime AS date) AS D
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= '2026-12-13' AND so.SaleTime < '2026-12-20'
),
Flags AS (
    SELECT p.ProductID, d.D,
           CASE WHEN sd.ProductID IS NULL THEN 1 ELSE 0 END AS IsZero
    FROM Products p
    CROSS JOIN DateList d
    LEFT JOIN SoldDays sd ON sd.ProductID = p.ProductID AND sd.D = d.D
),
Grouped AS (
    SELECT ProductID, D, IsZero,
           DATEADD(day, -ROW_NUMBER() OVER (PARTITION BY ProductID, IsZero ORDER BY D), D) AS GrpKey
    FROM Flags
),
Runs AS (
    SELECT ProductID, MIN(D) AS StartDate, MAX(D) AS EndDate, COUNT(*) AS RunDays
    FROM Grouped
    WHERE IsZero = 1
    GROUP BY ProductID, IsZero, GrpKey
),
BestRun AS (
    SELECT ProductID, StartDate, EndDate, RunDays,
           ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY RunDays DESC, StartDate ASC) AS rn
    FROM Runs
)
SELECT p.ProductID,
       CASE WHEN br.RunDays = 7 THEN NULL ELSE br.StartDate END AS StartDate,
       CASE WHEN br.RunDays = 7 THEN NULL ELSE br.EndDate END AS EndDate,
       ISNULL(br.RunDays, 0) AS ZeroDays
FROM Products p
LEFT JOIN BestRun br ON br.ProductID = p.ProductID AND br.rn = 1
ORDER BY p.ProductID;
