-- Python 已在本连接填好临时表。按业务时间顺序入库、销售，复用原项目的库存审计和事务。
SET NOCOUNT ON;
SET XACT_ABORT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%'
   OR EXISTS (SELECT 1 FROM dbo.SaleOrder WHERE SaleNo LIKE 'W15-%')
    THROW 51951, N'仅允许在新的实验副本加载一次合成单据', 1;
DECLARE @cashier bigint=(SELECT EmployeeID FROM dbo.Employee WHERE EmployeeNo='E003'),
        @buyer bigint=(SELECT EmployeeID FROM dbo.Employee WHERE EmployeeNo='E002'),
        @supplier bigint=(SELECT SupplierID FROM dbo.Supplier WHERE SupplierCode='S001'),
        @num varchar(30), @stamp datetime2(0), @status varchar(12), @id bigint;
DECLARE events CURSOR LOCAL FAST_FORWARD FOR
    SELECT DocNo,BusinessTime,DocStatus FROM #Docs ORDER BY BusinessTime,DocNo;

BEGIN TRAN;
OPEN events;
FETCH NEXT FROM events INTO @num,@stamp,@status;
WHILE @@FETCH_STATUS=0
BEGIN
    IF @status='RECEIVED'
    BEGIN
        INSERT dbo.PurchaseOrder(PurchaseNo,SupplierID,EmployeeID,OrderTime)
        VALUES (@num,@supplier,@buyer,@stamp);
        SET @id=SCOPE_IDENTITY();
        INSERT dbo.PurchaseItem(PurchaseID,ProductID,Quantity,UnitCost)
        SELECT @id,l.ProductID,l.Qty,ROUND(p.SalePrice*0.65,2)
        FROM #Lines AS l JOIN dbo.Product AS p ON p.ProductID=l.ProductID WHERE l.DocNo=@num;
        EXEC dbo.usp_ReceiveRestock @PurchaseID=@id, @Quiet=1;
        UPDATE dbo.PurchaseOrder SET ReceivedTime=@stamp WHERE PurchaseID=@id;
    END
    ELSE
    BEGIN
        INSERT dbo.SaleOrder(SaleNo,EmployeeID,SaleTime,PaymentMethod)
        VALUES (@num,@cashier,@stamp,'WECHAT');
        SET @id=SCOPE_IDENTITY();
        INSERT dbo.SaleItem(SaleID,ProductID,Quantity,UnitPrice)
        SELECT @id,l.ProductID,l.Qty,p.SalePrice
        FROM #Lines AS l JOIN dbo.Product AS p ON p.ProductID=l.ProductID WHERE l.DocNo=@num;
        IF @status='COMPLETED'
        BEGIN
            EXEC dbo.usp_CompleteOrder @SaleID=@id, @Quiet=1;
            -- 结算过程写入系统时间，合成样例结算完成后固定为实验业务时间。
            UPDATE dbo.SaleOrder SET SaleTime=@stamp WHERE SaleID=@id;
        END
        ELSE
            UPDATE dbo.SaleOrder SET Status=@status,
                TotalAmount=(SELECT SUM(LineAmount) FROM dbo.SaleItem WHERE SaleID=@id)
            WHERE SaleID=@id;
    END;
    FETCH NEXT FROM events INTO @num,@stamp,@status;
END;
CLOSE events;
DEALLOCATE events;
COMMIT;
