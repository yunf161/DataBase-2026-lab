/* 反序：reset → A1(P) → B1(Q) → A2(等 Q) → observe → B2(求 P)。
   B 的死锁优先级较低，预期 B 报 1205、整个补货事务回滚。A 随后成功扣 P×2、Q×1。
   同序：reset → A3(P) → B3(等 P) → observe → A4(Q/提交) → B3 获 P → B4(Q/提交)。
   同序重跑的单据数量、过程和业务规则相同，只改变取锁顺序。 */
-- STEP A1
SET NOCOUNT ON;
IF @@TRANCOUNT<>0 THROW 51900,N'A 仍有未结束事务',1;
SET CONTEXT_INFO 0x57313341;
SET DEADLOCK_PRIORITY NORMAL;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @p bigint=(SELECT P FROM dbo.Week13Fixture);
BEGIN TRY
    BEGIN TRAN;
    EXEC dbo.Week13TouchInventory @p;
    SELECT @@SPID AS SessionID, @p AS HeldProductID, @@TRANCOUNT AS TranCount;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;

-- STEP A2
DECLARE @q bigint,@sale bigint;
SELECT @q=Q,@sale=PairSaleID FROM dbo.Week13Fixture;
BEGIN TRY
    EXEC dbo.Week13TouchInventory @q;
    EXEC dbo.usp_CompleteOrder @SaleID=@sale,@Quiet=1;
    COMMIT;
    SELECT @@SPID AS SessionID, 0 AS ErrorNumber, @@TRANCOUNT AS TranCount;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;

-- STEP A3
SET NOCOUNT ON;
IF @@TRANCOUNT<>0 THROW 51900,N'A 仍有未结束事务',1;
SET CONTEXT_INFO 0x57313341;
SET DEADLOCK_PRIORITY NORMAL;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @p bigint=(SELECT P FROM dbo.Week13Fixture);
BEGIN TRY
    BEGIN TRAN;
    EXEC dbo.Week13TouchInventory @p;
    SELECT @@SPID AS SessionID, @p AS HeldProductID, @@TRANCOUNT AS TranCount;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;

-- STEP A4
DECLARE @q bigint,@sale bigint;
SELECT @q=Q,@sale=PairSaleID FROM dbo.Week13Fixture;
BEGIN TRY
    EXEC dbo.Week13TouchInventory @q;
    EXEC dbo.usp_CompleteOrder @SaleID=@sale,@Quiet=1;
    COMMIT;
    SELECT @@SPID AS SessionID, 0 AS ErrorNumber, @@TRANCOUNT AS TranCount;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;
