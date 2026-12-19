"""从导出的三类原始记录交叉核对第 17 周，不要求本机 SQL Server。"""

import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "coursework/phase4/results"


def read(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def test_restock_prediction_source():
    [source] = read("week17/prediction_run.csv")
    assert source["Status"] == "SUCCEEDED"
    assert (
        source["DatasetSHA256"] == hashlib.sha256((ROOT / "week15/dataset.csv").read_bytes()).hexdigest()
    )
    predicted = {r["ProductID"]: r for r in read("week16/prediction_result.csv")}
    feedback = read("week17/feedback.csv")
    assert len(feedback) == len(predicted) == 6
    assert {r["ProductID"] for r in feedback} == set(predicted)
    for item in feedback:
        p = predicted[item["ProductID"]]
        for key in ("RunID", "PredictionDate", "DatasetVersion"):
            assert source[key] == item[key]
        for key in (
            "SKU",
            "ProductName",
            "PredictionDate",
            "PredictedUnits",
            "ForecastQty",
            "SafetyStock",
            "SuggestedQty",
        ):
            assert item[key] == p[key]
        assert item["BusinessDate"] == item["PredictionDate"] == "2026-12-20"
        assert item["StockBefore"] == p["CurrentStock"]
        assert item["RunStatus"] == "SUCCEEDED" and item["Reason"]
        assert source["FinishedAt"] <= item["StartedAt"] <= item["FinishedAt"]


def test_feedback_matches_receipt_and_ledger():
    feedback = read("week17/feedback.csv")
    receipts = read("week17/receipts.csv")
    by_sku = {r["SKU"]: r for r in receipts}
    assert len(by_sku) == len(receipts) == 4
    assert sum(Decimal(r["LineAmount"]) for r in receipts) == Decimal("64.09")
    assert sum(int(r["Quantity"]) for r in receipts) == 28
    assert {r["PurchaseNo"] for r in receipts} == {"W17-20261220"}
    for row in feedback:
        actual = int(row["ActualQty"])
        assert int(row["StockAfter"]) - int(row["StockBefore"]) == actual == int(row["SuggestedQty"])
        if row["Status"] == "SKIPPED":
            assert actual == 0 and row["SKU"] not in by_sku
            continue
        r = by_sku[row["SKU"]]
        assert all(
            row[key] == r[key] for key in ("AttemptID", "RunID", "PurchaseNo", "ProductID", "Status")
        )
        assert r["Status"] == "RECEIVED" and r["ReceivedTime"]
        assert r["Quantity"] == r["ChangeQuantity"] == row["ActualQty"]
        assert Decimal(r["UnitCost"]) * actual == Decimal(r["LineAmount"])
        assert (r["BeforeQuantity"], r["AfterQuantity"]) == (row["StockBefore"], row["StockAfter"])


def test_rollback_and_concurrency_evidence():
    evidence = json.loads((ROOT / "week17/verification.json").read_text(encoding="utf8"))
    cases = evidence["failed_cases"]
    assert all(c["unchanged"] for c in cases.values())
    assert cases["after_stock"]["code"] == 51799 and cases["after_stock"]["failed_rows"] == 6
    assert evidence["newer_failed_run"] > evidence["newer_incomplete_run"] > evidence["used_run"]
    one, two = evidence["concurrent_requests"]
    assert one["attempt"] == two["attempt"] and one["replayed"] != two["replayed"]
    assert evidence["same_day_replayed"] and evidence["delta"]["PurchaseOrder"] == 1
    for row in read("week17/feedback.csv"):
        for label, key in (("before", "StockBefore"), ("after", "StockAfter")):
            assert evidence[label]["stock"][row["ProductID"]] == int(row[key])
