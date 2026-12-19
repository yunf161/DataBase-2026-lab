WITH received AS (
    SELECT i.ProductID, SUM(CAST(i.Quantity AS bigint)) AS Qty
    FROM dbo.PurchaseItem AS i
    JOIN dbo.PurchaseOrder AS o ON o.PurchaseID = i.PurchaseID
    WHERE o.Status = 'RECEIVED'
    GROUP BY i.ProductID
), sold AS (
    SELECT i.ProductID, SUM(CAST(i.Quantity AS bigint)) AS Qty
    FROM dbo.SaleItem AS i
    JOIN dbo.SaleOrder AS o ON o.SaleID = i.SaleID
    WHERE o.Status = 'COMPLETED'
    GROUP BY i.ProductID
)
SELECT p.ProductID, COALESCE(r.Qty, 0) AS ReceivedQty,
       COALESCE(s.Qty, 0) AS SoldQty, COALESCE(v.Quantity, 0) AS CurrentStock,
       COALESCE(v.Quantity, 0) - COALESCE(r.Qty, 0) + COALESCE(s.Qty, 0) AS StockDifference
FROM dbo.Product AS p
LEFT JOIN dbo.Inventory AS v ON v.ProductID = p.ProductID
LEFT JOIN received AS r ON r.ProductID = p.ProductID
LEFT JOIN sold AS s ON s.ProductID = p.ProductID
ORDER BY p.ProductID;
