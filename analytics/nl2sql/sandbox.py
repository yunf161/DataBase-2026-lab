"""在随机的 v2.0 测试副本内重放固定样例。任何模型查询都在受限账号上运行。"""
import hashlib
import json
import re
import secrets
from contextlib import closing, contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

from tools.setup_database import administrative_connection, drop_owned_database, provision_database, run_script

HERE = Path(__file__).resolve().parent
AS_OF = "2026-12-19"
COLUMNS = {
    "dbo.Category": "CategoryID,CategoryName,Status",
    "dbo.Product": "ProductID,SKU,ProductName,CategoryID,SalePrice,Status",
    "dbo.Inventory": "ProductID,Quantity,MinQuantity",
    "dbo.Supplier": "SupplierID,SupplierName",
    "dbo.PurchaseOrder": "PurchaseID,SupplierID,Status",
    "dbo.PurchaseItem": "PurchaseItemID,PurchaseID,ProductID,Quantity",
    "dbo.SaleOrder": "SaleID,SaleNo,SaleTime,Status,TotalAmount,DiscountAmount,PayableAmount,DiscountRate",
    "dbo.SaleItem": "SaleItemID,SaleID,ProductID,Quantity,UnitPrice,LineAmount",
    "app.SaleOwner": "SaleID,UserID",
    "app.AppUser": "UserID,RoleName",
}

# 初筛仅作为辅助。隔离库、逐题审核和数据库授权共同限制查询。
FORBIDDEN = re.compile(
    r"\b(?:INSERT|DELETE|UPDATE|MERGE|TRUNCATE|INTO|DROP|ALTER|CREATE|USE|BACKUP|RESTORE|"
    r"EXEC(?:UTE)?|REVERT|IMPERSONATE|DENY|GRANT|REVOKE|OPENROWSET|OPENQUERY|OPENDATASOURCE|"
    r"BULK|WAITFOR|DBCC|SET|DECLARE|TRAN(?:SACTION)?|ROLLBACK|COMMIT|SHUTDOWN|KILL|"
    r"SYS|INFORMATION_SCHEMA|MASTER|TEMPDB|MSDB|MODEL|XP_\w*|SP_\w*|NEXT\s+VALUE|"
    r"FOR\s+(?:XML|JSON)|EXTERNAL|ASSEMBLY|OPTION|GO)\b|@@|#|::", re.I)
# 字符串与注释一起匹配，不能让字符串内的注释符吞掉后续操作。
LEXEME = re.compile(r"'(?:''|[^'])*'|--[^\r\n]*|/\*.*?\*/", re.S)


def check_select(sql):
    def redact(match):
        part = match.group()
        if part.startswith("/*") and "/*" in part[2:]:
            raise ValueError("不接受嵌套注释")
        return "''" if part.startswith("'") else " "

    tokens = LEXEME.sub(redact, sql).strip()
    tokens = tokens.removeprefix(";").strip().removesuffix(";").strip()
    # 递归日历可显式使用不超过默认上限的正整数。只剥离筛查副本的单一末尾提示。
    tokens = re.sub(r"\bOPTION\s*\(\s*MAXRECURSION\s+(?:[1-9]\d?|100)\s*\)\s*$", "", tokens, flags=re.I)
    if (not re.match(r"^(?:SELECT|WITH)\b", tokens, re.I)
            or ";" in tokens or FORBIDDEN.search(tokens)
            or any(mark in tokens for mark in ("/*", "*/", "://", "\\", "@", '"'))
            or "'" in tokens.replace("''", "")):
        raise ValueError("仅允许一条本库只读 SELECT 或 CTE，已拒绝运行")


def value(v):
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, date):
        return v.isoformat()
    return v


def query(connection, sql):
    check_select(sql)
    with closing(connection.cursor()) as cursor:
        cursor.execute(sql)
        if cursor.description is None:
            raise ValueError("没有返回查询结果")
        columns = [c[0] for c in cursor.description]
        rows = [[value(x) for x in row] for row in cursor.fetchmany(201)]
        if len(rows) > 200 or cursor.nextset():
            raise ValueError("超过 200 行或含多个结果集")
    return {"columns": columns, "rows": rows}


@contextmanager
def reader(server, name):
    with closing(administrative_connection(server, name)) as connection:
        connection.timeout = 8
        connection.execute("SET LOCK_TIMEOUT 3000; SET ROWCOUNT 201; SET TEXTSIZE 8192; "
                           "EXECUTE AS USER = 'Week14Reader' WITH NO REVERT;")
        if connection.execute("SELECT USER_NAME()").fetchval() != "Week14Reader":
            raise RuntimeError("实验查询身份异常")
        yield connection


def fingerprint(server, name):
    with reader(server, name) as db:
        tables = {t: query(db, f"SELECT {cols} FROM {t} ORDER BY 1") for t, cols in COLUMNS.items()}
        tables["membership"] = query(db, "SELECT SaleID, dbo.fn_IsMemberOrder(SaleID) FROM dbo.SaleOrder ORDER BY SaleID")
    content = json.dumps(tables, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(content).hexdigest(), {t: len(v["rows"]) for t, v in tables.items() if t in COLUMNS}


@contextmanager
def database(server):
    name = "CampusStoreDB_W7_Test_" + secrets.token_hex(6)
    provision_database(server, name)
    try:
        with closing(administrative_connection(server, name)) as admin:
            run_script(admin, HERE / "fixture.sql")
            version = admin.execute("SELECT CONVERT(varchar(40), SERVERPROPERTY('ProductVersion'))").fetchval()
            admin.execute("CREATE USER Week14Reader WITHOUT LOGIN")
            for table, columns in COLUMNS.items():
                admin.execute(f"GRANT SELECT ON OBJECT::{table} ({columns}) TO Week14Reader")
            admin.execute("GRANT EXECUTE ON OBJECT::dbo.fn_IsMemberOrder TO Week14Reader")
        digest, counts = fingerprint(server, name)
        yield name, {"dataset_sha256": digest, "table_counts": counts, "server_version": version, "as_of": AS_OF}
    finally:
        drop_owned_database(server, name)
        print("已清理隔离实验库 " + name, flush=True)
