-- STEP B1
-- 在第二个会话完成另一张 P×6 订单。A2 提交之前应等待；放行后预期收到业务错误 51305。
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>0
    THROW 51913,N'B1 需要独立 W7 测试库和未开启事务的会话',1;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SET CONTEXT_INFO 0x57313342;
DECLARE @sale bigint=(SELECT TOP (1) SaleB FROM dbo.Week13BusinessCase ORDER BY ProductID DESC);
IF @sale IS NULL THROW 51913,N'请先执行 business_setup.sql',1;
BEGIN TRY
    EXEC dbo.usp_CompleteOrder @SaleID=@sale,@Quiet=1;
    THROW 51913,N'第二笔订单意外成功，防超卖验证失败',1;
END TRY
BEGIN CATCH
    IF ERROR_NUMBER()<>51305 THROW;
    IF @@TRANCOUNT<>0 THROW 51913,N'失败的订单仍有未结束的事务',1;
    SELECT @@SPID AS SessionID,@sale AS SaleID,ERROR_NUMBER() AS ErrorNumber,ERROR_MESSAGE() AS ErrorMessage,
           CONVERT(int,1) AS Verified,@@TRANCOUNT AS RemainingTransactions;
END CATCH;
