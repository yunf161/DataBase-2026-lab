WITH sales AS (
    SELECT p.CategoryID, p.ProductID, p.ProductName, SUM(CAST(i.Quantity AS bigint)) AS SoldQuantity
    FROM dbo.SaleOrder AS s
    JOIN dbo.SaleItem AS i ON i.SaleID = s.SaleID
    JOIN dbo.Product AS p ON p.ProductID = i.ProductID
    WHERE s.Status = 'COMPLETED'
    GROUP BY p.CategoryID, p.ProductID, p.ProductName
), ranked AS (
    SELECT CategoryID, ProductID, ProductName, SoldQuantity,
           DENSE_RANK() OVER (PARTITION BY CategoryID ORDER BY SoldQuantity DESC) AS SalesRank
    FROM sales
)
SELECT CategoryID, ProductID, ProductName, SoldQuantity
FROM ranked
WHERE SalesRank = 1
ORDER BY CategoryID, ProductID;
