/* 每轮生成独立业务单据，旧订单与流水的关联仍可追溯。使用实验库种子中的商品分类、
   员工和供应商。A、B 须先提交或回滚。如需释放中断的会话，见 99_cleanup.sql。 */
SET NOCOUNT ON;
SET XACT_ABORT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT <> 0
    THROW 51900, N'需要已提交的测试库连接', 1;
IF OBJECT_ID(N'dbo.Week13Fixture', N'U') IS NULL THROW 51900, N'请先执行 00_setup.sql', 1;
DECLARE @tag varchar(12)=LEFT(REPLACE(CONVERT(varchar(36),NEWID()),'-',''),12);
DECLARE @skuP varchar(30)=CONCAT('W13P-',@tag), @skuQ varchar(30)=CONCAT('W13Q-',@tag);
DECLARE @p bigint, @q bigint, @sale bigint, @purchase bigint, @pairSale bigint, @pairPurchase bigint;
DECLARE @category bigint=(SELECT CategoryID FROM dbo.Category WHERE CategoryCode='DRINK');
DECLARE @seller bigint=(SELECT EmployeeID FROM dbo.Employee WHERE EmployeeNo='E003');
DECLARE @buyer bigint=(SELECT EmployeeID FROM dbo.Employee WHERE EmployeeNo='E002');
DECLARE @supplier bigint=(SELECT SupplierID FROM dbo.Supplier WHERE SupplierCode='S001');

BEGIN TRY
    BEGIN TRAN;
    INSERT dbo.Product(SKU,ProductName,CategoryID,SalePrice) VALUES(@skuP,N'第13周商品 P',@category,10);
    SET @p=SCOPE_IDENTITY();
    INSERT dbo.Product(SKU,ProductName,CategoryID,SalePrice) VALUES(@skuQ,N'第13周商品 Q',@category,20);
    SET @q=SCOPE_IDENTITY();
    EXEC dbo.usp_AdjustInventory @skuP,10,N'第13周库存基线','E001',@Quiet=1;
    EXEC dbo.usp_AdjustInventory @skuQ,8,N'第13周库存基线','E001',@Quiet=1;

    INSERT dbo.SaleOrder(SaleNo,EmployeeID,PaymentMethod) VALUES(CONCAT('W13S-',@tag),@seller,'CASH');
    SET @sale=SCOPE_IDENTITY();
    INSERT dbo.SaleItem(SaleID,ProductID,Quantity,UnitPrice) VALUES(@sale,@p,2,10);
    INSERT dbo.PurchaseOrder(PurchaseNo,SupplierID,EmployeeID) VALUES(CONCAT('W13R-',@tag),@supplier,@buyer);
    SET @purchase=SCOPE_IDENTITY();
    INSERT dbo.PurchaseItem(PurchaseID,ProductID,Quantity,UnitCost) VALUES(@purchase,@p,5,2);

    INSERT dbo.SaleOrder(SaleNo,EmployeeID,PaymentMethod) VALUES(CONCAT('W13S2-',@tag),@seller,'CASH');
    SET @pairSale=SCOPE_IDENTITY();
    INSERT dbo.SaleItem(SaleID,ProductID,Quantity,UnitPrice) VALUES(@pairSale,@p,2,10),(@pairSale,@q,1,20);
    INSERT dbo.PurchaseOrder(PurchaseNo,SupplierID,EmployeeID) VALUES(CONCAT('W13R2-',@tag),@supplier,@buyer);
    SET @pairPurchase=SCOPE_IDENTITY();
    INSERT dbo.PurchaseItem(PurchaseID,ProductID,Quantity,UnitCost)
    VALUES(@pairPurchase,@p,5,2),(@pairPurchase,@q,3,3);

    DELETE dbo.Week13Fixture WHERE FixtureID=1;
    INSERT dbo.Week13Fixture(FixtureID,P,Q,SaleID,PurchaseID,PairSaleID,PairPurchaseID)
    VALUES(1,@p,@q,@sale,@purchase,@pairSale,@pairPurchase);
    COMMIT;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;
SELECT * FROM dbo.Week13State;
