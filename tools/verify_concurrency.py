"""在随机数据库用两个业务连接和一个观察连接重放第十三周的 SSMS 实验。"""
import argparse
import json
import re
import secrets
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from datetime import datetime
from pathlib import Path

from app.config import ROOT
from tools.setup_database import administrative_connection, drop_owned_database, provision_database, resolve_driver
from tools.verify_database import checks, failures, run


SCRIPTS = ROOT / "tests/concurrency"
MARKER = re.compile(r"^-- STEP ([AB]\d+)\s*$", re.MULTILINE)
GO = re.compile(r"^\s*GO\s*$", re.IGNORECASE | re.MULTILINE)
REQUESTS = """
    SELECT r.session_id, r.blocking_session_id, r.wait_type, r.wait_time AS wait_ms,
           r.wait_resource, r.status, r.command, s.transaction_isolation_level AS isolation_level
    FROM sys.dm_exec_requests AS r JOIN sys.dm_exec_sessions AS s ON s.session_id=r.session_id
    WHERE r.database_id = DB_ID() AND r.session_id IN (?, ?)
    ORDER BY r.session_id;
"""
ISOLATION = """
    SELECT CASE transaction_isolation_level WHEN 0 THEN 'UNSPECIFIED' WHEN 1 THEN 'READ UNCOMMITTED'
                WHEN 2 THEN 'READ COMMITTED' WHEN 3 THEN 'REPEATABLE READ' WHEN 4 THEN 'SERIALIZABLE'
                WHEN 5 THEN 'SNAPSHOT' END AS isolation_level
    FROM sys.dm_exec_sessions WHERE session_id=@@SPID;
"""
LOCKS = """
    SELECT l.request_session_id AS session_id, l.resource_type, l.resource_description,
           l.resource_associated_entity_id AS entity_id,
           CASE WHEN l.resource_type='OBJECT'
                THEN OBJECT_NAME(TRY_CONVERT(int,l.resource_associated_entity_id),DB_ID())
                ELSE OBJECT_NAME(p.object_id,DB_ID()) END AS object_name,
           l.request_mode AS lock_mode, l.request_status AS lock_status,
           l.request_owner_type AS owner_type
    FROM sys.dm_tran_locks AS l
    LEFT JOIN sys.partitions AS p ON l.resource_type IN ('KEY','RID','PAGE','HOBT')
                                AND p.hobt_id = l.resource_associated_entity_id
    WHERE l.resource_database_id = DB_ID() AND l.request_session_id IN (?, ?)
    ORDER BY l.request_session_id, l.resource_type, l.resource_associated_entity_id,
             l.resource_description, l.request_mode;
"""


def now():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def records(cursor):
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def query(connection, statement, *parameters):
    with closing(connection.cursor()) as cursor:
        cursor.execute(statement, *parameters)
        return records(cursor)


def session_state(connection):
    # 读取 DMV 的语句本身也可能启动语句级事务，事务计数与状态需在无 FROM 的独立语句观察。
    state = query(connection, "SELECT @@TRANCOUNT AS open_transactions, XACT_STATE() AS xact_state;")[0]
    state.update(query(connection, ISOLATION)[0])
    return state


def read_step(filename, name):
    text = (SCRIPTS / filename).read_text(encoding="utf-8-sig")
    parts = MARKER.split(text)
    steps = dict(zip(parts[1::2], parts[2::2]))
    if len(steps) != len(parts[1::2]) or name not in steps:
        raise ValueError(f"{filename} 缺少或重复步骤 {name}")
    return steps[name]


def execute(connection, source):
    result_sets = []
    with closing(connection.cursor()) as cursor:
        for batch in GO.split(source):
            if not batch.strip():
                continue
            cursor.execute(batch)
            while True:
                if cursor.description:
                    result_sets.append(records(cursor))
                if not cursor.nextset():
                    break
    return result_sets


class Experiment:
    def __init__(self, connections, summary):
        self.conns = connections
        self.ids = {name: query(conn, "SELECT @@SPID AS id")[0]["id"] for name, conn in connections.items()}
        if len(set(self.ids.values())) != 3:
            raise RuntimeError("三个会话必须对应三个不同的 SQL Server 连接。")
        summary["session_ids"] = self.ids
        self.summary = summary
        self.events = []

    def start(self, name):
        self.events = []
        self.summary["experiments"][name] = self.events

    def script(self, filename, step=None, session="O"):
        if step:
            session = step[0]
            source = read_step(filename, step)
        else:
            source = (SCRIPTS / filename).read_text(encoding="utf-8-sig")
        event = {"file": filename, "step": step, "session": session, "spid": self.ids[session], "start": now()}
        self.events.append(event)
        try:
            event["result_sets"] = execute(self.conns[session], source)
            event["session_after_step"] = session_state(self.conns[session])
            return [row for result in event["result_sets"] for row in result]
        except Exception as caught:
            event["error"] = str(caught)
            raise
        finally:
            event["end"] = now()

    def step(self, scenario, name):
        return self.script(f"{scenario}_{name[0].lower()}.sql", name)

    def check(self, title, rows, expected):
        passed = any(all(row.get(key) == value for key, value in expected.items()) for row in rows)
        self.events.append({"check": title, "expected": expected, "passed": passed})
        if not passed:
            raise RuntimeError(f"{title}：预期 {expected}，实测 {rows}")

    def waiting(self, waiter, blocker, task):
        # 只在 SQL Server 已实际报告对应阻塞边后才允许下一步提交或制造反向申请。
        observer = self.conns["O"]
        ids = [self.ids["A"], self.ids["B"]]
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            requests = query(observer, REQUESTS, *ids)
            edge = next((r for r in requests if r["session_id"] == self.ids[waiter]
                         and r["blocking_session_id"] == self.ids[blocker]
                         and (r["wait_type"] or "").startswith("LCK_M_")), None)
            if edge:
                locks = query(observer, LOCKS, *ids)
                if any(r["session_id"] == self.ids[blocker] and r["lock_status"] == "GRANT" for r in locks):
                    self.events.append({"observed_at": now(), "observer_spid": self.ids["O"], "waiter": waiter,
                                        "blocker": blocker, "requests": requests, "locks": locks})
                    return
            if task.done():
                task.result()
                raise RuntimeError(f"{waiter} 提前结束，未观察到它等待 {blocker} 的锁。")
            time.sleep(0.1)
        raise RuntimeError(f"未在 12 秒内观察到 {waiter} 等待 {blocker} 的锁。")

    def assert_closed(self):
        for name in ("A", "B"):
            state = session_state(self.conns[name])
            self.check(f"{name} 会话无遗留事务", [state], {"open_transactions": 0, "xact_state": 0})
            execute(self.conns[name], "SET TRANSACTION ISOLATION LEVEL READ COMMITTED;")

    def baseline(self, name):
        self.start(name)
        self.script("01_reset.sql")
        self.state({"PQuantity": 10, "QQuantity": 8})

    def state(self, expected):
        rows = query(self.conns["O"], "SELECT * FROM dbo.Week13State")
        self.events.append({"state_at": now(), "rows": rows})
        self.check("观察连接读取已提交业务状态", rows, expected)

    def held_locks(self):
        locks = query(self.conns["O"], LOCKS, self.ids["A"], self.ids["B"])
        self.events.append({"observed_at": now(), "observer_spid": self.ids["O"], "locks": locks})
        if not any(r["session_id"] == self.ids["A"] and r["lock_status"] == "GRANT" for r in locks):
            raise RuntimeError("持锁阶段没有观察到会话 A 已授予的锁。")

    def blocked_pair(self, pool, scenario, blocked_step, release_step):
        """确认阻塞边存在，才允许另一会话继续；出错时先释放持锁者。"""
        waiter, blocker = blocked_step[0], release_step[0]
        task = pool.submit(self.step, scenario, blocked_step)
        try:
            self.waiting(waiter, blocker, task)
            releasing_rows = self.step(scenario, release_step)
            return task.result(timeout=40), releasing_rows
        finally:
            if not task.done():
                execute(self.conns[blocker], "IF @@TRANCOUNT > 0 ROLLBACK TRAN;")

    def deadlock(self, pool):
        first = pool.submit(self.step, "deadlock", "A2")
        try:
            self.waiting("A", "B", first)
        except Exception:
            execute(self.conns["B"], "IF @@TRANCOUNT > 0 ROLLBACK TRAN;")
            raise
        second = pool.submit(self.step, "deadlock", "B2")
        ids = [self.ids["A"], self.ids["B"]]
        while not first.done() and not second.done():
            requests = query(self.conns["O"], REQUESTS, *ids)
            edges = {(r["session_id"], r["blocking_session_id"]) for r in requests}
            if {(ids[0], ids[1]), (ids[1], ids[0])} <= edges:
                self.events.append({"observed_at": now(), "observer_spid": self.ids["O"],
                                    "cycle": requests, "locks": query(self.conns["O"], LOCKS, *ids)})
                break
            time.sleep(0.05)
        first.result(timeout=40)
        return second.result(timeout=40)


def verify_week12(connection, summary, output):
    text, result_sets, error = run(connection, ROOT / "tests/database/test_week12.sql")
    (output / "week12-regression.txt").write_text(text + "\n", encoding="utf-8")
    counts = checks(result_sets)
    summary["week12_regression"] = {"counts": counts, "failed_rows": failures(result_sets), "error": error}
    if error or failures(result_sets) or counts != {"items": 24, "passed": 24, "failed": 0}:
        raise RuntimeError(f"第十二周回归失败：{summary['week12_regression']}")


def run_scenarios(lab, pool):
    for delayed_step, expected_p, sale in [("A2", 13, "COMPLETED"), ("A3", 15, "DRAFT")]:
        lab.baseline("wait_commit" if delayed_step == "A2" else "wait_rollback")
        lab.check("订单在未提交事务中已扣 2 件", lab.step("wait", "A1"), {"Quantity": 8, "TranCount": 1})
        lab.blocked_pair(pool, "wait", "B1", delayed_step)
        lab.state({"PQuantity": expected_p, "QQuantity": 8, "SaleStatus": sale, "PurchaseStatus": "RECEIVED"})
        lab.assert_closed()

    lab.baseline("dirty_read")
    lab.check("A 在未提交事务中已入库", lab.step("dirty", "A1"), {"Quantity": 15, "TranCount": 1})
    lab.held_locks()
    lab.check("READ UNCOMMITTED 读到了未提交入库", lab.step("dirty", "B1"), {"Quantity": 15})
    lab.step("dirty", "A2")
    lab.check("入库回滚后已提交库存为 10", lab.step("dirty", "B3"), {"Quantity": 10})
    lab.state({"PQuantity": 10, "PurchaseStatus": "DRAFT"})
    lab.assert_closed()

    lab.baseline("read_committed")
    lab.check("A 在未提交事务中已入库", lab.step("dirty", "A1"), {"Quantity": 15, "TranCount": 1})
    if lab.summary["environment"]["read_committed_snapshot"]:
        lab.held_locks()
        committed = lab.step("dirty", "B2")
        lab.step("dirty", "A2")
    else:
        committed, _ = lab.blocked_pair(pool, "dirty", "B2", "A2")
    lab.check("READ COMMITTED 读取已提交库存", committed, {"Quantity": 10})
    lab.state({"PQuantity": 10, "PurchaseStatus": "DRAFT"})
    lab.assert_closed()

    lab.baseline("nonrepeatable_read")
    lab.check("READ COMMITTED 第一次读取", lab.step("repeat", "A1"), {"Quantity": 10})
    lab.step("repeat", "B1")
    lab.check("同一事务第二次读取不同", lab.step("repeat", "A3"), {"Quantity": 15})
    lab.state({"PQuantity": 15, "PurchaseStatus": "RECEIVED"})
    lab.assert_closed()

    lab.baseline("repeatable_read")
    lab.check("REPEATABLE READ 第一次读取", lab.step("repeat", "A2"), {"Quantity": 10})
    _, second = lab.blocked_pair(pool, "repeat", "B1", "A3")
    lab.check("REPEATABLE READ 第二次读取相同", second, {"Quantity": 10})
    lab.state({"PQuantity": 15, "PurchaseStatus": "RECEIVED"})
    lab.assert_closed()

    lab.baseline("deadlock")
    lab.step("deadlock", "A1")
    lab.step("deadlock", "B1")
    victim = lab.deadlock(pool)
    lab.check("B 收到死锁错误且 SQL Server 已回滚其事务", victim, {"ErrorNumber": 1205, "TranCount": 0})
    lab.state({"PQuantity": 8, "QQuantity": 7, "PairSaleStatus": "COMPLETED", "PairPurchaseStatus": "DRAFT",
               "PairPurchaseRemark": None, "PairSaleLogs": 2, "PairPurchaseLogs": 0})
    lab.assert_closed()

    lab.baseline("uniform_lock_order")
    lab.step("deadlock", "A3")
    lab.blocked_pair(pool, "deadlock", "B3", "A4")
    lab.step("deadlock", "B4")
    lab.state({"PQuantity": 13, "QQuantity": 10, "PairSaleStatus": "COMPLETED",
               "PairPurchaseStatus": "RECEIVED", "PairSaleLogs": 2, "PairPurchaseLogs": 2})
    lab.assert_closed()


def run_business(lab, pool):
    lab.start("business")
    lab.script("business_setup.sql")
    lab.check("第一张订单已扣库存、仍在外层事务中", lab.step("business", "A1"),
              {"StockBeforeCommit": 4, "OpenTransactions": 1})
    rejected, _ = lab.blocked_pair(pool, "business", "B1", "A2")
    lab.check("第二张订单因库存不足被拒绝，事务已回滚", rejected,
              {"ErrorNumber": 51305, "Verified": 1, "RemainingTransactions": 0})
    lab.script("business_verify.sql")
    lab.assert_closed()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=r".\SQLEXPRESS")
    parser.add_argument("--driver", help="SQL Server ODBC 驱动名称，默认选取已安装的最高版本")
    parser.add_argument("--output", type=Path, default=ROOT / "output/concurrency")
    args = parser.parse_args(argv)
    driver = resolve_driver(args.driver)
    database = "CampusStoreDB_W7_Test_" + secrets.token_hex(6)
    args.output.mkdir(parents=True, exist_ok=True)
    summary = {"started": now(), "server": args.server, "database": database, "driver": driver,
               "passed": False, "test_database_cleaned": False, "experiments": {}}
    owned = False
    try:
        provision_database(args.server, database, driver=driver)
        owned = True
        with ExitStack() as stack:
            connections = {}
            for name in ("A", "B", "O"):
                connection = administrative_connection(args.server, database, driver)
                stack.enter_context(closing(connection))
                connection.timeout = 35
                connections[name] = connection
            observer = connections["O"]
            summary["environment"] = query(observer, """
                SELECT CONVERT(nvarchar(100), SERVERPROPERTY('ProductVersion')) AS sql_server_version,
                       CONVERT(nvarchar(100), SERVERPROPERTY('Edition')) AS edition,
                       is_read_committed_snapshot_on AS read_committed_snapshot,
                       snapshot_isolation_state_desc AS snapshot_isolation
                FROM sys.databases WHERE database_id = DB_ID();
            """)[0]
            lab = Experiment(connections, summary)
            lab.start("setup")
            lab.script("00_setup.sql")
            with ThreadPoolExecutor(max_workers=2) as pool:
                run_scenarios(lab, pool)
                run_business(lab, pool)
            lab.start("cleanup")
            for name in ("A", "B", "O"):
                lab.script("99_cleanup.sql", session=name)
            observer.timeout = 300
            verify_week12(observer, summary, args.output)
        summary["passed"] = True
    except Exception as caught:
        summary["error"] = str(caught)
    finally:
        if owned:
            try:
                drop_owned_database(args.server, database, driver)
                summary["test_database_cleaned"] = True
            except Exception as caught:
                summary["cleanup_error"] = str(caught)
                summary["passed"] = False
        summary["finished"] = now()
        save(args.output / "summary.json", summary)
    print(json.dumps({key: summary[key] for key in ("database", "passed", "test_database_cleaned")}, ensure_ascii=False))
    if not summary["passed"]:
        print(summary.get("error") or summary.get("cleanup_error"), file=sys.stderr)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
