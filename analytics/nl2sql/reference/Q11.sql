SELECT p.ProductID, p.ProductName
FROM dbo.Product AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM dbo.SaleItem AS i
    JOIN dbo.SaleOrder AS s ON s.SaleID = i.SaleID
    WHERE i.ProductID = p.ProductID
      AND s.Status = 'COMPLETED'
      AND s.SaleTime >= '20261120'
      AND s.SaleTime < '20261220'
)
ORDER BY p.ProductID;
