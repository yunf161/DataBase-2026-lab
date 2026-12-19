SELECT i.ProductID, i.Quantity, i.MinQuantity
FROM dbo.Inventory AS i
WHERE i.Quantity < i.MinQuantity
ORDER BY i.ProductID;
