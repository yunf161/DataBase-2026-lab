WITH ValidSales AS (
    SELECT DISTINCT
        si.ProductID,
        CAST(so.SaleTime AS date) AS SaleDate
    FROM dbo.SaleOrder AS so
    INNER JOIN dbo.SaleItem AS si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime < '2026-12-20'
),
Islands AS (
    SELECT
        ProductID,
        SaleDate,
        DATEADD(day,
            -ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY SaleDate),
            SaleDate) AS Grp
    FROM ValidSales
),
Runs AS (
    SELECT
        ProductID,
        Grp,
        MIN(SaleDate) AS StartDate,
        MAX(SaleDate) AS EndDate,
        COUNT(*) AS ConsecDays
    FROM Islands
    GROUP BY ProductID, Grp
),
Ranked AS (
    SELECT
        ProductID,
        StartDate,
        EndDate,
        ConsecDays,
        ROW_NUMBER() OVER (
            PARTITION BY ProductID
            ORDER BY ConsecDays DESC, StartDate ASC
        ) AS rn
    FROM Runs
)
SELECT
    p.ProductID,
    r.StartDate,
    r.EndDate,
    ISNULL(r.ConsecDays, 0) AS ConsecDays
FROM dbo.Product AS p
LEFT JOIN Ranked AS r
    ON r.ProductID = p.ProductID
   AND r.rn = 1
ORDER BY p.ProductID ASC;
