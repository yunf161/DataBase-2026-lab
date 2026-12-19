-- 在第 15 周小卖部实验库执行。每个在售商品、每个自然日只有一行。
-- 当前库存与安全库存用于预测后的补货计算，不把期末库存用作历史特征。
CREATE OR ALTER VIEW analytics.v_DailySales
AS
WITH sold AS (
    SELECT CAST(o.SaleTime AS date) AS SaleDate, i.ProductID,
           SUM(CONVERT(bigint,i.Quantity)) AS UnitsSold
    FROM dbo.SaleOrder AS o
    JOIN dbo.SaleItem AS i ON i.SaleID=o.SaleID
    CROSS JOIN analytics.DatasetInfo AS v
    WHERE o.Status='COMPLETED'
      AND o.SaleTime >= v.FirstDay AND o.SaleTime < DATEADD(day,1,v.LastDay)
    GROUP BY CAST(o.SaleTime AS date),i.ProductID
)
SELECT d.SaleDate,p.ProductID,p.SKU,p.ProductName,d.WeekdayNo,
       d.IsWeekend,d.IsHoliday,d.IsMakeupDay,d.IsWorkday,
       COALESCE(s.UnitsSold,0) AS UnitsSold,
       CASE WHEN d.SaleDate<=v.TrainEnd THEN 'train' ELSE 'test' END AS SplitName
FROM analytics.DatasetInfo AS v
JOIN analytics.SalesCalendar AS d ON d.SaleDate BETWEEN v.FirstDay AND v.LastDay
CROSS JOIN analytics.ProductScope AS scope
JOIN dbo.Product AS p ON p.ProductID=scope.ProductID
JOIN dbo.Inventory AS inv ON inv.ProductID=p.ProductID
LEFT JOIN sold AS s ON s.ProductID=p.ProductID AND s.SaleDate=d.SaleDate;
GO
-- 固定一份可追溯快照。再次运行此脚本只刷新视图，不覆盖训练数据。
IF OBJECT_ID('analytics.DailySales','U') IS NULL
BEGIN
    SELECT * INTO analytics.DailySales FROM analytics.v_DailySales;
    ALTER TABLE analytics.DailySales ADD CONSTRAINT PK_DailySales PRIMARY KEY(SaleDate,ProductID);
    ALTER TABLE analytics.DailySales ADD CONSTRAINT CK_DailySales CHECK (UnitsSold>=0);
END;
GO
SELECT * FROM analytics.DailySales ORDER BY SaleDate, ProductID;
