WITH Completed AS (
    SELECT s.SaleID, s.TotalAmount, s.DiscountAmount
    FROM dbo.SaleOrder AS s
    WHERE s.Status = 'COMPLETED'
),
LineBase AS (
    SELECT i.SaleID, i.ProductID, i.LineAmount,
           c.TotalAmount, c.DiscountAmount
    FROM dbo.SaleItem AS i
    JOIN Completed AS c ON c.SaleID = i.SaleID
),
LineRatio AS (
    SELECT b.SaleID, b.ProductID, b.LineAmount, b.TotalAmount, b.DiscountAmount,
           CASE WHEN b.TotalAmount > 0
                THEN CAST(ROUND(b.DiscountAmount * b.LineAmount / b.TotalAmount, 2) AS decimal(12,2))
                ELSE CAST(0 AS decimal(12,2))
           END AS RoundedShare,
           MIN(b.ProductID) OVER (PARTITION BY b.SaleID, CASE WHEN b.TotalAmount > 0 THEN b.LineAmount ELSE NULL END) AS MaxLineMinProduct
    FROM LineBase AS b
),
LineAlloc AS (
    SELECT r.SaleID, r.ProductID, r.LineAmount, r.RoundedShare,
           r.RoundedShare + CASE WHEN r.ProductID = r.MaxLineMinProduct
                                 THEN r.DiscountAmount - SUM(r.RoundedShare) OVER (PARTITION BY r.SaleID)
                                 ELSE CAST(0 AS decimal(12,2))
                            END AS AllocatedDiscount
    FROM LineRatio AS r
),
ProductTotals AS (
    SELECT a.ProductID,
           SUM(a.AllocatedDiscount) AS TotalDiscount,
           SUM(a.LineAmount - a.AllocatedDiscount) AS TotalNetAmount
    FROM LineAlloc AS a
    GROUP BY a.ProductID
)
SELECT p.ProductID,
       CAST(ISNULL(t.TotalDiscount, 0) AS decimal(12,2)) AS TotalDiscount,
       CAST(ISNULL(t.TotalNetAmount, 0) AS decimal(12,2)) AS TotalNetAmount
FROM dbo.Product AS p
LEFT JOIN ProductTotals AS t ON t.ProductID = p.ProductID
ORDER BY p.ProductID;
