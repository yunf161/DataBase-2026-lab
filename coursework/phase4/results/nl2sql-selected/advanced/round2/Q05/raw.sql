WITH PurchaseAgg AS (
    SELECT pi.ProductID, SUM(pi.Quantity) AS PurchaseQty
    FROM dbo.PurchaseOrder po
    JOIN dbo.PurchaseItem pi ON pi.PurchaseID = po.PurchaseID
    WHERE po.Status = 'RECEIVED'
    GROUP BY pi.ProductID
),
SaleAgg AS (
    SELECT si.ProductID, SUM(si.Quantity) AS SaleQty
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
)
SELECT p.ProductID,
       ISNULL(pa.PurchaseQty, 0) AS PurchaseQty,
       ISNULL(sa.SaleQty, 0) AS SaleQty,
       ISNULL(inv.Quantity, 0) AS CurrentQty,
       ISNULL(inv.Quantity, 0) - (ISNULL(pa.PurchaseQty, 0) - ISNULL(sa.SaleQty, 0)) AS DiffQty
FROM dbo.Product p
LEFT JOIN PurchaseAgg pa ON pa.ProductID = p.ProductID
LEFT JOIN SaleAgg sa ON sa.ProductID = p.ProductID
LEFT JOIN dbo.Inventory inv ON inv.ProductID = p.ProductID
ORDER BY p.ProductID;
