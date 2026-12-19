"""独立 SQL Server 验收。只在新建随机库里模拟中途失败，离开时清理。"""

import argparse
import json
import secrets
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from analytics.forecast import train_predict
from analytics.forecast.report import RESULTS, TESTS
from analytics.sales.build import export_files
from analytics.sales.export import bundle, require, rows
from analytics.sales.history import load
from tools.setup_database import administrative_connection, drop_owned_database, provision_database

STATE = """
SELECT h.RunID,h.Status,h.ErrorMessage,
   (SELECT COUNT(*) FROM analytics.prediction_result r WHERE r.RunID=h.RunID) AS ResultRows,
   (SELECT COUNT(*) FROM analytics.prediction_test t WHERE t.RunID=h.RunID) AS TestRows
FROM analytics.prediction_run h ORDER BY h.RunID"""


def verify(server, name):
    with closing(administrative_connection(server, name)) as db:
        db.timeout = 180
        load(db)
        bundle(db)
        before = db.execute("SELECT ProductID,Quantity FROM dbo.Inventory ORDER BY ProductID").fetchall()
        first = train_predict.run(server, name)
        # 用临时库中同一批次检查负数、恰为整数和库存充足。回滚后再比较重跑结果。
        db.execute("BEGIN TRANSACTION")
        try:
            db.execute(
                """UPDATE analytics.prediction_result
                   SET RawPrediction = CASE ProductID WHEN 1 THEN -0.3 WHEN 2 THEN 2.0 ELSE 2.01 END,
                       CurrentStock=CASE ProductID WHEN 3 THEN 99 ELSE 0 END, SafetyStock=0
                   WHERE RunID=? AND ProductID IN (1,2,3)""",
                first,
            )
            edges = rows(db, RESULTS, first)[:3]
            require(
                [(r["ForecastQty"], r["SuggestedQty"]) for r in edges] == [(0, 0), (2, 2), (3, 0)]
                and edges[0]["PredictedUnits"] == 0,
                "裁负、进位或库存充足时的补货规则不符",
            )
        finally:
            db.execute("ROLLBACK TRANSACTION")
        original = train_predict.write_results

        def interrupt(conn, run_id, predictions, tests):
            original(conn, run_id, predictions, tests)
            require(
                len(rows(conn, RESULTS, run_id)) == 6 and len(rows(conn, TESTS, run_id)) == 108,
                "注入前必须已写入全部数据",
            )
            raise RuntimeError("验收注入：写入完成，提交前中断")

        with patch.object(train_predict, "write_results", interrupt):
            try:
                train_predict.run(server, name)
            except RuntimeError as exc:
                if "验收注入" not in str(exc):
                    raise
            else:
                raise AssertionError("模拟失败未触发")
        second = train_predict.run(server, name)
        require(second > first, "运行编号没有递增")
        for sql in (RESULTS, TESTS):
            left = rows(db, sql, first)
            right = rows(db, sql, second)
            require([{**x, "RunID": second} for x in left] == right, "相同输入重跑得到不同结果")
        # 仅在即将清理的临时库内模拟快照被改动，确认脚本先验摘要再计算。
        db.execute("""UPDATE analytics.DailySales SET UnitsSold=UnitsSold+1
                      WHERE SaleDate='20260921' AND SKU='P0001'""")
        try:
            train_predict.run(server, name)
        except ValueError as exc:
            if "摘要" not in str(exc):
                raise
        else:
            raise AssertionError("未识别被修改的快照")
        state = rows(db, STATE)
        require(
            [(r["Status"], r["ResultRows"], r["TestRows"]) for r in state]
            == [("SUCCEEDED", 6, 108), ("FAILED", 0, 0), ("SUCCEEDED", 6, 108), ("FAILED", 0, 0)],
            "批次写回或回滚异常",
        )
        require(all(r["ErrorMessage"] for r in state if r["Status"] == "FAILED"), "未记录失败原因")
        require(
            before
            == db.execute("SELECT ProductID,Quantity FROM dbo.Inventory ORDER BY ProductID").fetchall(),
            "预测不得改变库存",
        )
        return {
            "status": "PASS",
            "database": "isolated",
            "repeat_equal": True,
            "inventory_unchanged": True,
            "runs": state,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    parser.add_argument("--output", type=Path, default=Path("output/week16/checks"))
    args = parser.parse_args()
    name = "CampusStoreDB_W7_Test_" + secrets.token_hex(6)
    provision_database(args.server, name)
    try:
        result = verify(args.server, name)
        content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        export_files(args.output, {"transaction_checks.json": content.encode()})
        print(content)
    finally:
        drop_owned_database(args.server, name)
        print("已清理本次验证库", name)


if __name__ == "__main__":
    main()
