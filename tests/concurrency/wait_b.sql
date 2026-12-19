/* A1 完成以后执行 B1。B 在给同一商品 P 入库时等待。A 提交后最终 13；
   A 回滚后最终 15。两个场景的补货单均应为 RECEIVED。 */
-- STEP B1
SET NOCOUNT ON;
SET CONTEXT_INFO 0x57313342;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @purchase bigint=(SELECT PurchaseID FROM dbo.Week13Fixture);
EXEC dbo.usp_ReceiveRestock @PurchaseID=@purchase,@Quiet=1;
SELECT s.*, @@SPID AS SessionID, @@TRANCOUNT AS TranCount FROM dbo.Week13State AS s;
