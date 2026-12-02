/* B1 持有 Q，B2 再请求 P。活动标记和库存时间戳与整个补货事务一起回滚；
   查看 Week13State 的 PairPurchaseRemark、PairPurchaseStatus 和 PairPurchaseLogs。
   B3/B4 改用与 A 相同的 P→Q，并提交同一业务。各轮开始前重新运行 01_reset.sql。 */
-- STEP B1
SET NOCOUNT ON;
IF @@TRANCOUNT<>0 THROW 51900,N'B 仍有未结束事务',1;
SET CONTEXT_INFO 0x57313342;
SET DEADLOCK_PRIORITY LOW;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @q bigint,@purchase bigint;
SELECT @q=Q,@purchase=PairPurchaseID FROM dbo.Week13Fixture;
BEGIN TRY
    BEGIN TRAN;
    EXEC dbo.Week13TouchInventory @q;
    UPDATE dbo.PurchaseOrder SET Remark=N'第13周双商品入库中' WHERE PurchaseID=@purchase;
    SELECT @@SPID AS SessionID, @q AS HeldProductID, Remark, @@TRANCOUNT AS TranCount
    FROM dbo.PurchaseOrder WHERE PurchaseID=@purchase;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    SET DEADLOCK_PRIORITY NORMAL;
    THROW;
END CATCH;

-- STEP B2
DECLARE @p bigint,@purchase bigint;
SELECT @p=P,@purchase=PairPurchaseID FROM dbo.Week13Fixture;
BEGIN TRY
    EXEC dbo.Week13TouchInventory @p;
    EXEC dbo.usp_ReceiveRestock @PurchaseID=@purchase,@Quiet=1;
    COMMIT;
    SET DEADLOCK_PRIORITY NORMAL;
    SELECT @@SPID AS SessionID, 0 AS ErrorNumber, @@TRANCOUNT AS TranCount;
END TRY
BEGIN CATCH
    DECLARE @err int=ERROR_NUMBER(), @msg nvarchar(2048)=ERROR_MESSAGE(), @state int=XACT_STATE();
    IF XACT_STATE()<>0 ROLLBACK;
    SET DEADLOCK_PRIORITY NORMAL;
    IF @err<>1205 THROW;
    SELECT @@SPID AS SessionID, @err AS ErrorNumber, @msg AS ErrorMessage,
           @state AS XactStateAtCatch, @@TRANCOUNT AS TranCount;
END CATCH;

-- STEP B3
SET NOCOUNT ON;
IF @@TRANCOUNT<>0 THROW 51900,N'B 仍有未结束事务',1;
SET CONTEXT_INFO 0x57313342;
SET DEADLOCK_PRIORITY NORMAL;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @p bigint,@purchase bigint;
SELECT @p=P,@purchase=PairPurchaseID FROM dbo.Week13Fixture;
BEGIN TRY
    BEGIN TRAN;
    EXEC dbo.Week13TouchInventory @p;
    UPDATE dbo.PurchaseOrder SET Remark=N'第13周双商品入库中' WHERE PurchaseID=@purchase;
    SELECT @@SPID AS SessionID, @p AS HeldProductID, @@TRANCOUNT AS TranCount;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;

-- STEP B4
DECLARE @q bigint,@purchase bigint;
SELECT @q=Q,@purchase=PairPurchaseID FROM dbo.Week13Fixture;
BEGIN TRY
    EXEC dbo.Week13TouchInventory @q;
    EXEC dbo.usp_ReceiveRestock @PurchaseID=@purchase,@Quiet=1;
    COMMIT;
    SELECT @@SPID AS SessionID, 0 AS ErrorNumber, @@TRANCOUNT AS TranCount;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;
