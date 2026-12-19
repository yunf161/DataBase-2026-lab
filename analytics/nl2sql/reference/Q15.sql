WITH recent_sales AS (
    SELECT i.ProductID, SUM(CAST(i.Quantity AS bigint)) AS SoldQuantity
    FROM dbo.SaleOrder AS s
    JOIN dbo.SaleItem AS i ON i.SaleID = s.SaleID
    WHERE s.Status = 'COMPLETED'
      AND s.SaleTime >= '20261213'
      AND s.SaleTime < '20261220'
    GROUP BY i.ProductID
    HAVING SUM(CAST(i.Quantity AS bigint)) >= 3
)
SELECT p.ProductID, p.ProductName, rs.SoldQuantity, inv.Quantity, inv.MinQuantity
FROM recent_sales AS rs
JOIN dbo.Product AS p ON p.ProductID = rs.ProductID
JOIN dbo.Inventory AS inv ON inv.ProductID = rs.ProductID
WHERE inv.Quantity < inv.MinQuantity
ORDER BY rs.SoldQuantity DESC, p.ProductID;
