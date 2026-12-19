-- STEP A1
-- 会话 A 单独执行本段。真实订单完成过程在外层事务内把库存从 10 扣为 4，暂停并转到 B1。
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>0
    THROW 51913,N'A1 需要独立 W7 测试库和未开启事务的会话',1;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SET CONTEXT_INFO 0x57313341;
DECLARE @sale bigint,@product bigint;
SELECT TOP (1) @sale=SaleA,@product=ProductID FROM dbo.Week13BusinessCase ORDER BY ProductID DESC;
IF @sale IS NULL THROW 51913,N'请先执行 business_setup.sql',1;
BEGIN TRY
    BEGIN TRAN;
    EXEC dbo.usp_CompleteOrder @SaleID=@sale,@Quiet=1;
    EXEC sys.sp_set_session_context @key=N'Week13BusinessA',@value=@sale;
    SELECT @@SPID AS SessionID,s.SaleNo,s.Status,i.Quantity AS StockBeforeCommit,@@TRANCOUNT AS OpenTransactions
    FROM dbo.SaleOrder s CROSS JOIN dbo.Inventory i WHERE s.SaleID=@sale AND i.ProductID=@product;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;
GO
-- STEP A2
-- 观察到 B 等待后，仍在 A 窗口单独执行本段，让 B 重新判断可用库存。
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>1 OR SESSION_CONTEXT(N'Week13BusinessA') IS NULL
    THROW 51913,N'请在已经完成 A1 的同一会话中提交',1;
COMMIT;
EXEC sys.sp_set_session_context @key=N'Week13BusinessA',@value=NULL;
SELECT @@SPID AS SessionID,@@TRANCOUNT AS RemainingTransactions;
