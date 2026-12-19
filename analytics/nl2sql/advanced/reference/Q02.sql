WITH SoldDays AS (
    SELECT DISTINCT i.ProductID, CAST(s.SaleTime AS date) AS SaleDate
    FROM dbo.SaleItem AS i
    JOIN dbo.SaleOrder AS s ON s.SaleID = i.SaleID
    WHERE s.Status = 'COMPLETED' AND s.SaleTime < '20261220'
), Islands AS (
    SELECT ProductID, SaleDate,
           DATEDIFF(day, CONVERT(date, '20000101'), SaleDate)
           - ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY SaleDate) AS IslandID
    FROM SoldDays
), Runs AS (
    SELECT ProductID, MIN(SaleDate) AS StartDate, MAX(SaleDate) AS EndDate, COUNT(*) AS DaysSold
    FROM Islands
    GROUP BY ProductID, IslandID
), Ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY ProductID ORDER BY DaysSold DESC, StartDate) AS rn
    FROM Runs
)
SELECT p.ProductID, r.StartDate, r.EndDate, COALESCE(r.DaysSold, 0) AS DaysSold
FROM dbo.Product AS p
LEFT JOIN Ranked AS r ON r.ProductID = p.ProductID AND r.rn = 1
ORDER BY p.ProductID;
