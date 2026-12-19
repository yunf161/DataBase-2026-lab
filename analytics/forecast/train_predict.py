"""从第 15 周实验库读取数据，按商品预测次日销量，并写回独立批次。"""

import argparse
import hashlib
from contextlib import closing
from datetime import timedelta
from pathlib import Path

import sklearn

from analytics.sales.build import DATABASE
from analytics.sales.export import csv_bytes, require, rows
from tools.setup_database import administrative_connection, run_script
from .model import day_index, forecast
from .report import export_run

HERE = Path(__file__).resolve().parent
FEATURE = "day_index_v1: holiday=0, weekend=1, workday=2"
HISTORY = """SELECT SaleDate,ProductID,SKU,ProductName,WeekdayNo,IsWeekend,IsHoliday,
             IsMakeupDay,IsWorkday,UnitsSold,SplitName
             FROM analytics.DailySales ORDER BY SaleDate,ProductID"""


def inputs(db, run_id):
    versions = rows(db, "SELECT * FROM analytics.DatasetInfo")
    require(len(versions) == 1, "需要一条第 15 周数据版本记录")
    meta = versions[0]
    start, split, end = meta["FirstDay"], meta["TrainEnd"], meta["LastDay"]
    target = end + timedelta(days=1)
    db.execute(
        """UPDATE analytics.prediction_run SET DatasetVersion=?,DatasetSHA256=?,
                  FirstDay=?,TrainEnd=?,LastDay=?,PredictionDate=? WHERE RunID=?""",
        meta["DatasetVersion"],
        meta["DatasetSHA256"],
        start,
        split,
        end,
        target,
        run_id,
    )
    require((split - start).days == 71 and (end - split).days == 18, "历史日期范围与 72/18 划分不符")
    scope = [r[0] for r in db.execute("SELECT ProductID FROM analytics.ProductScope ORDER BY ProductID")]
    require(len(scope) == 6, "应有六种在售商品")
    history = rows(db, HISTORY)
    grid = [(start + timedelta(days=i), p) for i in range(90) for p in scope]
    require([(r["SaleDate"], r["ProductID"]) for r in history] == grid, "日期或商品不完整")
    for r in history:
        require(all(v is not None for v in r.values()) and r["UnitsSold"] >= 0, "样本含空值或负销量")
        require(r["SplitName"] == ("train" if r["SaleDate"] <= split else "test"), "样本时间切分错误")
        day_index(r)
    # 第 15 周导出时 SplitName 仅用于切分，完整集的摘要不含此列。
    raw = csv_bytes([{k: v for k, v in r.items() if k != "SplitName"} for r in history])
    require(hashlib.sha256(raw).hexdigest() == meta["DatasetSHA256"], "销量快照与版本摘要不一致")
    next_days = rows(db, "SELECT * FROM analytics.SalesCalendar WHERE SaleDate=?", target)
    require(len(next_days) == 1, "缺少次日的已知日历")
    tomorrow = next_days[0]
    db.execute(
        "UPDATE analytics.prediction_run SET DayIndex=? WHERE RunID=?", day_index(tomorrow), run_id
    )
    return history, tomorrow


def write_results(db, run_id, predictions, tests):
    # 保存本次计算采用的库存和安全库存。只读库存，不入库。
    with closing(db.cursor()) as cursor:
        cursor.executemany(
            """
            INSERT analytics.prediction_result
                (RunID,ProductID,RawPrediction,Intercept,Slope,EvalIntercept,EvalSlope,CurrentStock,SafetyStock)
            SELECT ?, i.ProductID, ?, ?, ?, ?, ?, i.Quantity, i.MinQuantity
            FROM dbo.Inventory AS i WITH (HOLDLOCK)
            JOIN analytics.ProductScope AS s ON s.ProductID=i.ProductID
            WHERE i.ProductID=?""",
            [(run_id, *values, pid) for pid, *values in predictions],
        )
        cursor.executemany(
            """
            INSERT analytics.prediction_test(RunID,ProductID,SaleDate,ActualUnits,RawPrediction,Baseline)
            VALUES(?,?,?,?,?,?)""",
            [(run_id, *r) for r in tests],
        )
    db.execute(
        """DECLARE @id bigint=?;
        IF (SELECT COUNT(*) FROM analytics.prediction_result WHERE RunID=@id)<>6
           OR (SELECT COUNT(*) FROM analytics.prediction_test WHERE RunID=@id)<>108
           OR EXISTS (
               SELECT ProductID,SaleDate,UnitsSold FROM analytics.DailySales WHERE SplitName='test'
               EXCEPT SELECT ProductID,SaleDate,ActualUnits FROM analytics.prediction_test WHERE RunID=@id)
            THROW 51961,N'商品预测或测试记录不完整',1;
        UPDATE analytics.prediction_run SET Status='SUCCEEDED',FinishedAt=SYSDATETIME()
        WHERE RunID=@id AND Status='RUNNING';
        IF @@ROWCOUNT<>1 THROW 51962,N'运行状态不符',1;""",
        run_id,
    )


def run(server, database=DATABASE):
    # administrative_connection 使用 autocommit。先单独提交运行行，保证业务回滚后还能登记失败。
    with closing(administrative_connection(server, database)) as db:
        run_script(db, HERE / "prediction.sql")
        run_id = db.execute(
            """INSERT analytics.prediction_run(ModelName,ModelVersion,FeatureSpec)
            OUTPUT inserted.RunID VALUES('sklearn.linear_model.LinearRegression',?,?)""",
            sklearn.__version__,
            FEATURE,
        ).fetchval()
    try:
        with closing(administrative_connection(server, database)) as db:
            history, tomorrow = inputs(db, run_id)
            result, tests = forecast(history, tomorrow)
            db.execute("BEGIN TRANSACTION")
            try:
                write_results(db, run_id, result, tests)
                db.execute("COMMIT TRANSACTION")
            except BaseException:
                db.execute("IF XACT_STATE()<>0 ROLLBACK TRANSACTION")
                raise
    except BaseException as exc:
        with closing(administrative_connection(server, database)) as log:
            log.execute(
                """UPDATE analytics.prediction_run SET Status='FAILED',FinishedAt=SYSDATETIME(),
                ErrorMessage=? WHERE RunID=? AND Status='RUNNING'""",
                f"{type(exc).__name__} {exc}"[:1000],
                run_id,
            )
        raise
    return run_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    parser.add_argument("--output", type=Path, default=Path("output/week16"))
    args = parser.parse_args()
    run_id = run(args.server)
    with closing(administrative_connection(args.server, DATABASE)) as db:
        export_run(db, run_id, args.output / f"run-{run_id}")


if __name__ == "__main__":
    main()
