SELECT DISTINCT
    s.SupplierID,
    s.SupplierName,
    p.ProductID,
    p.ProductName
FROM dbo.Supplier s
JOIN dbo.PurchaseOrder po ON po.SupplierID = s.SupplierID
JOIN dbo.PurchaseItem pi ON pi.PurchaseID = po.PurchaseID
JOIN dbo.Product p ON p.ProductID = pi.ProductID
WHERE po.Status = 'RECEIVED'
ORDER BY s.SupplierID, p.ProductID;
