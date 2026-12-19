"""单独验证 Q03 的截止日期，保留原来两套结果并且不再次请求模型。"""
import argparse
from contextlib import closing
from pathlib import Path

from .trial import ADVANCED, DEFAULT
from ..experiment import approved_items, matches, now, require, responses
from ..generate_sql import digest, encode, load, save
from ..sandbox import database, fingerprint, query, reader
from tools.setup_database import administrative_connection

# 在主测完成后单独追加反例，只比较题目限定的 12 月 19 日截止时刻。
AFTER_CUTOFF = """
SET XACT_ABORT ON;
BEGIN TRAN;
INSERT dbo.SaleOrder (SaleNo,EmployeeID,SaleTime,PaymentMethod)
    SELECT 'SO-DATE-CHECK',EmployeeID,'2026-12-20T00:00:00','WECHAT'
    FROM dbo.Employee WHERE EmployeeNo='E003';
DECLARE @id bigint=SCOPE_IDENTITY();
INSERT dbo.SaleItem(SaleID,ProductID,Quantity,UnitPrice)
    SELECT @id,ProductID,1,SalePrice FROM dbo.Product WHERE SKU='P0003';
INSERT app.SaleOwner(SaleID,UserID,CreatedAt,SubmittedAt)
    SELECT @id,UserID,'2026-12-20T00:00:00','2026-12-20T00:00:00'
    FROM app.AppUser WHERE Username='customer2';
EXEC dbo.usp_CompleteOrder @SaleID=@id, @Quiet=1;
UPDATE dbo.SaleOrder SET SaleTime='2026-12-20T00:00:00' WHERE SaleID=@id;
COMMIT;
"""


def probe(run, server):
    folder = run / "round1"
    original = approved_items(folder, responses(run, 1))["Q03"]
    require(original["decision"] == "approve", "Q03 没有获得执行确认")
    manifest = load(run / "manifest.json")
    reference = (ADVANCED / "reference/Q03.sql").read_bytes()
    require(digest(reference) == manifest["reference_sql_sha256"]["Q03"], "参考查询已变更")
    with database(server) as (name, info):
        require(info == manifest["datasets"]["base"], "基础快照已变更")
        with closing(administrative_connection(server, name)) as db:
            db.execute(AFTER_CUTOFF)
        sha, counts = fingerprint(server, name)
        with reader(server, name) as db:
            expected = query(db, reference.decode("utf-8-sig"))
        with reader(server, name) as db:
            actual = query(db, original["sql"])
    require(expected == load(run / "reference.json")["base"]["Q03"], "新增订单不应改变截止日答案")
    result = {"id": "Q03", "evaluated_at": now(), "dataset_sha256": sha, "table_counts": counts,
              "raw_sha256": original["sha256"], "reference": expected, "actual": actual,
              "correct": matches(expected, actual, True)}
    save(folder / "cutoff.json", encode(result))
    print(expected, actual, result["correct"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-dir", type=Path, default=DEFAULT)
    p.add_argument("--server", default=r".\SQLEXPRESS")
    args = p.parse_args()
    probe(args.run_dir, args.server)
