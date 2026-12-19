-- 在 B1 已返回 51305、A 已提交后执行，检查两张真实销售单、库存流水和审计。
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' OR @@TRANCOUNT<>0
    THROW 51913,N'请使用独立 W7 测试库和未开启事务的会话',1;
DECLARE @saleA bigint,@saleB bigint,@product bigint;
SELECT TOP (1) @saleA=SaleA,@saleB=SaleB,@product=ProductID FROM dbo.Week13BusinessCase ORDER BY ProductID DESC;
IF @product IS NULL THROW 51913,N'请先执行 business_setup.sql',1;

IF NOT EXISTS (SELECT 1 FROM dbo.Inventory WHERE ProductID=@product AND Quantity=4)
    OR NOT EXISTS (SELECT 1 FROM dbo.SaleOrder WHERE SaleID=@saleA AND Status='COMPLETED' AND SaleTime IS NOT NULL)
    OR NOT EXISTS (SELECT 1 FROM dbo.SaleOrder WHERE SaleID=@saleB AND Status='DRAFT' AND TotalAmount=0)
    OR (SELECT COUNT(*) FROM dbo.SaleItem WHERE SaleID IN (@saleA,@saleB) AND ProductID=@product AND Quantity=6)<>2
    THROW 51913,N'要求 A 完成、B 保留草稿、两张单据各 6 件且最终库存为 4',1;
IF (SELECT COUNT(*) FROM dbo.InventoryLog WHERE SaleID IN (@saleA,@saleB))<>1
    OR NOT EXISTS (SELECT 1 FROM dbo.InventoryLog WHERE SaleID=@saleA AND ProductID=@product
                   AND ChangeType='SALE_OUT' AND ChangeQuantity=-6 AND BeforeQuantity=10 AND AfterQuantity=4)
    OR (SELECT COUNT(*) FROM dbo.InventoryAudit WHERE ProductID=@product AND OperationType='DECREASE')<>1
    THROW 51913,N'应只有 A 的一笔销售出库流水和一笔减库存审计',1;

SELECT s.SaleNo,s.SaleID,s.Status,CASE WHEN s.Status='COMPLETED' THEN s.SaleTime END AS SettledAt,
       p.SKU,d.Quantity AS Ordered,i.Quantity AS FinalStock,
       l.ChangeQuantity,l.BeforeQuantity,l.AfterQuantity
FROM dbo.SaleOrder s JOIN dbo.SaleItem d ON d.SaleID=s.SaleID
JOIN dbo.Product p ON p.ProductID=d.ProductID JOIN dbo.Inventory i ON i.ProductID=p.ProductID
LEFT JOIN dbo.InventoryLog l ON l.SaleID=s.SaleID AND l.ProductID=p.ProductID
WHERE s.SaleID IN (@saleA,@saleB) ORDER BY s.SaleID;
