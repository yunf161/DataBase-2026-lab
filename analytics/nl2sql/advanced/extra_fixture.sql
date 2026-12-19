-- 追加到第 14 周固定样例。此脚本只允许在本次随机测试库运行一次。
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%'
   OR (SELECT COUNT(*) FROM dbo.SaleOrder) <> 9
   OR (SELECT COUNT(*) FROM dbo.PurchaseOrder) <> 5
   OR NOT EXISTS (SELECT 1 FROM dbo.SaleOrder WHERE SaleNo='SO-W14-6' AND Status='DRAFT')
   OR EXISTS (SELECT 1 FROM app.AppUser WHERE Username LIKE 'adv[_]%')
    THROW 51942, N'请先在新的临时库装载第 14 周固定样例', 1;
SET XACT_ABORT ON;
BEGIN TRAN;

-- 合成顾客的认证字段仅为占位符。保留一个从未下单的账号。
INSERT app.AppUser(Username,PasswordHash,DisplayName,RoleName,CreatedAt) VALUES
    ('adv_empty','!',N'样例未消费','CUSTOMER','2026-12-01T08:00:00'),
    ('adv_edge', '!',N'样例恰七天','CUSTOMER','2026-12-01T08:00:00'),
    ('adv_late', '!',N'样例迟一秒','CUSTOMER','2026-12-01T08:00:00'),
    ('adv_twin', '!',N'样例同时下单','CUSTOMER','2026-12-01T08:00:00');

-- 可乐原由 S001 供货。向 S002 再进 23 瓶，后面售出 9 瓶，期末恰好等于预警值 20。
INSERT dbo.PurchaseOrder(PurchaseNo,SupplierID,EmployeeID,OrderTime)
    SELECT 'PO-ADV-1',SupplierID,EmployeeID,'2026-12-11T09:00:00'
    FROM dbo.PurchaseOrder WHERE PurchaseNo='PO-DEMO-002';
DECLARE @purchase bigint=SCOPE_IDENTITY();
INSERT dbo.PurchaseItem(PurchaseID,ProductID,Quantity,UnitCost)
    SELECT @purchase,ProductID,23,2.30 FROM dbo.Product WHERE SKU='P0001';
EXEC dbo.usp_ReceiveRestock @PurchaseID=@purchase, @Quiet=1;
UPDATE dbo.PurchaseOrder SET ReceivedTime='2026-12-11T10:00:00' WHERE PurchaseID=@purchase;

-- 1 和 9 相差 168 小时，2 和 10 多 1 秒。3 和 4 同时成交且等额，商品组合不同。
DECLARE @orders TABLE (n int PRIMARY KEY, sold datetime2(0), buyer varchar(40));
INSERT @orders VALUES
    (1, '2026-12-12T08:00:00','adv_edge'),
    (2, '2026-12-12T10:00:00','adv_late'),
    (3, '2026-12-13T08:00:00','adv_twin'),
    (4, '2026-12-13T08:00:00','adv_twin'),
    (5, '2026-12-14T08:00:00','customer2'),
    (6, '2026-12-15T08:00:00','customer2'),
    (7, '2026-12-16T08:00:00',NULL),
    (8, '2026-12-18T09:00:00','customer'),
    (9, '2026-12-19T08:00:00','adv_edge'),
    (10,'2026-12-19T10:00:01','adv_late');

-- 3 和 6 中薯片的历史成交价为 4.50 元。两单逐行分摊优惠后均多出 0.01 元。
-- 第 6 单有两行并列最大金额，适合检查分摊尾差的归属。
DECLARE @items TABLE (n int, sku varchar(30), qty int, price decimal(10,2), PRIMARY KEY(n,sku));
INSERT @items VALUES
    (1,'P0004',1,NULL),
    (2,'P0003',1,NULL),
    (3,'P0001',1,NULL),(3,'P0004',1,4.50),(3,'P0005',1,NULL),
    (4,'P0001',2,NULL),(4,'P0003',3,NULL),
    (5,'P0001',1,NULL),
    (6,'P0001',1,NULL),(6,'P0002',1,NULL),(6,'P0004',1,4.50),(6,'P0005',1,NULL),
    (7,'P0001',3,NULL),(7,'P0004',2,NULL),
    (8,'P0002',1,NULL),(8,'P0005',1,NULL),
    (9,'P0004',1,NULL),
    (10,'P0001',1,NULL),(10,'P0003',1,NULL);

DECLARE @n int=1, @id bigint, @sold datetime2(0), @buyer varchar(40);
WHILE @n <= 10
BEGIN
    SELECT @sold=sold, @buyer=buyer FROM @orders WHERE n=@n;
    INSERT dbo.SaleOrder(SaleNo,EmployeeID,SaleTime,PaymentMethod)
        SELECT CONCAT('SO-ADV-',@n),EmployeeID,@sold,'WECHAT'
        FROM dbo.Employee WHERE EmployeeNo='E003';
    SET @id=SCOPE_IDENTITY();
    INSERT dbo.SaleItem(SaleID,ProductID,Quantity,UnitPrice)
        SELECT @id,p.ProductID,i.qty,COALESCE(i.price,p.SalePrice)
        FROM @items i JOIN dbo.Product p ON p.SKU=i.sku
        WHERE i.n=@n ORDER BY p.ProductID;
    IF @buyer IS NOT NULL
        INSERT app.SaleOwner(SaleID,UserID,CreatedAt,SubmittedAt)
            SELECT @id,UserID,@sold,@sold FROM app.AppUser WHERE Username=@buyer;
    EXEC dbo.usp_CompleteOrder @SaleID=@id, @Quiet=1;
    UPDATE dbo.SaleOrder SET SaleTime=@sold WHERE SaleID=@id;
    SET @n+=1;
END;

IF (SELECT COUNT(*) FROM dbo.SaleOrder WHERE Status='COMPLETED')<>17
    OR (SELECT COUNT(*) FROM app.SaleOwner)<>14
    OR (SELECT COUNT(*) FROM dbo.SaleOrder
        WHERE SaleNo IN ('SO-ADV-3','SO-ADV-4') AND PayableAmount=12.35)<>2
    OR NOT EXISTS (SELECT 1 FROM dbo.Inventory i JOIN dbo.Product p ON p.ProductID=i.ProductID
                   WHERE p.SKU='P0001' AND i.Quantity=20 AND i.MinQuantity=20)
    THROW 51943, N'复杂查询样例未按预期生成', 1;
COMMIT;
