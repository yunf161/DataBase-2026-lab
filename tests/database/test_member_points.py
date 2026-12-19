"""真实 SQL Server 下验证角色隔离、跨入口并发和重复结算。"""

from uuid import uuid4

import pytest

from test_database_v2 import Env


@pytest.fixture
def env(app, settings, login, product_data):
    store = Env(app, settings, login, product_data)
    try:
        yield store
    finally:
        store.conn.close()


@pytest.mark.parametrize("actor", ["staff", "customer", "admin"])
def test_no_web_role_can_write_ledger_or_call_internal_procedure(env, actor):
    assert env.fail(actor, "UPDATE app.MemberPointEntry SET Delta=1 WHERE 1=0") == 229
    assert env.fail(actor, "EXEC app.PostMemberPoints @SaleID=0") == 229
    if actor != "admin":
        assert (
            env.fail(
                actor,
                "EXEC app.AdjustMemberPoints ?,?,?,?",
                env.actors["customer"].uid,
                1,
                "权限测试",
                str(uuid4()),
            )
            == 229
        )
    if actor == "staff":
        assert env.fail(actor, "SELECT * FROM app.v_PointEntries") == 229


def test_concurrent_member_order_and_manual_credit_share_balance(env):
    uid = env.actors["customer"].uid
    product = env.product(stock=4, price="12.50")
    sale = env.order("customer", [(product, 2)], submit=True)
    balance_sql = "SELECT balance FROM app.v_PointMembers WHERE user_id=?"
    before = env.call("customer", balance_sql, uid)[0]["balance"]
    request = str(uuid4())
    results = env.race(
        ("staff", "EXEC app.SettleSale ?", (sale,)),
        ("admin", "EXEC app.AdjustMemberPoints ?,?,?,?", (uid, 5, "会员回访", request)),
    )
    assert [status for status, _ in results] == ["ok", "ok"], results
    # 25 元打折后实付 23.75 元，得 23 分。重复结算不能再次发分。
    assert env.fail("staff", "EXEC app.SettleSale ?", sale) == 51803
    assert env.call("customer", balance_sql, uid)[0]["balance"] == before + 28
    assert env.stock(product) == 2
    entries = env.conn.execute(
        """
        SELECT Delta,BalanceAfter,AdminID,SaleID FROM app.MemberPointEntry
        WHERE UserID=? AND (SaleID=? OR RequestID=?) ORDER BY EntryID""",
        uid,
        sale,
        request,
    ).fetchall()
    assert len(entries) == 2
    for delta, balance, admin_id, sale_id in entries:
        before += delta
        assert balance == before
        assert (delta, admin_id, sale_id) in [(23, None, sale), (5, env.actors["admin"].uid, None)]
    other = env.actors["customer2"].uid
    assert (
        env.fail("admin", "EXEC app.AdjustMemberPoints ?,?,?,?", other, 5, "会员回访", request) == 52105
    )
