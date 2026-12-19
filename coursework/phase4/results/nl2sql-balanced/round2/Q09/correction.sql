-- Codex 复核修订，单独验证，不计入模型得分。先排除有销量的日期，再对连续的零销量日期分组。
WITH Dates AS (
    SELECT CAST('2026-12-13' AS date) AS D
    UNION ALL
    SELECT DATEADD(day, 1, D) FROM Dates WHERE D < '2026-12-19'
),
DailyQty AS (
    SELECT si.ProductID, CAST(o.SaleTime AS date) AS SaleDate, SUM(si.Quantity) AS Qty
    FROM dbo.SaleOrder o
    JOIN dbo.SaleItem si ON si.SaleID = o.SaleID
    WHERE o.Status = 'COMPLETED'
      AND o.SaleTime >= '2026-12-13' AND o.SaleTime < '2026-12-20'
    GROUP BY si.ProductID, CAST(o.SaleTime AS date)
),
ProductDays AS (
    SELECT p.ProductID, d.D
    FROM dbo.Product p
    CROSS JOIN Dates d
),
Flags AS (
    SELECT pd.ProductID, pd.D,
           CASE WHEN ISNULL(dq.Qty, 0) = 0 THEN 1 ELSE 0 END AS ZeroFlag
    FROM ProductDays pd
    LEFT JOIN DailyQty dq ON dq.ProductID = pd.ProductID AND dq.SaleDate = pd.D
),
Groups AS (
    SELECT ProductID, D, ZeroFlag,
           DATEADD(day, -ROW_NUMBER() OVER (PARTITION BY ProductID, ZeroFlag ORDER BY D), D) AS Grp
    FROM Flags
),
Runs AS (
    SELECT ProductID, Grp,
           MIN(D) AS StartDate, MAX(D) AS EndDate,
           DATEDIFF(day, MIN(D), MAX(D)) + 1 AS RunDays
    FROM Groups
    WHERE ZeroFlag = 1
    GROUP BY ProductID, Grp
),
Ranked AS (
    SELECT ProductID, StartDate, EndDate, RunDays,
           ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY RunDays DESC, StartDate ASC) AS rn
    FROM Runs
)
SELECT p.ProductID,
       r.StartDate,
       r.EndDate,
       ISNULL(r.RunDays, 0) AS ZeroDays
FROM dbo.Product p
LEFT JOIN Ranked r ON r.ProductID = p.ProductID AND r.rn = 1
ORDER BY p.ProductID
OPTION (MAXRECURSION 100);
