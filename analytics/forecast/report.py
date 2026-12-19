"""按指定 RunID 从 SQL Server 读回数据，导出实际值、预测值和补货建议。"""

import math
from statistics import mean

from analytics.sales.build import export_files
from analytics.sales.export import csv_bytes, require, rows

RESULTS = """
    SELECT r.RunID,h.PredictionDate,r.ProductID,p.SKU,p.ProductName,r.RawPrediction,
           r.PredictedUnits,r.ForecastQty,r.CurrentStock,r.SafetyStock,r.SuggestedQty,
           r.Intercept,r.Slope,r.EvalIntercept,r.EvalSlope
    FROM analytics.prediction_result r
    JOIN analytics.prediction_run h ON h.RunID=r.RunID
    JOIN dbo.Product p ON p.ProductID=r.ProductID
    WHERE r.RunID=? ORDER BY r.ProductID"""
TESTS = """
    SELECT t.RunID,t.SaleDate,t.ProductID,p.SKU,t.ActualUnits,t.RawPrediction,t.PredictedUnits,t.Baseline
    FROM analytics.prediction_test t JOIN dbo.Product p ON p.ProductID=t.ProductID
    WHERE t.RunID=? ORDER BY t.SaleDate,t.ProductID"""


def metrics(tests):
    scores = []
    for sku in [*sorted({r["SKU"] for r in tests}), "ALL"]:
        subset = [r for r in tests if sku == "ALL" or r["SKU"] == sku]
        score = {"RunID": tests[0]["RunID"], "SKU": sku, "Samples": len(subset)}
        for field, prefix in (("PredictedUnits", ""), ("Baseline", "Baseline")):
            errors = [float(r[field]) - r["ActualUnits"] for r in subset]
            score[prefix + "MAE"] = round(mean(abs(e) for e in errors), 6)
            score[prefix + "RMSE"] = round(math.sqrt(mean(e * e for e in errors)), 6)
        scores.append(score)
    return scores


def export_run(db, run_id, output):
    runs = rows(
        db, "SELECT * FROM analytics.prediction_run WHERE RunID=? AND Status='SUCCEEDED'", run_id
    )
    results = rows(db, RESULTS, run_id)
    tests = rows(db, TESTS, run_id)
    require(len(runs) == 1 and len(results) == 6 and len(tests) == 108, "运行状态或结果数不完整")
    for r in results:
        require(
            r["PredictedUnits"] == max(0, r["RawPrediction"])
            and r["ForecastQty"] == math.ceil(r["PredictedUnits"])
            and r["SuggestedQty"] == max(0, r["ForecastQty"] + r["SafetyStock"] - r["CurrentStock"]),
            "补货数量核验失败",
        )
    scores = metrics(tests)
    tables = {
        "prediction_run": runs,
        "prediction_result": results,
        "test_predictions": tests,
        "metrics": scores,
    }
    export_files(output, {name + ".csv": csv_bytes(table) for name, table in tables.items()})
    print(f"运行 {run_id} 已核验，预测日 {runs[0]['PredictionDate']}，测试 MAE {scores[-1]['MAE']}")
    print(
        f"共 {len(results)} 种商品，建议补货 {sum(r['SuggestedQty'] for r in results)} 件。结果保存在 {output}"
    )
