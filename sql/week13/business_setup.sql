-- 在独立测试库初始化防超卖实验。上一轮 A、B 结束后可再次执行，创建新的商品和单据。
-- 顺序：本脚本 → A1 → B1（等待）→ A2 → B1 返回 → business_verify.sql。
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>0
    THROW 51913,N'请使用独立 W7 测试库以及没有未结束事务的会话',1;

DECLARE @tag varchar(20)=LEFT(REPLACE(CONVERT(varchar(36),NEWID()),'-',''),20);
DECLARE @sku varchar(30)=CONCAT('W13P',@tag), @product bigint, @saleA bigint, @saleB bigint;
DECLARE @category bigint=(SELECT CategoryID FROM dbo.Category WHERE CategoryCode='DRINK');
DECLARE @cashier bigint=(SELECT EmployeeID FROM dbo.Employee WHERE EmployeeNo='E003');

BEGIN TRY
    BEGIN TRAN;
    IF OBJECT_ID(N'dbo.Week13BusinessCase',N'U') IS NULL
        CREATE TABLE dbo.Week13BusinessCase(ProductID bigint PRIMARY KEY, SaleA bigint NOT NULL, SaleB bigint NOT NULL);
    INSERT dbo.Product(SKU,ProductName,CategoryID,Unit,SalePrice)
    VALUES(@sku,N'第十三周防超卖测试商品 P',@category,N'件',10.00);
    SET @product=SCOPE_IDENTITY();
    EXEC dbo.usp_AdjustInventory @ProductCode=@sku,@ChangeQuantity=10,
         @Reason=N'第十三周防超卖基线',@EmployeeNo='E001',@Quiet=1;

    INSERT dbo.SaleOrder(SaleNo,EmployeeID,PaymentMethod) VALUES(CONCAT('W13A',@tag),@cashier,'CASH');
    SET @saleA=SCOPE_IDENTITY();
    INSERT dbo.SaleOrder(SaleNo,EmployeeID,PaymentMethod) VALUES(CONCAT('W13B',@tag),@cashier,'CASH');
    SET @saleB=SCOPE_IDENTITY();
    INSERT dbo.SaleItem(SaleID,ProductID,Quantity,UnitPrice)
    VALUES(@saleA,@product,6,10.00),(@saleB,@product,6,10.00);
    INSERT dbo.Week13BusinessCase(ProductID,SaleA,SaleB) VALUES(@product,@saleA,@saleB);
    IF NOT EXISTS (SELECT 1 FROM dbo.Inventory WHERE ProductID=@product AND Quantity=10)
        THROW 51913,N'防超卖实验初始库存应为 10',1;
    COMMIT;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK;
    THROW;
END CATCH;

SELECT s.SaleNo,s.SaleID,s.Status,p.SKU,p.ProductID,i.Quantity AS InitialStock,d.Quantity AS Ordered
FROM dbo.SaleOrder s JOIN dbo.SaleItem d ON d.SaleID=s.SaleID
JOIN dbo.Product p ON p.ProductID=d.ProductID JOIN dbo.Inventory i ON i.ProductID=p.ProductID
WHERE s.SaleID IN (@saleA,@saleB) ORDER BY s.SaleID;
