-- 第 16 周。应用仅在第 15 周生成的独立实验库或本次验证的临时库安装这些对象。
IF (DB_NAME() NOT IN (N'CampusStoreDB_W7_Week15',N'CampusStoreDB_W7_Week17') AND DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%')
   OR OBJECT_ID('analytics.DailySales','U') IS NULL
    THROW 51960,N'请先生成第 15 周的独立实验库',1;

IF OBJECT_ID('analytics.prediction_run','U') IS NULL
CREATE TABLE analytics.prediction_run (
    RunID bigint IDENTITY PRIMARY KEY,
    StartedAt datetime2(3) NOT NULL DEFAULT SYSDATETIME(),
    FinishedAt datetime2(3) NULL,
    Status varchar(12) NOT NULL DEFAULT 'RUNNING',
    ErrorMessage nvarchar(1000) NULL,
    ModelName varchar(64) NOT NULL,
    ModelVersion varchar(32) NOT NULL,
    FeatureSpec varchar(80) NOT NULL,
    DatasetVersion varchar(40) NULL,
    DatasetSHA256 char(64) NULL,
    FirstDay date NULL,
    TrainEnd date NULL,
    LastDay date NULL,
    PredictionDate date NULL,
    DayIndex tinyint NULL CHECK(DayIndex<=2),
    CONSTRAINT CK_Forecast_State CHECK (
        (Status='RUNNING' AND FinishedAt IS NULL AND ErrorMessage IS NULL)
        OR (Status='FAILED' AND FinishedAt IS NOT NULL AND ErrorMessage IS NOT NULL)
        OR (Status='SUCCEEDED' AND FinishedAt IS NOT NULL AND ErrorMessage IS NULL
            AND DatasetVersion IS NOT NULL AND DatasetSHA256 IS NOT NULL AND DayIndex IS NOT NULL
            AND FirstDay IS NOT NULL AND TrainEnd IS NOT NULL AND LastDay IS NOT NULL
            AND PredictionDate IS NOT NULL AND PredictionDate=DATEADD(day,1,LastDay)
            AND FirstDay<=TrainEnd AND TrainEnd<LastDay))
);
IF OBJECT_ID('analytics.prediction_result','U') IS NULL
CREATE TABLE analytics.prediction_result (
    RunID bigint NOT NULL REFERENCES analytics.prediction_run(RunID),
    ProductID bigint NOT NULL REFERENCES dbo.Product(ProductID),
    RawPrediction decimal(19,8) NOT NULL,
    PredictedUnits AS IIF(RawPrediction<0,CONVERT(decimal(19,8),0),RawPrediction) PERSISTED,
    ForecastQty AS CONVERT(int,IIF(RawPrediction<0,0,CEILING(RawPrediction))) PERSISTED,
    CurrentStock int NOT NULL CHECK (CurrentStock>=0),
    SafetyStock int NOT NULL CHECK (SafetyStock>=0),
    SuggestedQty AS CONVERT(int,IIF(CurrentStock>=SafetyStock+CEILING(IIF(RawPrediction<0,0,RawPrediction)),
        0, SafetyStock+CEILING(IIF(RawPrediction<0,0,RawPrediction))-CurrentStock)) PERSISTED,
    Intercept decimal(19,8) NOT NULL,
    Slope decimal(19,8) NOT NULL,
    EvalIntercept decimal(19,8) NOT NULL,
    EvalSlope decimal(19,8) NOT NULL,
    PRIMARY KEY (RunID,ProductID)
);
IF OBJECT_ID('analytics.prediction_test','U') IS NULL
CREATE TABLE analytics.prediction_test (
    RunID bigint NOT NULL, ProductID bigint NOT NULL, SaleDate date NOT NULL,
    ActualUnits bigint NOT NULL CHECK (ActualUnits>=0),
    RawPrediction decimal(19,8) NOT NULL,
    PredictedUnits AS IIF(RawPrediction<0,CONVERT(decimal(19,8),0),RawPrediction) PERSISTED,
    Baseline decimal(19,8) NOT NULL CHECK(Baseline>=0),
    PRIMARY KEY(RunID,ProductID,SaleDate),
    FOREIGN KEY(RunID,ProductID) REFERENCES analytics.prediction_result(RunID,ProductID)
);
