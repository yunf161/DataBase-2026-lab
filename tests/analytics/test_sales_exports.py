"""第 15 周离线验收，直接从提交的订单和明细重算销量。"""

import csv
import hashlib
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import mean


DATA = Path(__file__).resolve().parents[2] / "coursework/phase4/results/week15"
DAYS = [date(2026, 9, 21) + timedelta(days=i) for i in range(90)]
FIELDS = (
    "SaleDate ProductID SKU ProductName WeekdayNo IsWeekend IsHoliday IsMakeupDay IsWorkday UnitsSold"
).split()


def rows(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if name in {"dataset", "train", "test"}:
            assert reader.fieldnames == FIELDS
        return list(reader)


def test_daily_grid_and_chronological_split():
    products = rows("products")
    catalog = {int(p["ProductID"]): (p["SKU"], p["ProductName"]) for p in products}
    assert len(products) == len(catalog) == len({p["SKU"] for p in products}) == 6
    dataset = rows("dataset")
    expected = [(day.isoformat(), pid) for day in DAYS for pid in sorted(catalog)]
    assert [(r["SaleDate"], int(r["ProductID"])) for r in dataset] == expected
    for r in dataset:
        assert (r["SKU"], r["ProductName"]) == catalog[int(r["ProductID"])]
    boundary = 72 * len(catalog)
    assert rows("train") == dataset[:boundary]
    assert rows("test") == dataset[boundary:]


def test_calendar_and_daily_demand():
    daily = Counter()
    groups = {}
    for row in rows("dataset"):
        day = date.fromisoformat(row["SaleDate"])
        weekend = day.isoweekday() >= 6
        holiday = date(2026, 9, 25) <= day <= date(2026, 9, 27) or date(2026, 10, 1) <= day <= date(
            2026, 10, 7
        )
        makeup = day == date(2026, 10, 10)
        workday = makeup or not (weekend or holiday)
        flags = [day.isoweekday(), weekend, holiday, makeup, workday]
        assert [row[k] for k in FIELDS[4:9]] == [str(int(x)) for x in flags], day
        groups[day] = "work" if workday else "holiday" if holiday else "weekend"
        daily[day] += int(row["UnitsSold"])
    averages = {
        g: mean(daily[d] for d in DAYS if groups[d] == g) for g in ("work", "weekend", "holiday")
    }
    assert averages["work"] > averages["weekend"] > averages["holiday"], averages


def test_completed_items_zero_fill_and_stock_balance():
    orders = rows("orders")
    headers = {o["SaleNo"]: o for o in orders}
    assert len(headers) == len(orders)
    assert {o["Status"] for o in orders} == {"COMPLETED", "DRAFT", "CANCELLED"}
    sold = Counter()
    for item in rows("order_items"):
        order = headers[item["SaleNo"]]
        quantity = int(item["Quantity"])
        assert quantity > 0
        if order["Status"] == "COMPLETED":
            sold[order["SaleTime"][:10], item["ProductID"]] += quantity
    exported = {(r["SaleDate"], r["ProductID"]): int(r["UnitsSold"]) for r in rows("dataset")}
    assert sold.keys() <= exported.keys()
    assert 0 in exported.values()
    assert exported == {key: sold[key] for key in exported}
    receipts = Counter()
    for item in rows("receipts"):
        receipts[item["ProductID"]] += int(item["Quantity"])
    for p in rows("products"):
        units = sum(n for (_, pid), n in sold.items() if pid == p["ProductID"])
        opening, received, closing, minimum = (
            int(p[k]) for k in ("OpeningStock", "ReceivedQty", "ClosingStock", "MinQuantity")
        )
        assert min(opening, received, closing, minimum) >= 0
        assert receipts[p["ProductID"]] == received
        assert opening + received - units == closing, p["SKU"]


def test_versioned_bundle_and_forecast_calendar():
    quality = json.loads((DATA / "quality.json").read_text(encoding="utf-8"))
    assert quality["status"] == "PASS"
    assert quality["sha256"] == {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in DATA.glob("*.csv")
    }
    assert quality["sold_units"] == sum(int(r["UnitsSold"]) for r in rows("dataset"))
    assert quality["zero_sales_rows"] == sum(r["UnitsSold"] == "0" for r in rows("dataset"))
    calendar = rows("calendar")
    assert [r["SaleDate"] for r in calendar] == [d.isoformat() for d in DAYS] + ["2026-12-20"]
    assert "UnitsSold" not in calendar[-1]
