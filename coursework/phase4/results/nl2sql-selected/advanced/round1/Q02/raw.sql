WITH DailySales AS (
    SELECT DISTINCT
        si.ProductID,
        CAST(so.SaleTime AS date) AS SaleDate
    FROM dbo.SaleItem si
    INNER JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime < CAST('2026-12-20' AS datetime2(0))
),
DateGroups AS (
    SELECT
        ProductID,
        SaleDate,
        DATEADD(day, -DENSE_RANK() OVER (PARTITION BY ProductID ORDER BY SaleDate), SaleDate) AS GroupKey
    FROM DailySales
),
Streaks AS (
    SELECT
        ProductID,
        GroupKey,
        MIN(SaleDate) AS StartDate,
        MAX(SaleDate) AS EndDate,
        COUNT(*) AS StreakDays
    FROM DateGroups
    GROUP BY ProductID, GroupKey
),
Ranked AS (
    SELECT
        ProductID,
        StartDate,
        EndDate,
        StreakDays,
        ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY StreakDays DESC, StartDate ASC) AS rn
    FROM Streaks
)
SELECT
    p.ProductID,
    r.StartDate,
    r.EndDate,
    ISNULL(r.StreakDays, 0) AS StreakDays
FROM dbo.Product p
LEFT JOIN Ranked r ON r.ProductID = p.ProductID AND r.rn = 1
ORDER BY p.ProductID;
