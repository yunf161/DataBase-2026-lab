SELECT
    p.ProductID,
    i.Quantity,
    i.MinQuantity
FROM dbo.Inventory AS i
INNER JOIN dbo.Product AS p
    ON p.ProductID = i.ProductID
WHERE i.Quantity < i.MinQuantity
ORDER BY p.ProductID;
