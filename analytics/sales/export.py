"""从已结算的独立小卖部库导出源表、时间切分和可复核的质量记录。"""

import csv
import hashlib
import io
import json
from collections import Counter
from datetime import timedelta


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(db, sql, *args):
    cursor = db.execute(sql, *args)
    fields = [c[0] for c in cursor.description]
    return [dict(zip(fields, row)) for row in cursor.fetchall()]


def csv_bytes(records):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    for row in records:
        writer.writerow({k: int(v) if isinstance(v, bool) else v for k, v in row.items()})
    return stream.getvalue().encode("utf-8-sig")


def collect(db):
    tables = {
        "orders": rows(
            db,
            """
            SELECT SaleNo,SaleTime,Status,TotalAmount,DiscountAmount,PayableAmount
            FROM dbo.SaleOrder CROSS JOIN analytics.DatasetInfo
            WHERE SaleTime>=FirstDay AND SaleTime<DATEADD(day,1,LastDay)
            ORDER BY SaleTime,SaleNo""",
        ),
        "order_items": rows(
            db,
            """
            SELECT o.SaleNo,i.ProductID,i.Quantity,i.UnitPrice,i.LineAmount
            FROM dbo.SaleOrder o JOIN dbo.SaleItem i ON i.SaleID=o.SaleID
            CROSS JOIN analytics.DatasetInfo
            WHERE o.SaleTime>=FirstDay AND o.SaleTime<DATEADD(day,1,LastDay)
            ORDER BY o.SaleTime,o.SaleNo,i.ProductID""",
        ),
        "receipts": rows(
            db,
            """
            SELECT o.PurchaseNo,o.ReceivedTime,i.ProductID,i.Quantity,i.UnitCost
            FROM dbo.PurchaseOrder o JOIN dbo.PurchaseItem i ON i.PurchaseID=o.PurchaseID
            CROSS JOIN analytics.DatasetInfo
            WHERE o.Status='RECEIVED' AND o.ReceivedTime>=FirstDay AND o.ReceivedTime<DATEADD(day,1,LastDay)
            ORDER BY o.ReceivedTime,o.PurchaseNo,i.ProductID""",
        ),
        "products": rows(
            db,
            """
            SELECT p.ProductID,p.SKU,p.ProductName,p.Unit,s.OpeningStock,
                   COALESCE(r.ReceivedQty,0) AS ReceivedQty,i.Quantity AS ClosingStock,s.MinQuantity
            FROM analytics.ProductScope s
            JOIN dbo.Product p ON p.ProductID=s.ProductID JOIN dbo.Inventory i ON i.ProductID=s.ProductID
            LEFT JOIN (SELECT l.ProductID,SUM(l.Quantity) AS ReceivedQty FROM dbo.PurchaseItem l
                       JOIN dbo.PurchaseOrder d ON l.PurchaseID=d.PurchaseID CROSS JOIN analytics.DatasetInfo
                       WHERE d.Status='RECEIVED' AND d.ReceivedTime>=FirstDay
                         AND d.ReceivedTime<DATEADD(day,1,LastDay) GROUP BY l.ProductID) r
                ON r.ProductID=s.ProductID ORDER BY p.ProductID""",
        ),
        "calendar": rows(db, "SELECT * FROM analytics.SalesCalendar ORDER BY SaleDate"),
    }
    daily = rows(db, "SELECT * FROM analytics.DailySales ORDER BY SaleDate,ProductID")
    parts = [row.pop("SplitName") for row in daily]
    tables["dataset"] = daily
    for name in ("train", "test"):
        tables[name] = [r for r, part in zip(daily, parts) if part == name]
    return tables


def validate(db, meta, data):
    products, daily = data["products"], data["dataset"]
    ids = [p["ProductID"] for p in products]
    dates = [meta.FirstDay + timedelta(days=n) for n in range(90)]
    require(len(set(ids)) == 6 and dates[-1] == meta.LastDay, "商品范围或日期不正确")
    require(
        [(r["SaleDate"], r["ProductID"]) for r in daily] == [(d, pid) for d in dates for pid in ids],
        "商品和日期组合重复、缺失或顺序错误",
    )
    require(all(v is not None for row in daily for v in row.values()), "训练字段有空值")
    require(
        data["train"] + data["test"] == daily
        and len(data["train"]) == 72 * len(ids)
        and data["train"][-1]["SaleDate"] == meta.TrainEnd < data["test"][0]["SaleDate"],
        "时间切分错误",
    )
    require(
        [r["SaleDate"] for r in data["calendar"]] == dates + [meta.LastDay + timedelta(days=1)],
        "日历缺失或次日特征缺失",
    )
    headers = {o["SaleNo"]: o for o in data["orders"]}
    counts = Counter(o["Status"] for o in headers.values())
    require(set(counts) == {"COMPLETED", "DRAFT", "CANCELLED"}, "缺少订单状态反例")
    by_day, excluded, by_product, inbound = Counter(), Counter(), Counter(), Counter()
    for item in data["order_items"]:
        order = headers[item["SaleNo"]]
        pid, qty = item["ProductID"], item["Quantity"]
        require(pid in ids and qty > 0, "无效商品或数量")
        if order["Status"] == "COMPLETED":
            by_day[order["SaleTime"].date(), pid] += qty
            by_product[pid] += qty
        else:
            excluded[order["Status"]] += qty
    for line in data["receipts"]:
        inbound[line["ProductID"]] += line["Quantity"]
    for row in daily:
        require(row["UnitsSold"] == by_day[row["SaleDate"], row["ProductID"]], "单日销量与明细不一致")
    totals = dict(
        db.execute(
            "SELECT ProductID,SoldQuantity FROM dbo.fn_SalesSummary(?,?)", meta.FirstDay, meta.LastDay
        ).fetchall()
    )
    require(totals == by_product, "与第 10 周销售统计函数不一致")
    for p in products:
        pid = p["ProductID"]
        require(
            p["ReceivedQty"] == inbound[pid]
            and p["OpeningStock"] + inbound[pid] - totals[pid] == p["ClosingStock"],
            p["SKU"] + "库存不平",
        )
    groups = {"workday": [], "weekend": [], "holiday": []}
    for d in data["calendar"][:-1]:
        kind = "holiday" if d["IsHoliday"] else "workday" if d["IsWorkday"] else "weekend"
        groups[kind].append(sum(by_day[d["SaleDate"], pid] for pid in ids))
    averages = {
        key: {"days": len(v), "units": sum(v), "units_per_day": round(sum(v) / len(v), 2)}
        for key, v in groups.items()
    }
    means = [v["units_per_day"] for v in averages.values()]
    require(means[0] > means[1] > means[2] and 0 in groups["holiday"], "校园合成客流未体现预设日型差异")
    return {
        "status": "PASS",
        "version": meta.DatasetVersion,
        "seed": meta.Seed,
        "first_day": meta.FirstDay,
        "train_end": meta.TrainEnd,
        "last_day": meta.LastDay,
        "days": len(dates),
        "products": len(products),
        "rows": {k: len(v) for k, v in data.items()},
        "orders": dict(counts),
        "excluded_units": dict(excluded),
        "sold_units": sum(totals.values()),
        "zero_sales_rows": sum(r["UnitsSold"] == 0 for r in daily),
        "units_by_sku": {p["SKU"]: totals[p["ProductID"]] for p in products},
        "daily_store_sales": averages,
        "checks": [
            "unique_complete_grid",
            "no_null_features",
            "ordered_split",
            "calendar_plus_one_day",
            "completed_item_recount",
            "fn_SalesSummary",
            "inventory_balance",
            "day_type_means",
        ],
    }


def bundle(db):
    meta = db.execute("SELECT * FROM analytics.DatasetInfo").fetchone()
    data = collect(db)
    report = validate(db, meta, data)
    files = {k + ".csv": csv_bytes(v) for k, v in data.items()}
    hashes = report["sha256"] = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    db.execute(
        "UPDATE analytics.DatasetInfo SET DatasetSHA256=? WHERE DatasetVersion=?",
        hashes["dataset.csv"],
        meta.DatasetVersion,
    )
    files["quality.json"] = (
        json.dumps(report, ensure_ascii=False, default=str, indent=2) + "\n"
    ).encode()
    return files
