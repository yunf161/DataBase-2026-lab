-- 在生成后的 CampusStoreDB_W7_Week15 上只读执行。对照快照、业务函数与真实出库流水。
SET NOCOUNT ON;
DECLARE @first date, @last date, @split date;
SELECT @first=FirstDay,@last=LastDay,@split=TrainEnd FROM analytics.DatasetInfo;
IF (SELECT COUNT(*) FROM analytics.DatasetInfo)<>1 OR DATEDIFF(day,@first,@last)<>89
   OR DATEDIFF(day,@first,@split)<>71 OR (SELECT COUNT(*) FROM analytics.ProductScope)<>6
   OR (SELECT COUNT(*) FROM analytics.DailySales)<>540
    THROW 51952,N'版本、商品数或日期覆盖异常',1;

-- 主键排除了重复商品日，按日期调用既有统计函数，逐商品包含零销量行。
IF EXISTS (
    SELECT d.SaleDate,s.ProductID,COALESCE(f.SoldQuantity,0),
           CASE WHEN d.SaleDate<=@split THEN 'train' ELSE 'test' END
    FROM analytics.SalesCalendar AS d
    CROSS JOIN analytics.ProductScope AS s
    OUTER APPLY (SELECT SoldQuantity FROM dbo.fn_SalesSummary(d.SaleDate,d.SaleDate)
                 WHERE ProductID=s.ProductID) AS f
    WHERE d.SaleDate BETWEEN @first AND @last
    EXCEPT
    SELECT SaleDate,ProductID,UnitsSold,SplitName FROM analytics.DailySales
)
    THROW 51953,N'每日销量、补零或时间切分与业务函数不一致',1;

IF EXISTS (
    SELECT ProductID,SUM(UnitsSold) FROM analytics.DailySales GROUP BY ProductID
    EXCEPT
    SELECT l.ProductID,-SUM(l.ChangeQuantity)
    FROM dbo.InventoryLog AS l JOIN dbo.SaleOrder AS o ON o.SaleID=l.SaleID
    WHERE l.ChangeType='SALE_OUT' AND o.SaleTime>=@first AND o.SaleTime<DATEADD(day,1,@last)
    GROUP BY l.ProductID
)
    THROW 51954,N'销量与实际出库流水不一致',1;

SELECT DatasetVersion,FirstDay,TrainEnd,LastDay,DatasetSHA256 FROM analytics.DatasetInfo;
SELECT SplitName,MIN(SaleDate) AS StartDate,MAX(SaleDate) AS EndDate,COUNT(*) AS RowCountTotal,
       SUM(UnitsSold) AS SoldUnits,SUM(IIF(UnitsSold=0,1,0)) AS ZeroRows
FROM analytics.DailySales GROUP BY SplitName ORDER BY MIN(SaleDate);
SELECT SaleDate,WeekdayNo,IsWeekend,IsHoliday,IsWorkday FROM analytics.SalesCalendar
WHERE SaleDate=DATEADD(day,1,@last);
