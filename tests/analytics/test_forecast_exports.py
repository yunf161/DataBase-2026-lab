"""从第 15 周已提交的 CSV 独立复算第 16 周的测试预测和次日补货建议。"""

import csv
from collections import defaultdict
from datetime import date, timedelta
from math import ceil
from pathlib import Path
from statistics import linear_regression


RESULTS = Path(__file__).resolve().parents[2] / "coursework/phase4/results"


def rows(week, name):
    with (RESULTS / f"week{week}" / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def day_type(row):
    if row["IsHoliday"] == "1":
        return 0
    return 2 if row["IsWorkday"] == "1" else 1


def fit_by_product(history, days):
    groups = defaultdict(list)
    for row in history:
        groups[row["ProductID"]].append(row)
    models = {}
    for pid, samples in groups.items():
        assert len(samples) == len({s["SaleDate"] for s in samples}) == days
        x = [day_type(s) for s in samples]
        y = [int(s["UnitsSold"]) for s in samples]
        models[pid] = linear_regression(x, y)
    return models


def check_prediction(row, model, target):
    expected = model.intercept + model.slope * day_type(target)
    assert abs(float(row["RawPrediction"]) - expected) <= 1e-6
    predicted = float(row["PredictedUnits"])
    assert predicted >= 0 and abs(predicted - max(0, expected)) <= 1e-6
    return predicted


def test_test_period_uses_only_first_72_days():
    train = rows(15, "train")
    models = fit_by_product(train, 72)
    expected = {(r["SaleDate"], r["ProductID"]): r for r in rows(15, "test")}
    predictions = rows(16, "test_predictions")
    assert max(r["SaleDate"] for r in train) < min(day for day, _ in expected)
    assert len(predictions) == len(expected) == 108
    for row in predictions:
        pid = row["ProductID"]
        target = expected.pop((row["SaleDate"], pid))
        assert int(row["ActualUnits"]) == int(target["UnitsSold"])
        check_prediction(row, models[pid], target)
    assert not expected


def test_next_day_uses_all_90_days_and_current_stock():
    history = rows(15, "dataset")
    models = fit_by_product(history, 90)
    tomorrow = date.fromisoformat(max(r["SaleDate"] for r in history)) + timedelta(days=1)
    [target] = [r for r in rows(15, "calendar") if r["SaleDate"] == tomorrow.isoformat()]
    products = {r["ProductID"]: r for r in rows(15, "products")}
    results = rows(16, "prediction_result")
    assert len(results) == len(products) == len(models) == 6
    run_ids = {r["RunID"] for r in results}
    assert len(run_ids) == 1 and "" not in run_ids
    assert run_ids == {r["RunID"] for r in rows(16, "test_predictions")}
    suggestions = []
    for row in results:
        assert row["PredictionDate"] == tomorrow.isoformat()
        pid = row["ProductID"]
        product = products.pop(pid)
        qty = ceil(check_prediction(row, models[pid], target))
        assert int(row["ForecastQty"]) == qty
        stock, safety = int(product["ClosingStock"]), int(product["MinQuantity"])
        assert (int(row["CurrentStock"]), int(row["SafetyStock"])) == (stock, safety)
        suggested = int(row["SuggestedQty"])
        assert suggested == max(0, qty + safety - stock)
        suggestions.append(suggested)
    assert min(suggestions) == 0 < max(suggestions)
