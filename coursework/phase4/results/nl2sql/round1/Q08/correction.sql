-- Codex 复核稿。保留所有分类，只有匹配到已完成订单的明细才计入金额。
SELECT c.CategoryID, c.CategoryName,
       SUM(CASE WHEN so.SaleID IS NOT NULL THEN si.LineAmount ELSE 0 END) AS PreDiscountSales
FROM dbo.Category AS c
LEFT JOIN dbo.Product AS p ON p.CategoryID = c.CategoryID
LEFT JOIN dbo.SaleItem AS si ON si.ProductID = p.ProductID
LEFT JOIN dbo.SaleOrder AS so ON so.SaleID = si.SaleID AND so.Status = 'COMPLETED'
GROUP BY c.CategoryID, c.CategoryName
ORDER BY c.CategoryID;
