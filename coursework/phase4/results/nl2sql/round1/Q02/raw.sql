SELECT ProductID, Quantity, MinQuantity
FROM dbo.Inventory
WHERE Quantity < MinQuantity
ORDER BY ProductID;
