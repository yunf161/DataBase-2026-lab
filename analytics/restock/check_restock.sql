-- 在第 17 周库用 SSMS 运行。只读，按该次补货的单据核对，不用以后的实时库存代替历史值。
IF DB_NAME()<>N'CampusStoreDB_W7_Week17' THROW 51981,N'请切换到第 17 周实验库',1;
DECLARE @day date='20261220';

SELECT a.AttemptID,a.BusinessDate,a.RunID,h.DatasetVersion,h.DatasetSHA256,h.Status AS ForecastStatus,
       h.PredictionDate,a.Status AS RestockStatus,a.StartedAt,a.FinishedAt,a.ErrorNumber,a.ErrorMessage,
       o.PurchaseNo,o.Status AS PurchaseStatus,o.ReceivedTime,o.TotalAmount
FROM analytics.restock_attempt a
LEFT JOIN analytics.prediction_run h ON h.RunID=a.RunID
LEFT JOIN dbo.PurchaseOrder o ON o.PurchaseID=a.PurchaseID
WHERE a.BusinessDate=@day ORDER BY a.AttemptID;

SELECT f.AttemptID,f.RunID,f.SKU,f.ProductName,f.PredictedUnits,f.ForecastQty,f.SafetyStock,
       f.StockBefore,f.SuggestedQty,f.ActualQty,f.StockAfter,f.Status,f.Reason,
       i.Quantity AS PurchaseQty,l.ChangeQuantity,l.BeforeQuantity,l.AfterQuantity,
       CASE WHEN f.Status='RECEIVED' AND f.ActualQty=i.Quantity AND f.ActualQty=l.ChangeQuantity
              AND f.StockBefore=l.BeforeQuantity AND f.StockAfter=l.AfterQuantity THEN N'入库一致'
            WHEN f.Status='SKIPPED' AND i.ProductID IS NULL AND l.ProductID IS NULL THEN N'跳过一致'
            WHEN f.Status='FAILED' THEN N'已回滚'
            ELSE N'请复核' END AS Comparison
FROM analytics.v_RestockFeedback f
LEFT JOIN dbo.PurchaseItem i ON i.PurchaseID=f.PurchaseID AND i.ProductID=f.ProductID
LEFT JOIN dbo.InventoryLog l ON l.PurchaseID=f.PurchaseID AND l.ProductID=f.ProductID AND l.ChangeType='PURCHASE_IN'
WHERE f.BusinessDate=@day ORDER BY f.AttemptID,f.ProductID;
