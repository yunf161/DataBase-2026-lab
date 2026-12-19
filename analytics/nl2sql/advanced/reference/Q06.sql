WITH line_shares AS (
    SELECT i.SaleID, i.ProductID, i.LineAmount, o.TotalAmount, o.DiscountAmount,
           ROW_NUMBER() OVER (
               PARTITION BY i.SaleID ORDER BY i.LineAmount DESC, i.ProductID
           ) AS PriorityNo,
           CAST(ROUND(i.LineAmount * o.DiscountAmount / NULLIF(o.TotalAmount, 0), 2)
                AS decimal(19, 2)) AS RoundedShare
    FROM dbo.SaleOrder AS o
    JOIN dbo.SaleItem AS i ON i.SaleID = o.SaleID
    WHERE o.Status = 'COMPLETED'
), allocated AS (
    SELECT ProductID, LineAmount,
           CASE WHEN TotalAmount = 0 THEN 0
                WHEN PriorityNo = 1 THEN DiscountAmount -
                    CAST(SUM(CASE WHEN PriorityNo > 1 THEN RoundedShare ELSE 0 END)
                         OVER (PARTITION BY SaleID) AS decimal(19, 2))
                ELSE RoundedShare
           END AS AllocatedAmount
    FROM line_shares
)
SELECT p.ProductID,
       COALESCE(SUM(a.AllocatedAmount), 0) AS AllocatedDiscount,
       COALESCE(SUM(a.LineAmount - a.AllocatedAmount), 0) AS NetReceipts
FROM dbo.Product AS p
LEFT JOIN allocated AS a ON a.ProductID = p.ProductID
GROUP BY p.ProductID
ORDER BY p.ProductID;
