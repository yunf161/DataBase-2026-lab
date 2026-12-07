/* B1 在 A 的两次读之间执行。RR 轮次等待 A3 的提交。 */
-- STEP B1
SET NOCOUNT ON;
SET CONTEXT_INFO 0x57313342;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
DECLARE @purchase bigint=(SELECT PurchaseID FROM dbo.Week13Fixture);
EXEC dbo.usp_ReceiveRestock @PurchaseID=@purchase,@Quiet=1;
SELECT @@SPID AS SessionID, Quantity, @@TRANCOUNT AS TranCount
FROM dbo.Inventory WHERE ProductID=(SELECT P FROM dbo.Week13Fixture);
