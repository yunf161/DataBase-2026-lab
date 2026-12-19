-- 第 16 周验收。只读查询，运行目标为第 15 周销量库。业务预测日期取历史末日的次日。
SET NOCOUNT ON;
SELECT h.RunID,h.Status,h.StartedAt,h.FinishedAt,h.PredictionDate,h.DatasetVersion,h.ErrorMessage,
       (SELECT COUNT(*) FROM analytics.prediction_result WHERE RunID=h.RunID) AS ResultRows,
       (SELECT COUNT(*) FROM analytics.prediction_test WHERE RunID=h.RunID) AS TestRows
FROM analytics.prediction_run AS h ORDER BY h.RunID DESC;

DECLARE @id bigint;
SELECT TOP (1) @id=h.RunID
FROM analytics.prediction_run AS h
JOIN analytics.DatasetInfo AS d ON d.DatasetVersion=h.DatasetVersion AND d.DatasetSHA256=h.DatasetSHA256
WHERE h.Status='SUCCEEDED' AND h.PredictionDate=DATEADD(day,1,d.LastDay)
  AND (SELECT COUNT(*) FROM analytics.prediction_result WHERE RunID=h.RunID)=6
  AND NOT EXISTS (SELECT ProductID FROM analytics.ProductScope EXCEPT
                  SELECT ProductID FROM analytics.prediction_result WHERE RunID=h.RunID)
ORDER BY h.FinishedAt DESC,h.RunID DESC;
IF @id IS NULL THROW 51963,N'未找到当前版本所有商品均完整的成功批次',1;

IF (SELECT COUNT(*) FROM analytics.prediction_test WHERE RunID=@id)<>108
   OR EXISTS (SELECT ProductID,SaleDate,UnitsSold FROM analytics.DailySales WHERE SplitName='test'
              EXCEPT SELECT ProductID,SaleDate,ActualUnits FROM analytics.prediction_test WHERE RunID=@id)
    THROW 51964,N'测试集与第 15 周记录不一致',1;
IF EXISTS (SELECT 1 FROM analytics.prediction_result
    WHERE RunID=@id AND (PredictedUnits<>IIF(RawPrediction<0,0,RawPrediction)
    OR ForecastQty<>CEILING(PredictedUnits)
    OR SuggestedQty<>IIF(ForecastQty+SafetyStock>CurrentStock,ForecastQty+SafetyStock-CurrentStock,0)))
    THROW 51965,N'补货量与库存快照不一致',1;

SELECT r.RunID,h.PredictionDate,p.SKU,p.ProductName,r.RawPrediction,r.PredictedUnits,
       r.ForecastQty,r.CurrentStock,r.SafetyStock,r.SuggestedQty
FROM analytics.prediction_result r JOIN analytics.prediction_run h ON h.RunID=r.RunID
JOIN dbo.Product p ON p.ProductID=r.ProductID WHERE r.RunID=@id ORDER BY p.SKU;

SELECT RunID,COUNT(*) AS Samples,AVG(ABS(PredictedUnits-ActualUnits)) AS MAE,
       SQRT(AVG(SQUARE(PredictedUnits-ActualUnits))) AS RMSE,AVG(ABS(Baseline-ActualUnits)) AS BaselineMAE
FROM analytics.prediction_test WHERE RunID=@id GROUP BY RunID;

SELECT RunID,SaleDate,ProductID,ActualUnits,RawPrediction,PredictedUnits,Baseline
FROM analytics.prediction_test WHERE RunID=@id ORDER BY SaleDate,ProductID;
