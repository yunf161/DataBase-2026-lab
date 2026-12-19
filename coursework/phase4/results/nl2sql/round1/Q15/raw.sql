WITH Sales7 AS (
    SELECT si.ProductID, SUM(si.Quantity) AS Qty7
    FROM dbo.SaleOrder so
    JOIN dbo.SaleItem si ON si.SaleID = so.SaleID
    WHERE so.Status = 'COMPLETED'
      AND so.SaleTime >= DATEADD(DAY, -6, CAST('2026-12-19' AS date))
      AND so.SaleTime < DATEADD(DAY, 1, CAST('2026-12-19' AS date))
    GROUP BY si.ProductID
)
SELECT p.ProductID, p.ProductName, s.Qty7 AS SalesQty7, i.Quantity AS Quantity, i.MinQuantity
FROM Sales7 s
JOIN dbo.Product p ON p.ProductID = s.ProductID
JOIN dbo.Inventory i ON i.ProductID = p.ProductID
WHERE s.Qty7 >= 3
  AND i.Quantity < i.MinQuantity
ORDER BY s.Qty7 DESC, p.ProductID ASC;
