-- 第 17 周，只在第 17 周独立实验库或验收副本中部署。保留旧批次、反馈和采购单。
IF (DB_NAME()<>N'CampusStoreDB_W7_Week17' AND DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%')
   OR OBJECT_ID('analytics.prediction_result','U') IS NULL
   OR NOT EXISTS (SELECT 1 FROM sys.parameters WHERE object_id=OBJECT_ID('dbo.usp_ReceiveRestock')
                  AND name=N'@ForecastRunID')
    THROW 51972,N'需要已部署第 16 周预测表和新版入库过程的第 17 周实验库',1;

IF OBJECT_ID('analytics.restock_attempt','U') IS NULL
BEGIN
    CREATE TABLE analytics.restock_attempt (
        AttemptID bigint IDENTITY PRIMARY KEY,
        BusinessDate date NOT NULL,
        RunID bigint NULL REFERENCES analytics.prediction_run(RunID),
        PurchaseID bigint NULL REFERENCES dbo.PurchaseOrder(PurchaseID),
        Status varchar(12) NOT NULL,
        StartedAt datetime2(3) NOT NULL, FinishedAt datetime2(3) NOT NULL DEFAULT SYSDATETIME(),
        ErrorNumber int NULL, ErrorMessage nvarchar(2048) NULL,
        CHECK ((Status='SUCCEEDED' AND RunID IS NOT NULL AND ErrorNumber IS NULL AND ErrorMessage IS NULL)
            OR (Status='FAILED' AND PurchaseID IS NULL AND ErrorNumber IS NOT NULL AND ErrorMessage IS NOT NULL))
    );
    -- 同一门店每个目标日只执行一次，即使后来产生了新的预测批次。
    CREATE UNIQUE INDEX UX_Restock_BusinessDay ON analytics.restock_attempt(BusinessDate)
        WHERE Status='SUCCEEDED';
    CREATE UNIQUE INDEX UX_Restock_Purchase ON analytics.restock_attempt(PurchaseID)
        WHERE PurchaseID IS NOT NULL;
END;
IF OBJECT_ID('analytics.restock_feedback','U') IS NULL
CREATE TABLE analytics.restock_feedback (
    AttemptID bigint NOT NULL REFERENCES analytics.restock_attempt(AttemptID),
    ProductID bigint NOT NULL REFERENCES dbo.Product(ProductID),
    ForecastQty int NOT NULL CHECK(ForecastQty>=0),
    SuggestedQty int NOT NULL CHECK(SuggestedQty>=0),
    ActualQty int NOT NULL CHECK(ActualQty>=0),
    StockBefore int NOT NULL, StockAfter int NOT NULL,
    Status varchar(12) NOT NULL, Reason nvarchar(2048) NOT NULL,
    PRIMARY KEY(AttemptID,ProductID),
    CHECK (StockAfter-StockBefore=ActualQty),
    CHECK ((Status='RECEIVED' AND ActualQty=SuggestedQty AND ActualQty>0)
        OR (Status='SKIPPED' AND ActualQty=0 AND SuggestedQty=0)
        OR (Status='FAILED' AND ActualQty=0))
);
GO

CREATE OR ALTER PROCEDURE analytics.usp_ApplyForecastRestock
    @BusinessDate date, @SupplierCode varchar(20), @EmployeeNo varchar(20), @FailAfterStock bit=0
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @@TRANCOUNT<>0 THROW 51973,N'请在独立连接执行，确保失败日志能在回滚后提交',1;
    IF @BusinessDate IS NULL THROW 51974,N'必须提供目标补货日期',1;
    IF @FailAfterStock=1 AND DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%'
        THROW 51973,N'故障注入仅供独立验收副本使用',1;
    DECLARE @started datetime2(3)=SYSDATETIME(), @lock int, @attempt bigint, @run bigint,
            @purchase bigint, @employee bigint, @supplier bigint, @expected int,
            @resource nvarchar(255)=CONCAT(N'CampusStore/Forecast/',CONVERT(char(8),@BusinessDate,112));
    DECLARE @plan TABLE (
        ProductID bigint PRIMARY KEY, ForecastQty int, SuggestedQty int, StockBefore int,
        SnapshotStock int, MinQuantity int, SafetyStock int, Active bit, UnitCost decimal(10,2)
    );
    BEGIN TRY
        BEGIN TRAN;
        EXEC @lock=sys.sp_getapplock @Resource=@resource,@LockMode='Exclusive',
             @LockOwner='Transaction',@LockTimeout=15000;
        IF @lock<0 THROW 51975,N'未取得当日补货锁',1;
        IF NOT EXISTS (SELECT 1 FROM analytics.DatasetInfo WITH (HOLDLOCK)
                       WHERE DATEADD(day,1,LastDay)=@BusinessDate)
            THROW 51974,N'业务日期与历史数据的下一日不符，拒绝过期或错日预测',1;

        SELECT @employee=EmployeeID FROM dbo.Employee WITH (HOLDLOCK)
            WHERE EmployeeNo=@EmployeeNo AND Status=1 AND RoleName IN ('PURCHASER','ADMIN');
        SELECT @supplier=SupplierID FROM dbo.Supplier WITH (HOLDLOCK)
            WHERE SupplierCode=@SupplierCode AND Status=1;
        IF @employee IS NULL OR @supplier IS NULL THROW 51976,N'采购人员或供应商无效',1;

        SELECT @attempt=AttemptID FROM analytics.restock_attempt
            WHERE BusinessDate=@BusinessDate AND Status='SUCCEEDED';
        IF @attempt IS NOT NULL
        BEGIN
            COMMIT;
            SELECT @attempt AS AttemptID,CONVERT(bit,1) AS Replayed;
            RETURN;
        END;

        SELECT @expected=COUNT(*) FROM analytics.ProductScope WITH (HOLDLOCK);
        IF @expected<>6 THROW 51977,N'当前实验商品范围不完整',1;
        -- 按整个批次选择，不能为各商品分别选取日期或版本不同的最新一行。
        SELECT TOP (1) @run=h.RunID
        FROM analytics.prediction_run h WITH (HOLDLOCK)
        JOIN analytics.DatasetInfo d ON d.DatasetVersion=h.DatasetVersion AND d.DatasetSHA256=h.DatasetSHA256
        WHERE h.Status='SUCCEEDED' AND h.PredictionDate=@BusinessDate
          AND h.FirstDay=d.FirstDay AND h.LastDay=d.LastDay AND h.TrainEnd=d.TrainEnd
          AND (SELECT COUNT(*) FROM analytics.prediction_result r WITH (HOLDLOCK)
               WHERE r.RunID=h.RunID)=@expected
          AND NOT EXISTS (SELECT ProductID FROM analytics.ProductScope
                          EXCEPT SELECT ProductID FROM analytics.prediction_result WITH (HOLDLOCK)
                                 WHERE RunID=h.RunID)
        ORDER BY h.FinishedAt DESC,h.RunID DESC;
        IF @run IS NULL THROW 51977,N'未找到匹配本次日期和版本且商品完整的成功预测',1;

        INSERT @plan
        SELECT r.ProductID,r.ForecastQty,r.SuggestedQty,i.Quantity,r.CurrentStock,
               i.MinQuantity,r.SafetyStock,IIF(p.Status=1 AND c.Status=1,1,0),
               COALESCE(cost.UnitCost,CONVERT(decimal(10,2),ROUND(p.SalePrice*0.6,2)))
        FROM analytics.prediction_result r WITH (HOLDLOCK)
        JOIN dbo.Product p WITH (HOLDLOCK) ON p.ProductID=r.ProductID
        JOIN dbo.Category c WITH (HOLDLOCK) ON c.CategoryID=p.CategoryID
        JOIN dbo.Inventory i WITH (UPDLOCK,HOLDLOCK) ON i.ProductID=r.ProductID
        OUTER APPLY (SELECT TOP (1) pi.UnitCost FROM dbo.PurchaseItem pi
                     JOIN dbo.PurchaseOrder po ON po.PurchaseID=pi.PurchaseID
                     WHERE pi.ProductID=r.ProductID AND po.Status='RECEIVED'
                     ORDER BY po.ReceivedTime DESC,po.PurchaseID DESC) cost
        WHERE r.RunID=@run;
        IF @@ROWCOUNT<>@expected OR EXISTS (SELECT 1 FROM @plan WHERE Active=0 OR SuggestedQty<0
                                             OR SuggestedQty>1000000-StockBefore)
            THROW 51978,N'商品、分类、库存记录或建议数量无效',1;
        IF EXISTS (SELECT 1 FROM @plan WHERE SnapshotStock<>StockBefore OR SafetyStock<>MinQuantity)
            THROW 51979,N'当前库存或安全库存已变化，请重新预测后再入库',1;

        IF EXISTS (SELECT 1 FROM @plan WHERE SuggestedQty>0)
        BEGIN
            INSERT dbo.PurchaseOrder(PurchaseNo,SupplierID,EmployeeID,Remark)
            VALUES(CONCAT('W17-',CONVERT(char(8),@BusinessDate,112)),@supplier,@employee,
                   CONCAT(N'预测补货，运行编号 ',@run));
            SET @purchase=SCOPE_IDENTITY();
            INSERT dbo.PurchaseItem(PurchaseID,ProductID,Quantity,UnitCost)
            SELECT @purchase,ProductID,SuggestedQty,UnitCost FROM @plan WHERE SuggestedQty>0;
            EXEC dbo.usp_ReceiveRestock @PurchaseID=@purchase,@EmployeeID=@employee,
                 @Quiet=1,@FailAfterStock=@FailAfterStock,@ForecastRunID=@run;
        END;

        INSERT analytics.restock_attempt(BusinessDate,RunID,PurchaseID,Status,StartedAt)
            VALUES(@BusinessDate,@run,@purchase,'SUCCEEDED',@started);
        SET @attempt=SCOPE_IDENTITY();
        -- 实际入库量取库存真实变动。数量或流水不符时回滚整单。
        INSERT analytics.restock_feedback
        SELECT @attempt,p.ProductID,p.ForecastQty,p.SuggestedQty,i.Quantity-p.StockBefore,
               p.StockBefore,i.Quantity,IIF(p.SuggestedQty=0,'SKIPPED','RECEIVED'),
               IIF(p.SuggestedQty=0,N'库存已覆盖预计需求和安全库存',N'按本次建议量全额入库')
        FROM @plan p JOIN dbo.Inventory i ON i.ProductID=p.ProductID;
        IF @@ROWCOUNT<>@expected OR EXISTS (
            SELECT ProductID,SuggestedQty,StockBefore,StockBefore+SuggestedQty FROM @plan WHERE SuggestedQty>0
            EXCEPT SELECT ProductID,ChangeQuantity,BeforeQuantity,AfterQuantity
                   FROM dbo.InventoryLog WHERE PurchaseID=@purchase AND ChangeType='PURCHASE_IN'
        ) THROW 51980,N'反馈与库存流水不一致',1;
        COMMIT;
        SELECT @attempt AS AttemptID, CONVERT(bit,0) AS Replayed;
    END TRY
    BEGIN CATCH
        DECLARE @errno int=ERROR_NUMBER(), @reason nvarchar(2048)=ERROR_MESSAGE();
        IF XACT_STATE()<>0 ROLLBACK;
        -- 单据、库存、审计、流水与成功反馈均已回滚。此处使用独立事务持久化失败信息。
        BEGIN TRAN;
        INSERT analytics.restock_attempt(BusinessDate,RunID,Status,StartedAt,ErrorNumber,ErrorMessage)
            VALUES(@BusinessDate,@run,'FAILED',@started,@errno,@reason);
        SET @attempt=SCOPE_IDENTITY();
        INSERT analytics.restock_feedback
            SELECT @attempt,ProductID,ForecastQty,SuggestedQty,0,StockBefore,StockBefore,'FAILED',@reason
            FROM @plan;
        COMMIT;
        THROW;
    END CATCH;
END;
GO
CREATE OR ALTER VIEW analytics.v_RestockFeedback AS
SELECT a.AttemptID,a.BusinessDate,a.RunID,h.DatasetVersion,h.PredictionDate,
       a.PurchaseID,o.PurchaseNo,f.ProductID,p.SKU,p.ProductName,r.PredictedUnits,
       f.ForecastQty,r.SafetyStock,f.SuggestedQty,f.ActualQty,f.StockBefore,f.StockAfter,
       f.Status,f.Reason,a.Status AS RunStatus,a.StartedAt,a.FinishedAt
FROM analytics.restock_attempt a
JOIN analytics.restock_feedback f ON f.AttemptID=a.AttemptID
JOIN analytics.prediction_run h ON h.RunID=a.RunID
JOIN analytics.prediction_result r ON r.RunID=a.RunID AND r.ProductID=f.ProductID
JOIN dbo.Product p ON p.ProductID=f.ProductID
LEFT JOIN dbo.PurchaseOrder o ON o.PurchaseID=a.PurchaseID;
