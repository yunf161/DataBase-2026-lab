"""创建可回放的独立小卖部实验库，或在第 17 周库按预测业务日补货。"""

import argparse
import secrets
from contextlib import closing
from datetime import date
from pathlib import Path

from analytics.forecast.train_predict import run as predict
from analytics.sales.build import export_files
from analytics.sales.export import bundle, csv_bytes, require, rows
from analytics.sales.history import load
from tools.setup_database import (
    administrative_connection,
    drop_owned_database,
    provision_database,
    run_script,
)

DATABASE = "CampusStoreDB_W7_Week17"
SQL = Path(__file__).resolve().parents[2] / "database/transactions/forecast_restock.sql"
APPLY = """EXEC analytics.usp_ApplyForecastRestock @BusinessDate=?,@SupplierCode=?,
           @EmployeeNo=?,@FailAfterStock=?"""


def seed(server, name):
    """仅用于刚建好的随机副本，先重放 15、16 周。两次预测用于核对选取最新批次。"""
    with closing(administrative_connection(server, name)) as db:
        db.timeout = 180
        load(db)
        bundle(db)
    for _ in range(2):
        predict(server, name)
    with closing(administrative_connection(server, name)) as db:
        run_script(db, SQL)


def prepare(server):
    with closing(administrative_connection(server)) as db:
        require(
            db.execute("SELECT DB_ID(?)", DATABASE).fetchval() is None,
            f"{DATABASE} 已存在。无需重新建库，直接按业务日执行即可。",
        )
    name = "CampusStoreDB_W7_Test_" + secrets.token_hex(6)
    provision_database(server, name)
    published = False
    try:
        seed(server, name)
        with closing(administrative_connection(server)) as master:
            master.execute(f"ALTER DATABASE [{name}] MODIFY NAME = [{DATABASE}]")
            published = True
        print("已保留独立实验库", DATABASE)
    finally:
        if not published:
            drop_owned_database(server, name)


def apply(db, business_date, supplier="S001", employee="E002", *, fail=False):
    result = db.execute(APPLY, business_date, supplier, employee, fail).fetchone()
    return result.AttemptID, bool(result.Replayed)


def collect(db, attempt):
    feedback = rows(
        db,
        """SELECT * FROM analytics.v_RestockFeedback
      WHERE AttemptID=? AND RunStatus='SUCCEEDED' ORDER BY ProductID""",
        attempt,
    )
    require(len(feedback) == 6, "缺少部分商品反馈")
    receipts = rows(
        db,
        """SELECT a.AttemptID,a.RunID,o.PurchaseNo,o.ReceivedTime,o.Status,
          i.ProductID,p.SKU,i.Quantity,i.UnitCost,i.LineAmount,
          l.ChangeQuantity,l.BeforeQuantity,l.AfterQuantity
        FROM analytics.restock_attempt a JOIN dbo.PurchaseOrder o ON o.PurchaseID=a.PurchaseID
        JOIN dbo.PurchaseItem i ON i.PurchaseID=o.PurchaseID
        JOIN dbo.Product p ON p.ProductID=i.ProductID
        JOIN dbo.InventoryLog l ON l.PurchaseID=i.PurchaseID AND l.ProductID=i.ProductID
            AND l.ChangeType='PURCHASE_IN'
        WHERE a.AttemptID=? ORDER BY i.ProductID""",
        attempt,
    )
    require(len(receipts) == sum(r["SuggestedQty"] > 0 for r in feedback), "采购、流水行数异常")
    for r in feedback:
        require(
            r["ActualQty"] == r["SuggestedQty"] == r["StockAfter"] - r["StockBefore"],
            "补货反馈与库存变化不符",
        )
    by_product = {r["ProductID"]: r for r in feedback if r["SuggestedQty"] > 0}
    require({r["ProductID"] for r in receipts} == by_product.keys(), "流水商品与建议商品不符")
    for line in receipts:
        item = by_product[line["ProductID"]]
        require(
            (line["BeforeQuantity"], line["Quantity"], line["AfterQuantity"])
            == (item["StockBefore"], item["ActualQty"], item["StockAfter"]),
            "反馈与入库流水不一致",
        )
        require(
            line["Status"] == "RECEIVED"
            and line["Quantity"] == line["ChangeQuantity"]
            and line["BeforeQuantity"] + line["ChangeQuantity"] == line["AfterQuantity"],
            "入库流水异常",
        )
    return feedback, receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", action="store_true", help="首次重放第 15、16 周，生成独立数据库")
    action.add_argument(
        "--date", type=date.fromisoformat, help="按实验业务日期执行一次，例如 2026-12-20"
    )
    parser.add_argument("--supplier", default="S001")
    parser.add_argument("--employee", default="E002")
    parser.add_argument("--output", type=Path, default=Path("output/week17"))
    args = parser.parse_args()
    if args.prepare:
        prepare(args.server)
        return
    with closing(administrative_connection(args.server, DATABASE)) as db:
        attempt, replay = apply(db, args.date, args.supplier, args.employee)
        feedback, receipts = collect(db, attempt)
        source = rows(
            db,
            """SELECT RunID,Status,StartedAt,FinishedAt,ModelName,ModelVersion,
            FeatureSpec,DatasetVersion,DatasetSHA256,FirstDay,TrainEnd,LastDay,PredictionDate,DayIndex
            FROM analytics.prediction_run WHERE RunID=?""",
            feedback[0]["RunID"],
        )
    files = {"feedback.csv": csv_bytes(feedback), "prediction_run.csv": csv_bytes(source)}
    if receipts:
        files["receipts.csv"] = csv_bytes(receipts)
    export_files(args.output, files)
    print(
        "复用原入库结果" if replay else "补货事务已提交",
        f"批次 {feedback[0]['RunID']}，"
        f"{len(receipts)} 种商品，合计 {sum(r['ActualQty'] for r in feedback)} 件。",
    )
    print("核对记录", args.output)


if __name__ == "__main__":
    main()
