/* 两轮均为 A1 → B 读取 → A2。第一轮 B1 脏读，第二轮 B2 已提交读。
   RCSI 关闭时 B2 会等待，要在 B2 仍运行时由 A2 回滚。 */
-- STEP A1
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>0
    THROW 51900,N'A1 需要没有外层事务的测试库连接',1;
SET CONTEXT_INFO 0x57313341;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @purchase bigint=(SELECT PurchaseID FROM dbo.Week13Fixture);
BEGIN TRY
    BEGIN TRAN;
    EXEC dbo.usp_ReceiveRestock @PurchaseID=@purchase,@Quiet=1;
    SELECT @@SPID AS SessionID, i.Quantity, @@TRANCOUNT AS TranCount
    FROM dbo.Inventory AS i WHERE i.ProductID=(SELECT P FROM dbo.Week13Fixture);
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;

-- STEP A2
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>1
    OR ISNULL(SUBSTRING(CONTEXT_INFO(),1,4),0x00)<>0x57313341
    THROW 51900,N'请在已暂停于 A1 的测试库连接中回滚',1;
ROLLBACK;
SELECT @@SPID AS SessionID, @@TRANCOUNT AS TranCount;
