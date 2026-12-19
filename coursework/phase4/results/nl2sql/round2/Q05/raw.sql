SELECT DISTINCT
    s.SupplierID,
    s.SupplierName,
    p.ProductID,
    p.ProductName
FROM dbo.Supplier AS s
JOIN dbo.PurchaseOrder AS po
    ON po.SupplierID = s.SupplierID
JOIN dbo.PurchaseItem AS pi
    ON pi.PurchaseID = po.PurchaseID
JOIN dbo.Product AS p
    ON p.ProductID = pi.ProductID
WHERE po.Status = 'RECEIVED'
ORDER BY s.SupplierID, p.ProductID;
