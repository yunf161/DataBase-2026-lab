/* 写入等待。先 reset。提交轮次 A1 → B1 暂停 → observe → A2 → B1 返回；
   再次 reset，回滚轮次按相同顺序用 A3 释放锁。B1 返回后看 Week13State。 */
-- STEP A1
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>0
    THROW 51900,N'A1 需要没有外层事务的测试库连接',1;
SET CONTEXT_INFO 0x57313341;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @sale bigint=(SELECT SaleID FROM dbo.Week13Fixture);
BEGIN TRY
    BEGIN TRAN;
    EXEC dbo.usp_CompleteOrder @SaleID=@sale,@Quiet=1;
    SELECT @@SPID AS SessionID, i.Quantity, @@TRANCOUNT AS TranCount
    FROM dbo.Inventory i WHERE i.ProductID=(SELECT P FROM dbo.Week13Fixture);
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;

-- STEP A2
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>1
    OR ISNULL(SUBSTRING(CONTEXT_INFO(),1,4),0x00)<>0x57313341
    THROW 51900,N'请在已暂停于 A1 的测试库连接中提交',1;
COMMIT;
SELECT @@SPID AS SessionID, @@TRANCOUNT AS TranCount;

-- STEP A3
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>1
    OR ISNULL(SUBSTRING(CONTEXT_INFO(),1,4),0x00)<>0x57313341
    THROW 51900,N'请在已暂停于 A1 的测试库连接中回滚',1;
ROLLBACK;
SELECT @@SPID AS SessionID, @@TRANCOUNT AS TranCount;
