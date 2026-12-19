"""仅在新建的随机副本执行第 17 周故障与并发验收，结束后清理副本。"""

import argparse
import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from pathlib import Path
from threading import Barrier

import pyodbc

from analytics.forecast.train_predict import run as predict
from analytics.restock.run import apply, collect, seed
from analytics.sales.build import export_files
from analytics.sales.export import require
from tools.setup_database import administrative_connection, drop_owned_database, provision_database

DAY = date(2026, 12, 20)


def snapshot(db):
    return {
        "stock": {
            str(r.ProductID): r.Quantity
            for r in db.execute("SELECT ProductID,Quantity FROM dbo.Inventory ORDER BY ProductID")
        },
        "counts": {
            name: db.execute(f"SELECT COUNT(*) FROM dbo.{name}").fetchval()
            for name in ("PurchaseOrder", "PurchaseItem", "InventoryLog", "InventoryAudit")
        },
    }


def reject(db, code, day=DAY, **kwargs):
    before = snapshot(db)
    try:
        apply(db, day, **kwargs)
    except pyodbc.Error as exc:
        if f"({code})" not in str(exc):
            raise
    else:
        raise AssertionError(f"期望拒绝 {code}，却提交了")
    require(db.execute("SELECT @@TRANCOUNT").fetchval() == 0, "遗留未关闭事务")
    require(snapshot(db) == before, "失败后业务数据改变")
    error = db.execute("""SELECT TOP (1) AttemptID,RunID,ErrorNumber,ErrorMessage,Status,PurchaseID
        FROM analytics.restock_attempt ORDER BY AttemptID DESC""").fetchone()
    require(
        error.Status == "FAILED" and error.PurchaseID is None and error.ErrorNumber == code,
        "未保存对应失败信息",
    )
    n = db.execute(
        """SELECT COUNT(*) FROM analytics.restock_feedback
        WHERE AttemptID=? AND Status='FAILED' AND ActualQty=0 AND StockBefore=StockAfter""",
        error.AttemptID,
    ).fetchval()
    return dict(code=code, reason=error.ErrorMessage, run=error.RunID, failed_rows=n, unchanged=True)


def checks(server, name):
    with closing(administrative_connection(server, name)) as db:
        before = snapshot(db)
        failed = {
            "date": reject(db, 51974, date(2026, 12, 19)),
            "supplier": reject(db, 51976, supplier="INVALID"),
        }
        db.execute("""UPDATE analytics.prediction_run SET DatasetVersion='old' WHERE RunID IN (1,2)""")
        failed["version"] = reject(db, 51977)
        db.execute("""UPDATE analytics.prediction_run SET DatasetVersion=(SELECT DatasetVersion FROM analytics.DatasetInfo)
                WHERE RunID IN (1,2)""")
        db.execute(
            "UPDATE analytics.prediction_result SET CurrentStock=CurrentStock+1 WHERE RunID=2 AND ProductID=1"
        )
        failed["stale"] = reject(db, 51979)
        db.execute(
            "UPDATE analytics.prediction_result SET CurrentStock=CurrentStock-1 WHERE RunID=2 AND ProductID=1"
        )
        # 构造更新但不能使用的两组记录。若误按最大编号或只看状态选批，将无法得到第 2 批。
        db.execute("""INSERT analytics.prediction_run(Status,FinishedAt,ModelName,ModelVersion,FeatureSpec,
            DatasetVersion,DatasetSHA256,FirstDay,TrainEnd,LastDay,PredictionDate,DayIndex)
            SELECT 'SUCCEEDED',SYSDATETIME(),ModelName,ModelVersion,FeatureSpec,
            DatasetVersion,DatasetSHA256,FirstDay,TrainEnd,LastDay,PredictionDate,DayIndex
            FROM analytics.prediction_run WHERE RunID=2""")
        db.execute("""INSERT analytics.prediction_run(Status,FinishedAt,ErrorMessage,ModelName,ModelVersion,FeatureSpec,
            DatasetVersion,DatasetSHA256,FirstDay,TrainEnd,LastDay,PredictionDate,DayIndex)
            SELECT 'FAILED',SYSDATETIME(),N'验收用失败批次',ModelName,ModelVersion,FeatureSpec,
            DatasetVersion,DatasetSHA256,FirstDay,TrainEnd,LastDay,PredictionDate,DayIndex
            FROM analytics.prediction_run WHERE RunID=2""")
        failed["after_stock"] = reject(db, 51799, fail=True)
        require(
            failed["after_stock"]["failed_rows"] == 6 and failed["after_stock"]["run"] == 2,
            "回滚后缺少逐商品失败记录",
        )
        require(
            snapshot(db) == before
            and not db.execute(
                "SELECT COUNT(*) FROM analytics.restock_attempt WHERE Status='SUCCEEDED'"
            ).fetchval(),
            "失败留下业务写入",
        )
    barrier = Barrier(2)

    def request(_):
        with closing(administrative_connection(server, name)) as db:
            barrier.wait(timeout=30)
            return apply(db, DAY)

    with ThreadPoolExecutor(max_workers=2) as workers:
        pair = sorted(workers.map(request, range(2)))
    attempt = pair[0][0]
    require(pair == [(attempt, False), (attempt, True)], "双会话没有复用同一单据")
    with closing(administrative_connection(server, name)) as db:
        feedback, receipts = collect(db, attempt)
        after = snapshot(db)
        require(
            all(
                r["RunID"] == 2 and after["stock"][str(r["ProductID"])] == r["StockAfter"]
                for r in feedback
            ),
            "未按有效批次入库",
        )
        require(sum(r["ActualQty"] for r in feedback) == 28 and len(receipts) == 4, "意外入库量")
        delta = {k: v - before["counts"][k] for k, v in after["counts"].items()}
        require(
            delta == dict(PurchaseOrder=1, PurchaseItem=4, InventoryLog=4, InventoryAudit=4),
            "入库单、流水或审计有误",
        )
    later = predict(server, name)
    with closing(administrative_connection(server, name)) as db:
        replay = apply(db, DAY)
        require(replay == (attempt, True) and snapshot(db) == after, "新预测导致同日重复入库")
        require(
            db.execute(
                "SELECT COUNT(*) FROM analytics.restock_attempt WHERE Status='SUCCEEDED'"
            ).fetchval()
            == 1,
            "成功记录不唯一",
        )
    return {
        "database": "temporary",
        "date": DAY.isoformat(),
        "failed_cases": failed,
        "before": before,
        "after": after,
        "delta": delta,
        "newer_incomplete_run": 3,
        "newer_failed_run": 4,
        "used_run": feedback[0]["RunID"],
        "concurrent_requests": [{"attempt": a, "replayed": b} for a, b in pair],
        "subsequent_run": later,
        "same_day_replayed": replay[1],
        "received_units": sum(r["Quantity"] for r in receipts),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    parser.add_argument("--output", type=Path, default=Path("output/week17/checks"))
    args = parser.parse_args()
    name = "CampusStoreDB_W7_Test_" + secrets.token_hex(6)
    provision_database(args.server, name)
    try:
        seed(args.server, name)
        report = checks(args.server, name)
        export_files(
            args.output,
            {"verification.json": (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()},
        )
        print(
            "错日、无效供应商、过期版本、库存快照、故障回滚、选批、并发及同日重跑均通过", report["delta"]
        )
    finally:
        drop_owned_database(args.server, name)


if __name__ == "__main__":
    main()
