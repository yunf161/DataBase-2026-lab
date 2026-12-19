-- 仅在本次生成器新建的、尚未发布的实验库中执行。
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%'
   OR (SELECT COUNT(*) FROM dbo.SaleOrder) <> 3
   OR EXISTS (SELECT 1 FROM dbo.SaleOrder WHERE SaleNo NOT IN ('SO-DEMO-001','SO-DEMO-002','SO-DEMO-003'))
   OR SCHEMA_ID('analytics') IS NOT NULL
    THROW 51950, N'第 15 周必须从新建的小卖部副本开始', 1;
EXEC(N'CREATE SCHEMA analytics AUTHORIZATION dbo');

CREATE TABLE analytics.DatasetInfo (
    DatasetVersion varchar(40) PRIMARY KEY, Seed int NOT NULL,
    FirstDay date NOT NULL, TrainEnd date NOT NULL, LastDay date NOT NULL,
    DatasetSHA256 char(64) NULL, CHECK (FirstDay <= TrainEnd AND TrainEnd < LastDay)
);
INSERT analytics.DatasetInfo VALUES ('campus-20261219-v1', 20261219, '20260921', '20261201', '20261219', NULL);

-- 固定迁移自带样例的业务日期。生成器运行当天不参与特征或标签。
DECLARE @first date = (SELECT FirstDay FROM analytics.DatasetInfo);
UPDATE dbo.SaleOrder SET SaleTime=DATEADD(day, -1, @first);
UPDATE dbo.PurchaseOrder
SET OrderTime=DATEADD(day,-4,@first),
    ReceivedTime=CASE WHEN Status='RECEIVED' THEN DATEADD(day,-3,@first) END;

CREATE TABLE analytics.ProductScope (
    ProductID bigint PRIMARY KEY REFERENCES dbo.Product(ProductID),
    OpeningStock int NOT NULL, MinQuantity int NOT NULL
);
INSERT analytics.ProductScope
SELECT p.ProductID, i.Quantity, i.MinQuantity
FROM dbo.Product AS p
JOIN dbo.Category AS c ON c.CategoryID=p.CategoryID
JOIN dbo.Inventory AS i ON i.ProductID=p.ProductID
WHERE p.Status=1 AND c.Status=1;

-- 含次日已知日历，不含次日销量。周一为 1，与 SET DATEFIRST 无关。
-- 国务院办公厅 2026 年部分节假日安排，9 月 20 日在样本期外。
CREATE TABLE analytics.SalesCalendar (
    SaleDate date PRIMARY KEY, WeekdayNo tinyint NOT NULL CHECK (WeekdayNo BETWEEN 1 AND 7),
    IsWeekend bit NOT NULL, IsHoliday bit NOT NULL, IsMakeupDay bit NOT NULL,
    IsWorkday bit NOT NULL, HolidayName nvarchar(10) NULL
);
WITH days AS (
    SELECT FirstDay AS d, LastDay AS stop FROM analytics.DatasetInfo
    UNION ALL
    SELECT DATEADD(day,1,d),stop FROM days WHERE d<=stop
), labeled AS (
    SELECT d, DATEDIFF(day,'19000101',d)%7+1 AS wd,
           CASE WHEN d BETWEEN '20260925' AND '20260927' THEN N'中秋节'
                WHEN d BETWEEN '20261001' AND '20261007' THEN N'国庆节' END AS holiday,
           CASE WHEN d='20261010' THEN 1 ELSE 0 END AS makeup
    FROM days
)
INSERT analytics.SalesCalendar
SELECT d, wd, IIF(wd>=6,1,0), IIF(holiday IS NULL,0,1), makeup,
       IIF(holiday IS NULL AND (wd<=5 OR makeup=1),1,0), holiday
FROM labeled;
