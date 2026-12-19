WITH PurchaseQty AS (
    SELECT pi.ProductID, SUM(pi.Quantity) AS PurQty
    FROM dbo.PurchaseItem AS pi
    INNER JOIN dbo.PurchaseOrder AS po ON po.PurchaseID = pi.PurchaseID
    WHERE po.Status = 'RECEIVED'
    GROUP BY pi.ProductID
),
SaleQty AS (
    SELECT si.ProductID, SUM(si.Quantity) AS SaleQty
    FROM dbo.SaleItem AS si
    INNER JOIN dbo.SaleOrder AS so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
    GROUP BY si.ProductID
)
SELECT
    p.ProductID,
    ISNULL(pq.PurQty, 0) AS CumulativePurchaseQty,
    ISNULL(sq.SaleQty, 0) AS CumulativeSaleQty,
    ISNULL(i.Quantity, 0) AS CurrentStock,
    ISNULL(i.Quantity, 0) - (ISNULL(pq.PurQty, 0) - ISNULL(sq.SaleQty, 0)) AS Difference
FROM dbo.Product AS p
LEFT JOIN dbo.Inventory AS i ON i.ProductID = p.ProductID
LEFT JOIN PurchaseQty AS pq ON pq.ProductID = p.ProductID
LEFT JOIN SaleQty AS sq ON sq.ProductID = p.ProductID
ORDER BY p.ProductID ASC;
