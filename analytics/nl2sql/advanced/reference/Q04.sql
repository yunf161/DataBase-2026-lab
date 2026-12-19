WITH Boundaries AS (
    SELECT p.ProductID, CONVERT(date, '20261212') AS MarkDate FROM dbo.Product AS p
    UNION
    SELECT i.ProductID, CAST(s.SaleTime AS date)
    FROM dbo.SaleItem AS i
    JOIN dbo.SaleOrder AS s ON s.SaleID = i.SaleID
    WHERE s.Status = 'COMPLETED' AND s.SaleTime >= '20261213' AND s.SaleTime < '20261220'
    UNION
    SELECT p.ProductID, CONVERT(date, '20261220') FROM dbo.Product AS p
), Neighbours AS (
    SELECT ProductID, MarkDate,
           LEAD(MarkDate) OVER (PARTITION BY ProductID ORDER BY MarkDate) AS NextDate
    FROM Boundaries
), Gaps AS (
    SELECT ProductID, DATEADD(day, 1, MarkDate) AS StartDate, DATEADD(day, -1, NextDate) AS EndDate,
           DATEDIFF(day, MarkDate, NextDate) - 1 AS DaysWithoutSales
    FROM Neighbours
    WHERE DATEDIFF(day, MarkDate, NextDate) > 1
), Ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY DaysWithoutSales DESC, StartDate) AS rn
    FROM Gaps
)
SELECT p.ProductID, r.StartDate, r.EndDate, COALESCE(r.DaysWithoutSales, 0) AS DaysWithoutSales
FROM dbo.Product AS p
LEFT JOIN Ranked AS r ON r.ProductID = p.ProductID AND r.rn = 1
ORDER BY p.ProductID;
