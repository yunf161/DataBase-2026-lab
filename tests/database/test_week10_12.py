"""第十至十二周的 SQL 验证脚本：在独立的随机测试库上运行 tools.verify_database，要求全部检查项通过。"""
import json
from contextlib import closing
from datetime import date
from decimal import Decimal

import pytest

from tools import verify_database
from tools.setup_database import administrative_connection
from tools.verify_database import main


def test_week10_to_12_sql_verification_scripts_all_pass(settings, tmp_path):
    code = main(["--server", settings["DB_SERVER"], "--output", str(tmp_path)])
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    problems = [(s["name"], s["error"], s["failed_rows"]) for s in summary["scripts"] if s["error"] or s["failed_rows"]]
    assert code == 0 and summary["passed"], problems
    assert [s["name"] for s in summary["scripts"]] == [
        "test_week10", "test_week11", "window_query", "recursive_query", "test_week12"]
    assert all(s["checks"] and s["checks"]["failed"] == 0 for s in summary["scripts"] if s["name"] != "window_query")
    assert summary["test_database_cleaned"] is True


@pytest.mark.parametrize("has_sales", [True, False], ids=["completed-sales", "empty-day"])
def test_sales_statistics_returns_summary_and_product_details(settings, has_sales):
    with closing(administrative_connection(settings["DB_SERVER"], settings["DB_DATABASE"])) as connection:
        if has_sales:
            day = connection.execute("""
                SELECT CONVERT(date, SaleTime) FROM dbo.SaleOrder
                WHERE SaleNo='SO-DEMO-001' AND Status='COMPLETED';
            """).fetchone()[0]
            orders = connection.execute("""
                SELECT TotalAmount, DiscountAmount, PayableAmount FROM dbo.SaleOrder
                WHERE Status='COMPLETED' AND CONVERT(date, SaleTime)=?;
            """, day).fetchall()
            lines = connection.execute("""
                SELECT p.ProductID, p.SKU, p.ProductName, si.Quantity, si.LineAmount, o.SaleID
                FROM dbo.SaleOrder o JOIN dbo.SaleItem si ON si.SaleID=o.SaleID
                JOIN dbo.Product p ON p.ProductID=si.ProductID
                WHERE o.Status='COMPLETED' AND CONVERT(date, o.SaleTime)=?;
            """, day).fetchall()
            assert orders and lines, "样例日期必须含已完成订单和销售明细"
        else:
            day, orders, lines = date(2000, 1, 1), [], []
        products = {(row[0], row[1], row[2]) for row in lines}
        expected_details = []
        for product in products:
            details = [row for row in lines if tuple(row[:3]) == product]
            expected_details.append((*product, sum(row[3] for row in details),
                                     sum(row[4] for row in details), len({row[5] for row in details})))
        expected_details.sort(key=lambda row: (-row[4], row[0]))
        expected_summary = (day, day, len(orders), sum(row[3] for row in lines),
                            *(sum((row[i] for row in orders), Decimal("0.00")) for i in range(3)))

        with closing(connection.cursor()) as cursor:
            cursor.execute("EXEC dbo.usp_SalesStatistics @StartDate=?,@EndDate=?;", day, day)
            assert [col[0] for col in cursor.description] == [
                "start_date", "end_date", "order_count", "sold_quantity", "original_amount",
                "discount_amount", "sales_amount",
            ]
            assert [tuple(row) for row in cursor.fetchall()] == [expected_summary]
            assert cursor.nextset(), "缺少商品明细结果集"
            assert [col[0] for col in cursor.description] == [
                "product_id", "sku", "product_name", "sold_quantity", "sales_amount", "order_count",
            ]
            assert [tuple(row) for row in cursor.fetchall()] == expected_details
            assert not cursor.nextset(), "销售统计过程意外返回了第三组结果"


def test_verifier_rejects_missing_recursive_counts(monkeypatch, tmp_path):
    class Connection:
        timeout = None

        def close(self):
            pass

    def script_results(connection, path):
        if path.name in {"recursive_query.sql", "window_query.sql"}:
            return "", [], None
        return "", [(["项目", "检查项", "通过", "失败"], [("验证", 1, 1, 0)])], None

    monkeypatch.setattr(verify_database, "resolve_driver", lambda requested: "test")
    monkeypatch.setattr(verify_database, "provision_database", lambda *args, **kwargs: None)
    monkeypatch.setattr(verify_database, "administrative_connection", lambda *args: Connection())
    monkeypatch.setattr(verify_database, "drop_owned_database", lambda *args: None)
    monkeypatch.setattr(verify_database, "run", script_results)

    assert main(["--output", str(tmp_path)]) == 1
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    errors = {entry["name"]: entry["error"] for entry in summary["scripts"] if entry["error"]}
    assert errors == {"recursive_query": "缺少有效的检查汇总"}
    assert not summary["passed"]


def test_verifier_does_not_drop_unowned_database(monkeypatch, tmp_path):
    def reject(*args, **kwargs):
        raise ValueError("目标数据库已存在")

    def unexpected_drop(*args, **kwargs):
        raise AssertionError("建库失败时不能删除目标库")

    monkeypatch.setattr(verify_database, "resolve_driver", lambda requested: "test")
    monkeypatch.setattr(verify_database, "provision_database", reject)
    monkeypatch.setattr(verify_database, "drop_owned_database", unexpected_drop)
    assert main(["--output", str(tmp_path)]) == 1
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["error"] == "目标数据库已存在"
    assert not summary["passed"]
