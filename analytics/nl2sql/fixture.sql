-- 仅用于本次新建的随机 v2.0 实验库。固定查询可见的销售日期，复用实际结算过程。
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%'
    OR (SELECT COUNT(*) FROM dbo.SaleOrder) <> 3
    OR EXISTS (SELECT 1 FROM app.SaleOwner)
    THROW 51940, N'必须使用新建的第十四周测试副本', 1;
SET XACT_ABORT ON;
BEGIN TRAN;

-- 近 7 天的下界前一秒、下界、最后一天的最后一秒。
UPDATE dbo.SaleOrder SET SaleTime = CASE SaleNo
    WHEN 'SO-DEMO-001' THEN '2026-12-12T23:59:59'
    WHEN 'SO-DEMO-002' THEN '2026-12-13T00:00:00'
    WHEN 'SO-DEMO-003' THEN '2026-12-19T23:59:59' END;

-- 可乐与矿泉水全期件数并列。纸巾虽有旧销量，近 30 天只有未成交记录。
DECLARE @sales TABLE (n int PRIMARY KEY, soldAt datetime2(0), buyer varchar(40), state varchar(10));
INSERT @sales VALUES
    (1,'2026-11-19T23:59:59',NULL,       'COMPLETED'),
    (2,'2026-12-17T11:15:00','customer', 'COMPLETED'),
    (3,'2026-12-18T11:15:00','customer', 'COMPLETED'),
    (4,'2026-12-19T09:15:00','customer2','COMPLETED'),
    (5,'2026-12-19T10:00:00','customer2','CANCELLED'),
    (6,'2026-12-19T10:15:00','customer', 'DRAFT');
DECLARE @lines TABLE (n int, sku varchar(30), qty int);
INSERT @lines VALUES (1,'P0002',1), (2,'P0001',10), (2,'P0003',10),
    (3,'P0001',10), (3,'P0003',10), (4,'P0001',2),
    (5,'P0002',4), (5,'P0001',4), (6,'P0002',1);
DECLARE @n int=1, @id bigint, @sold datetime2(0), @buyer varchar(40), @state varchar(10);
WHILE @n <= 6
BEGIN
    SELECT @sold=soldAt, @buyer=buyer, @state=state FROM @sales WHERE n=@n;
    INSERT dbo.SaleOrder(SaleNo, EmployeeID, SaleTime, PaymentMethod)
        SELECT CONCAT('SO-W14-',@n), EmployeeID, @sold, 'WECHAT'
        FROM dbo.Employee WHERE EmployeeNo='E003';
    SET @id=SCOPE_IDENTITY();
    INSERT dbo.SaleItem(SaleID,ProductID,Quantity,UnitPrice)
        SELECT @id,p.ProductID,l.qty,p.SalePrice
        FROM @lines l JOIN dbo.Product p ON p.SKU=l.sku WHERE l.n=@n;
    IF @buyer IS NOT NULL
        INSERT app.SaleOwner(SaleID,UserID,CreatedAt,SubmittedAt)
            SELECT @id,UserID,@sold,CASE WHEN @state='DRAFT' THEN NULL ELSE @sold END
            FROM app.AppUser WHERE Username=@buyer;
    IF @state='COMPLETED'
    BEGIN
        EXEC dbo.usp_CompleteOrder @SaleID=@id, @Quiet=1;
        UPDATE dbo.SaleOrder SET SaleTime=@sold WHERE SaleID=@id;
    END
    ELSE
        UPDATE dbo.SaleOrder SET Status=@state,
            TotalAmount=(SELECT SUM(LineAmount) FROM dbo.SaleItem WHERE SaleID=@id)
        WHERE SaleID=@id;
    SET @n+=1;
END;

-- 已停用商品、同一供应商重复进货、未收货的采购明细，区分筛选和去重。
INSERT dbo.Product(SKU, ProductName, CategoryID, SalePrice, Status)
    SELECT 'P0007',N'停售练习本',CategoryID,4.00,0 FROM dbo.Category WHERE CategoryCode='STATIONERY';
DECLARE @pid bigint;
INSERT dbo.PurchaseOrder(PurchaseNo,SupplierID,EmployeeID)
    SELECT 'PO-W14-1',SupplierID,EmployeeID FROM dbo.PurchaseOrder WHERE PurchaseNo='PO-DEMO-001';
SET @pid=SCOPE_IDENTITY();
INSERT dbo.PurchaseItem(PurchaseID,ProductID,Quantity,UnitCost)
    SELECT @pid,ProductID,1,2.20 FROM dbo.Product WHERE SKU='P0001';
EXEC dbo.ConfirmPurchase @pid;
INSERT dbo.PurchaseOrder(PurchaseNo,SupplierID,EmployeeID)
    SELECT 'PO-W14-2',SupplierID,EmployeeID FROM dbo.PurchaseOrder WHERE PurchaseNo='PO-DEMO-001';
SET @pid=SCOPE_IDENTITY();
INSERT dbo.PurchaseItem(PurchaseID,ProductID,Quantity,UnitCost)
    SELECT @pid,ProductID,1,1.00 FROM dbo.Product WHERE SKU='P0003';

IF (SELECT COUNT(*) FROM dbo.SaleOrder WHERE Status='COMPLETED')<>7
   OR (SELECT COUNT(*) FROM app.SaleOwner)<>5
   OR NOT EXISTS (
     SELECT own.UserID FROM dbo.SaleOrder s JOIN app.SaleOwner own ON own.SaleID=s.SaleID
     WHERE s.Status='COMPLETED' GROUP BY own.UserID HAVING SUM(s.PayableAmount)=104.50)
    THROW 51941, N'销售样例未按预期生成', 1;
COMMIT;
