WITH amounts AS (
    SELECT CONVERT(date,SaleTime) AS SaleDate,PayableAmount,
           ROW_NUMBER() OVER(PARTITION BY CONVERT(date,SaleTime) ORDER BY PayableAmount,SaleID) AS rn,
           COUNT(*) OVER(PARTITION BY CONVERT(date,SaleTime)) AS n
    FROM dbo.SaleOrder WHERE Status='COMPLETED'
), medians AS (
    SELECT SaleDate,CONVERT(decimal(16,3),AVG(PayableAmount)) AS MedianPaid
    FROM amounts WHERE rn IN ((n+1)/2,(n+2)/2) GROUP BY SaleDate
), daily AS (
    SELECT *, LAG(MedianPaid) OVER(ORDER BY SaleDate) AS PreviousMedian FROM medians
)
SELECT d.SaleDate,d.MedianPaid,d.PreviousMedian,
       SUM(CASE WHEN a.PayableAmount>d.PreviousMedian THEN 1 ELSE 0 END) AS AbovePrevious
FROM daily d JOIN amounts a ON d.SaleDate=a.SaleDate
GROUP BY d.SaleDate,d.MedianPaid,d.PreviousMedian ORDER BY d.SaleDate;
