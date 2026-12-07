/* 在已部署第 10–12 周脚本的专用测试库运行。A、B、观察窗口均选择同一数据库；
   各自先执行下面的环境查询，确认不同的 SPID，记录版本、隔离级别和 RCSI 设置。
   每个场景前用一个独立的已提交连接执行 01_reset.sql。不要整文件执行 A/B 脚本。 */
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT <> 0
    THROW 51900, N'请连接随机 W7 测试库并结束外层事务', 1;
IF OBJECT_ID(N'dbo.usp_CompleteOrder', N'P') IS NULL OR OBJECT_ID(N'dbo.usp_ReceiveRestock', N'P') IS NULL
    THROW 51900, N'请先部署第 10–12 周业务对象', 1;

SELECT @@SPID AS SessionID, DB_NAME() AS DatabaseName, @@VERSION AS ServerVersion,
       s.transaction_isolation_level AS IsolationLevel, d.is_read_committed_snapshot_on AS RCSI
FROM sys.dm_exec_sessions AS s CROSS JOIN sys.databases AS d
WHERE s.session_id=@@SPID AND d.database_id=DB_ID();

IF OBJECT_ID(N'dbo.Week13Fixture', N'U') IS NULL
    CREATE TABLE dbo.Week13Fixture (
        FixtureID tinyint PRIMARY KEY CHECK (FixtureID=1),
        P bigint NOT NULL, Q bigint NOT NULL, SaleID bigint NOT NULL, PurchaseID bigint NOT NULL,
        PairSaleID bigint NOT NULL, PairPurchaseID bigint NOT NULL
    );

-- 动态批次让 CREATE VIEW 独占批次，同时保证前面的测试库和依赖检查生效。
EXEC(N'CREATE OR ALTER VIEW dbo.Week13State AS
SELECT f.P, f.Q, p.Quantity AS PQuantity, q.Quantity AS QQuantity,
       s.Status AS SaleStatus, r.Status AS PurchaseStatus,
       ps.Status AS PairSaleStatus, pr.Status AS PairPurchaseStatus, pr.Remark AS PairPurchaseRemark,
       (SELECT COUNT(*) FROM dbo.InventoryLog WHERE SaleID=f.PairSaleID) AS PairSaleLogs,
       (SELECT COUNT(*) FROM dbo.InventoryLog WHERE PurchaseID=f.PairPurchaseID) AS PairPurchaseLogs
FROM dbo.Week13Fixture AS f
JOIN dbo.Inventory AS p ON p.ProductID=f.P
JOIN dbo.Inventory AS q ON q.ProductID=f.Q
JOIN dbo.SaleOrder AS s ON s.SaleID=f.SaleID
JOIN dbo.PurchaseOrder AS r ON r.PurchaseID=f.PurchaseID
JOIN dbo.SaleOrder AS ps ON ps.SaleID=f.PairSaleID
JOIN dbo.PurchaseOrder AS pr ON pr.PurchaseID=f.PairPurchaseID;');

-- 把同一次真实业务的取锁过程拆成可观察的步骤。按主键只锁指定商品；
-- 显式保留键锁，在启用优化锁的版本上也能逐步看到资源和持有者。
-- 更新时间不改变数量；真正的扣减、入库、流水和审计由第 12 周过程负责。
EXEC(N'CREATE OR ALTER PROCEDURE dbo.Week13TouchInventory @ProductID bigint AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT=0 THROW 51900,N''需要外层订单或补货事务'',1;
    DECLARE @key bigint;
    SELECT @key=ProductID FROM dbo.Inventory WITH (XLOCK, HOLDLOCK, ROWLOCK, FORCESEEK)
    WHERE ProductID=@ProductID;
    IF @key IS NULL THROW 51900,N''库存行不存在'',1;
    UPDATE dbo.Inventory WITH (ROWLOCK) SET UpdatedAt=DATEADD(second,1,UpdatedAt) WHERE ProductID=@key;
END;');
