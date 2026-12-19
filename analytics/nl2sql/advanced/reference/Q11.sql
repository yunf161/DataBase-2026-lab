WITH sales AS (
    SELECT o.UserID,s.SaleTime,s.PayableAmount
    FROM app.SaleOwner o JOIN dbo.SaleOrder s ON s.SaleID=o.SaleID
    WHERE s.Status='COMPLETED' AND dbo.fn_IsMemberOrder(s.SaleID)=1
), totals AS (
    SELECT a.UserID, a.SaleTime AS EndTime, COUNT(*) AS OrderCount, SUM(b.PayableAmount) AS PaidTotal
    FROM (SELECT DISTINCT UserID,SaleTime FROM sales) a
    JOIN sales b ON b.UserID=a.UserID AND b.SaleTime>DATEADD(hour,-24,a.SaleTime)
                AND b.SaleTime<=a.SaleTime
    GROUP BY a.UserID,a.SaleTime
), places AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY UserID ORDER BY PaidTotal DESC,EndTime) AS pos FROM totals
)
SELECT UserID,EndTime,OrderCount,PaidTotal FROM places WHERE pos=1 ORDER BY UserID;
