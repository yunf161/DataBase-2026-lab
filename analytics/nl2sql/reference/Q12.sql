WITH sales AS (
    SELECT i.ProductID, SUM(CAST(i.Quantity AS bigint)) AS SoldQuantity
    FROM dbo.SaleOrder AS s
    JOIN dbo.SaleItem AS i ON i.SaleID = s.SaleID
    WHERE s.Status = 'COMPLETED'
    GROUP BY i.ProductID
), all_products AS (
    SELECT p.ProductID, p.ProductName, COALESCE(s.SoldQuantity, 0) AS SoldQuantity
    FROM dbo.Product AS p
    LEFT JOIN sales AS s ON s.ProductID = p.ProductID
)
SELECT ProductID, ProductName, SoldQuantity
FROM all_products
WHERE SoldQuantity > (SELECT AVG(CAST(SoldQuantity AS decimal(28, 6))) FROM all_products)
ORDER BY ProductID;
