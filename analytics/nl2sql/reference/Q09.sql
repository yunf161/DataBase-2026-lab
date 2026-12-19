SELECT o.UserID, SUM(s.PayableAmount) AS PaidTotal
FROM dbo.SaleOrder AS s
JOIN app.SaleOwner AS o ON o.SaleID = s.SaleID
WHERE s.Status = 'COMPLETED' AND dbo.fn_IsMemberOrder(s.SaleID) = 1
GROUP BY o.UserID
HAVING SUM(s.PayableAmount) > 100
ORDER BY o.UserID;
