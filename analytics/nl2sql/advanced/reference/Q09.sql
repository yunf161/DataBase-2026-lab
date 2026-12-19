WITH units AS (
    SELECT i.ProductID, SUM(CONVERT(bigint,i.Quantity)) AS Sold
    FROM dbo.SaleItem i JOIN dbo.SaleOrder s ON i.SaleID=s.SaleID
    WHERE s.Status='COMPLETED' GROUP BY i.ProductID
), levels AS (
    SELECT Sold, SUM(Sold) AS LevelUnits FROM units GROUP BY Sold
), cumulative AS (
    SELECT Sold, LevelUnits, SUM(LevelUnits) OVER (ORDER BY Sold DESC) AS Running,
           SUM(LevelUnits) OVER () AS AllUnits
    FROM levels
)
SELECT u.ProductID, u.Sold AS Units, c.Running AS CumulativeUnits
FROM units u JOIN cumulative c ON c.Sold=u.Sold
WHERE (c.Running-c.LevelUnits)*5 < c.AllUnits*4
ORDER BY u.Sold DESC, u.ProductID;
