"""按真实在售 SKU 构造可重复的校园订单，用第 12 周事务结算和入库。"""

import random
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path

from tools.setup_database import run_script

HERE = Path(__file__).resolve().parent
# 抽取权重、模拟末周期留存件数。刻意保留低于和高于安全库存的两种情形。
PROFILE = {
    "P0001": (23, 13),
    "P0002": (8, 18),
    "P0003": (29, 28),
    "P0004": (17, 9),
    "P0005": (14, 4),
    "P0006": (9, 1),
}


def generate(calendar, products, seed):
    """每张销售单有 1–3 种商品，同一单内不重复。补货只用来保证合成库存足够。"""
    rng = random.Random(seed)
    if {p.SKU for p in products} != set(PROFILE):
        raise ValueError("初始化商品与第 15 周预设场景不一致")
    stock = {p.ProductID: p.OpeningStock for p in products}
    docs, lines = [], []
    for pos in range(0, len(calendar), 7):
        week = calendar[pos : pos + 7]
        demand = Counter()
        for day in week:
            d = day.SaleDate
            low, high = (15, 23) if day.IsWorkday else (3, 7) if day.IsHoliday else (8, 13)
            count = 0 if d == date(2026, 10, 1) else rng.randint(low, high)
            states = ["COMPLETED"] * count
            if d.day % 5 == 0 or count == 0:
                states.append("CANCELLED")
            if d.day % 4 == 0 or count == 0:
                states.append("DRAFT")
            minutes = sorted(rng.sample(range(8 * 60, 22 * 60), len(states)))
            for n, (state, minute) in enumerate(zip(states, minutes), 1):
                doc = f"W15-S-{d:%Y%m%d}-{n:02}"
                stamp = datetime.combine(d, time.min) + timedelta(minutes=minute)
                docs.append((doc, stamp, state))
                choices = list(products)
                for _ in range(rng.choices((1, 2, 3), (54, 36, 10))[0]):
                    weights = [PROFILE[p.SKU][0] for p in choices]
                    p = rng.choices(choices, weights)[0]
                    choices.remove(p)
                    qty = rng.choices((1, 2, 3), (76, 20, 4))[0]
                    lines.append((doc, p.ProductID, qty))
                    if state == "COMPLETED":
                        demand[p.ProductID] += qty
        # 先安排每周首日到货，按计划成交量留出余量。合成进货量不作为预测特征。
        first = week[0].SaleDate
        purchase = f"W15-P-{first:%Y%m%d}"
        receipts = []
        for p in products:
            pid = p.ProductID
            reserve = PROFILE[p.SKU][1] if pos + len(week) == len(calendar) else p.MinQuantity
            qty = max(0, demand[pid] + reserve - stock[pid])
            if qty:
                receipts.append((purchase, pid, qty))
            stock[pid] += qty - demand[pid]
        if receipts:
            docs.append((purchase, datetime.combine(first, time(7)), "RECEIVED"))
            lines.extend(receipts)
    return docs, lines


def load(db):
    run_script(db, HERE / "calendar.sql")
    meta = db.execute("SELECT * FROM analytics.DatasetInfo").fetchone()
    calendar = db.execute(
        "SELECT * FROM analytics.SalesCalendar WHERE SaleDate<=? ORDER BY SaleDate", meta.LastDay
    ).fetchall()
    products = db.execute("""SELECT p.SKU, s.ProductID,s.MinQuantity,s.OpeningStock
        FROM analytics.ProductScope s JOIN dbo.Product p ON p.ProductID=s.ProductID ORDER BY p.SKU""").fetchall()
    docs, lines = generate(calendar, products, meta.Seed)
    db.execute("""CREATE TABLE #Docs(DocNo varchar(30) PRIMARY KEY, BusinessTime datetime2(0), DocStatus varchar(12));
        CREATE TABLE #Lines(DocNo varchar(30),ProductID bigint,Qty int CHECK (Qty>0),PRIMARY KEY(DocNo,ProductID));""")
    cursor = db.cursor()
    try:
        cursor.executemany("INSERT #Docs VALUES(?,?,?)", docs)
        cursor.executemany("INSERT #Lines VALUES(?,?,?)", lines)
    finally:
        cursor.close()
    print(f"已构造 {len(docs)} 张业务单，准备入库和结算。", flush=True)
    run_script(db, HERE / "load_history.sql")
    run_script(db, HERE / "feature_dataset.sql")
    run_script(db, HERE / "quality_checks.sql")
