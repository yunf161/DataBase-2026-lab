"""提交、结算、购物车、积分和库存调整接口：通过 HTTP 响应核对数据库最终状态。"""
import json
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from werkzeug.security import generate_password_hash

from app.errors import AppError
from test_application import result, scalar
from tools.setup_database import DEMO_PASSWORD, administrative_connection

LEAKS = ("SQL", "ODBC", "dbo.", "Traceback")
ORDER_KEYS = {"sale_id", "sale_no", "status", "employee_id", "payment_method", "discount_amount",
              "total_amount", "payable_amount", "draft_amount", "remark", "created_at", "owner_user_id",
              "submitted_at", "is_customer_order", "settled_at", "employee_no", "employee_name", "discount_rate",
              "points_earned", "items"}
ITEM_KEYS = {"item_id", "sale_id", "product_id", "sku", "product_name", "quantity", "unit_price", "line_amount"}
LOG_KEYS = {"log_id", "product_id", "sku", "product_name", "change_type", "change_quantity", "before_quantity",
            "after_quantity", "business_no", "employee_no", "remark", "created_at"}


def failure(response, status, code):
    """失败响应统一信封，且不能把 SQL、驱动、对象名或堆栈带给用户。"""
    result(response, status, code)
    assert response.json["ok"] is False and response.json["data"] is None
    payload = response.get_data(as_text=True)
    assert all(word not in payload for word in LEAKS), payload
    return response.json["message"]


@pytest.fixture
def new_customer(settings, login):
    def make():
        username = "buyer_" + secrets.token_hex(4)
        connection = administrative_connection(settings["DB_SERVER"], settings["DB_DATABASE"])
        try:
            connection.execute(
                "INSERT app.AppUser(Username,PasswordHash,DisplayName,RoleName,EmployeeID) VALUES(?,?,?,?,NULL);",
                username, generate_password_hash(DEMO_PASSWORD), "测试顾客", "CUSTOMER")
        finally:
            connection.close()
        return login(username)
    return make


@pytest.fixture
def stocked(login, product_data):
    admin = login("admin")

    def make(stock=10, price="6.50"):
        created = result(admin.send("POST", "/products", {
            **product_data, "sku": "A" + secrets.token_hex(6), "sale_price": price}), 201)
        if stock:
            result(admin.send("PATCH", f"/inventory/{created['product_id']}/quantity",
                              {"new_quantity": stock, "reason": "测试备货"}))
        return created["product_id"]
    return make


def add(user, product_id, quantity=1):
    return result(user.send("POST", "/cart/items", {"product_id": product_id, "quantity": quantity}))


def submitted(user, product_id, quantity=1):
    sale_id = add(user, product_id, quantity)["sale_id"]
    result(user.send("POST", f"/orders/{sale_id}/submit"))
    return sale_id


def drafts(user):
    return result(user.get("/orders", query_string={"status": "DRAFT"}))


def stock(settings, product_id):
    return scalar(settings, "SELECT Quantity FROM dbo.Inventory WHERE ProductID=?;", product_id)


def logs(admin, product_id, **query):
    return result(admin.get(f"/inventory/{product_id}/logs", query_string=query))


ENDPOINTS = [
    ("POST", "/orders/1/submit", {}, "customer", {"admin", "staff"}),
    ("POST", "/orders/1/settle", {}, "staff", {"customer"}),
    ("POST", "/cart/items", {"product_id": 1, "quantity": 1}, "customer", set()),
    ("GET", "/points", None, "customer", {"admin", "staff"}),
    ("GET", "/points/members", None, "admin", {"staff", "customer"}),
    ("GET", "/points/1", None, "admin", {"staff", "customer"}),
    ("POST", "/points/1/adjust", {}, "admin", {"staff", "customer"}),
    ("PATCH", "/inventory/1/quantity", {"new_quantity": 5, "reason": "x"}, "admin", {"staff", "customer"}),
    ("GET", "/inventory/1/logs", None, "admin", {"staff", "customer"}),
]
IDS = [f"{method}-{path}" for method, path, *_ in ENDPOINTS]


# ---------- 通用：401 / 403 / CSRF ----------

@pytest.mark.parametrize("method,path,body,allowed,denied", ENDPOINTS, ids=IDS)
def test_anonymous_requests_are_rejected(client, method, path, body, allowed, denied):
    failure(client.open("/api" + path, method=method, json=body), 401, "AUTH_REQUIRED")


@pytest.mark.parametrize("method,path,body,allowed,denied", ENDPOINTS, ids=IDS)
def test_unauthorised_roles_are_forbidden(login, method, path, body, allowed, denied):
    for username in denied:
        user = login(username)
        response = user.get(path) if method == "GET" else user.send(method, path, body)
        failure(response, 403, "FORBIDDEN")


@pytest.mark.parametrize("method,path,body,allowed,denied", [row for row in ENDPOINTS if row[0] != "GET"],
                         ids=[i for i, row in zip(IDS, ENDPOINTS) if row[0] != "GET"])
def test_writes_without_csrf_token_are_rejected(login, method, path, body, allowed, denied):
    user = login(allowed)
    failure(user.client.open("/api" + path, method=method, json=body), 403, "CSRF_INVALID")
    failure(user.client.open("/api" + path, method=method, json=body,
                             headers={"X-CSRF-Token": "forged"}), 403, "CSRF_INVALID")


# ---------- POST /orders/<id>/submit ----------

def test_submit_succeeds_and_returns_the_submitted_order(new_customer, stocked, settings):
    customer, product_id = new_customer(), stocked(10)
    sale_id = add(customer, product_id, 2)["sale_id"]
    response = customer.send("POST", f"/orders/{sale_id}/submit")
    data = result(response)
    assert response.json["message"] == "订单已提交，请等待店员受理。"
    assert set(data) == {"submitted", "price_changed", "order"}
    assert data["submitted"] is True and data["price_changed"] is False
    order = data["order"]
    assert set(order) == ORDER_KEYS and set(order["items"][0]) == ITEM_KEYS
    assert order["sale_id"] == sale_id and order["status"] == "DRAFT" and order["submitted_at"]
    assert stock(settings, product_id) == 10


def test_submit_with_changed_price_returns_latest_order_and_needs_confirmation(login, new_customer, stocked, product_data):
    admin, customer, product_id = login("admin"), new_customer(), stocked(10, "6.50")
    sale_id = add(customer, product_id, 2)["sale_id"]
    sku = result(admin.get("/products", query_string={"q": "A", "status": "all", "page_size": "100"}))
    sku = next(row["sku"] for row in sku["items"] if row["product_id"] == product_id)
    result(admin.send("PUT", f"/products/{product_id}", {**product_data, "sku": sku, "sale_price": "8.00"}))
    response = customer.send("POST", f"/orders/{sale_id}/submit")
    data = result(response)
    assert response.json["message"] == "部分商品价格已更新，请确认后重新提交。"
    assert data["price_changed"] is True and data["submitted"] is False
    assert data["order"]["items"][0]["unit_price"] == "8.00" and data["order"]["draft_amount"] == "16.00"
    assert data["order"]["submitted_at"] is None
    again = result(customer.send("POST", f"/orders/{sale_id}/submit"))
    assert again["submitted"] is True and again["price_changed"] is False and again["order"]["submitted_at"]


def test_submit_rejects_resubmission_empty_order_and_stale_orders(new_customer, stocked):
    customer, product_id = new_customer(), stocked(10)
    sale_id = submitted(customer, product_id)
    assert "已提交" in failure(customer.send("POST", f"/orders/{sale_id}/submit"), 409, "BUSINESS_RULE")
    empty = result(customer.send("POST", "/orders", {}), 201)["sale_id"]
    assert "没有商品" in failure(customer.send("POST", f"/orders/{empty}/submit"), 409, "BUSINESS_RULE")
    result(customer.send("POST", f"/orders/{sale_id}/cancel"))
    failure(customer.send("POST", f"/orders/{sale_id}/submit"), 409, "BUSINESS_RULE")


def test_submit_rejects_insufficient_stock_without_marking_submitted(new_customer, stocked):
    customer, product_id = new_customer(), stocked(1)
    sale_id = add(customer, product_id, 2)["sale_id"]
    assert "库存不足" in failure(customer.send("POST", f"/orders/{sale_id}/submit"), 409, "BUSINESS_RULE")
    assert result(customer.get(f"/orders/{sale_id}"))["submitted_at"] is None


def test_other_customer_cannot_submit_or_see_the_order(new_customer, stocked):
    owner, other = new_customer(), new_customer()
    sale_id = add(owner, stocked(10))["sale_id"]
    failure(other.send("POST", f"/orders/{sale_id}/submit"), 404, "NOT_FOUND")
    failure(other.get(f"/orders/{sale_id}"), 404, "NOT_FOUND")
    assert result(owner.get(f"/orders/{sale_id}"))["submitted_at"] is None
    failure(owner.send("POST", "/orders/999999999/submit"), 404, "NOT_FOUND")


# ---------- POST /orders/<id>/settle ----------

def test_staff_settles_a_submitted_order_with_payment_and_member_discount(login, new_customer, stocked, settings):
    # 顾客账号下单是会员订单：dbo.fn_DiscountRate 给 95 折，13.00 × 5% = 0.65。
    admin, staff, customer, product_id = login("admin"), login("staff"), new_customer(), stocked(10)
    sale_id = submitted(customer, product_id, 2)
    preview = result(staff.get(f"/orders/{sale_id}"))
    assert (preview["discount_rate"], preview["discount_amount"]) == ("0.0500", "0.65")
    assert preview["points_earned"] is None and result(customer.get("/points"))["total"] == 0
    response = staff.send("POST", f"/orders/{sale_id}/settle", {"payment_method": "ALIPAY"})
    order = result(response)
    assert response.json["message"] == "订单已结算，库存已扣减。"
    assert set(order) == ORDER_KEYS
    assert order["status"] == "COMPLETED" and order["payment_method"] == "ALIPAY"
    assert order["discount_rate"] == "0.0500" and order["discount_amount"] == "0.65"
    assert order["total_amount"] == "13.00" and order["payable_amount"] == "12.35"
    assert order["owner_user_id"] == customer.user["user_id"]
    assert scalar(settings, "SELECT EmployeeNo FROM dbo.Employee WHERE EmployeeID=?;", order["employee_id"]) == "E003"
    assert stock(settings, product_id) == 8
    latest = logs(admin, product_id)["items"][0]
    assert latest["change_type"] == "SALE_OUT" and latest["change_quantity"] == -2
    assert latest["business_no"] == order["sale_no"] and latest["employee_no"] == "E003"
    mine = result(customer.get(f"/orders/{sale_id}"))
    assert mine["status"] == "COMPLETED" and mine["points_earned"] == order["points_earned"] == 12
    failure(staff.send("POST", f"/orders/{sale_id}/settle"), 409, "BUSINESS_RULE")
    assert stock(settings, product_id) == 8
    points = result(customer.get("/points"))
    assert (points["balance"], points["total"]) == (12, 1)
    [credit] = points["entries"]
    assert credit["kind"] == "EARN" and credit["sale_no"] == order["sale_no"]
    assert credit["change"] == credit["balance_after"] == 12 and credit["created_at"]


def test_admin_settles_a_staff_order_without_changes(login, stocked, settings):
    admin, staff, product_id = login("admin"), login("staff"), stocked(10)
    sale_id = result(staff.send("POST", "/orders", {"items": [{"product_id": product_id, "quantity": 3}],
                                                    "payment_method": "WECHAT"}), 201)["sale_id"]
    order = result(admin.send("POST", f"/orders/{sale_id}/settle", {}))
    assert order["status"] == "COMPLETED" and order["payment_method"] == "WECHAT" and order["discount_amount"] == "0.00"
    assert order["discount_rate"] == "0.0000"
    assert order["points_earned"] is None
    assert stock(settings, product_id) == 7


def test_non_member_order_of_100_gets_five_percent_off(login, stocked):
    # 店员开的散客订单不是会员订单；满 100 元减 5%：16 × 6.50 = 104.00，折扣 5.20，应付 98.80。
    staff, product_id = login("staff"), stocked(20)
    sale_id = result(staff.send("POST", "/orders", {"items": [{"product_id": product_id, "quantity": 16}]}), 201)["sale_id"]
    order = result(staff.send("POST", f"/orders/{sale_id}/settle", {}))
    assert (order["total_amount"], order["discount_rate"], order["discount_amount"], order["payable_amount"]) == (
        "104.00", "0.0500", "5.20", "98.80")


def test_settle_with_insufficient_stock_rolls_back_payment(login, stocked, settings):
    admin, staff, product_id = login("admin"), login("staff"), stocked(5)
    sale_id = result(staff.send("POST", "/orders", {"items": [{"product_id": product_id, "quantity": 4}]}), 201)["sale_id"]
    result(admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": 1, "reason": "盘点减少"}))
    data = {"payment_method": "WECHAT"}
    assert "库存不足" in failure(staff.send("POST", f"/orders/{sale_id}/settle", data), 409, "BUSINESS_RULE")
    order = result(staff.get(f"/orders/{sale_id}"))
    assert (order["status"], order["payment_method"], order["discount_amount"]) == ("DRAFT", "CASH", "0.00")
    assert stock(settings, product_id) == 1
    assert [row["change_type"] for row in logs(admin, product_id)["items"]] == ["STOCKTAKE_OUT", "STOCKTAKE_IN"]
    result(admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": 5, "reason": "补货"}))
    done = result(staff.send("POST", f"/orders/{sale_id}/settle", data))
    assert (done["status"], done["payment_method"], done["payable_amount"]) == ("COMPLETED", "WECHAT", "26.00")
    assert stock(settings, product_id) == 1


def test_settle_of_unsubmitted_customer_order_is_rejected_and_rolled_back(login, new_customer, stocked):
    staff, customer = login("staff"), new_customer()
    sale_id = add(customer, stocked(10))["sale_id"]
    failure(staff.send("POST", f"/orders/{sale_id}/settle", {"payment_method": "ALIPAY"}), 409, "BUSINESS_RULE")
    order = result(staff.get(f"/orders/{sale_id}"))
    assert (order["status"], order["payment_method"]) == ("DRAFT", "CASH")


def test_manual_discount_is_no_longer_accepted(login, stocked, settings):
    # 第十周起折扣只由数据库函数计算；接口拒绝人工填写的优惠金额，草稿和库存都不变。
    staff, product_id = login("staff"), stocked(10)
    sale_id = result(staff.send("POST", "/orders", {"items": [{"product_id": product_id, "quantity": 1}]}), 201)["sale_id"]
    failure(staff.send("POST", f"/orders/{sale_id}/settle", {"discount_amount": "1.00"}), 400, "INVALID_INPUT")
    failure(staff.send("PATCH", f"/orders/{sale_id}", {"discount_amount": "1.00"}), 400, "INVALID_INPUT")
    order = result(staff.get(f"/orders/{sale_id}"))
    assert (order["status"], order["discount_amount"]) == ("DRAFT", "0.00") and stock(settings, product_id) == 10


@pytest.mark.parametrize("data", [
    {"payment_method": "CHEQUE"}, {"payment_method": None}, {"payment_method": 1}, {"payment_method": ["CASH"]},
    {"discount_amount": "abc"}, {"discount_amount": "-1"}, {"discount_amount": "1.234"}, {"discount_amount": True},
    {"discount_amount": None}, {"discount_amount": "10000000000.00"},
    {"remark": "x"}, {"status": "COMPLETED"}, {"total_amount": "0"}, {"unknown": 1}, {"points_earned": 999},
])
def test_settle_rejects_bad_input_before_changing_anything(login, stocked, settings, data):
    staff, product_id = login("staff"), stocked(10)
    sale_id = result(staff.send("POST", "/orders", {"items": [{"product_id": product_id, "quantity": 1}]}), 201)["sale_id"]
    failure(staff.send("POST", f"/orders/{sale_id}/settle", data), 400, "INVALID_INPUT")
    assert result(staff.get(f"/orders/{sale_id}"))["status"] == "DRAFT" and stock(settings, product_id) == 10


def test_customer_and_missing_orders_cannot_be_settled(login, new_customer, stocked):
    staff, customer, other = login("staff"), new_customer(), new_customer()
    sale_id = submitted(customer, stocked(10))
    failure(other.send("POST", f"/orders/{sale_id}/settle"), 403, "FORBIDDEN")
    failure(customer.send("POST", f"/orders/{sale_id}/settle"), 403, "FORBIDDEN")
    failure(staff.send("POST", "/orders/999999999/settle"), 404, "NOT_FOUND")


# ---------- 会员积分 ----------

def adjustment(change, reason="积分更正"):
    return {"change": change, "reason": reason, "request_id": str(uuid4())}


def test_points_floor_each_discounted_order_without_carrying_fractions(login, new_customer, stocked):
    customer, staff = new_customer(), login("staff")
    # 第三单同时享受会员与满百优惠。每单单独取整，前两单的尾数不累计。
    for price, payable, credit in [("1.04", "0.99", 0), ("1.05", "1.00", 1), ("104.00", "93.60", 93)]:
        sale = submitted(customer, stocked(price=price))
        done = result(staff.send("POST", f"/orders/{sale}/settle"))
        assert (done["payable_amount"], done["points_earned"]) == (payable, credit)
    points = result(customer.get("/points"))
    assert (points["balance"], points["total"]) == (94, 2)
    assert [(e["change"], e["balance_after"]) for e in points["entries"]] == [(93, 94), (1, 1)]


def test_cancel_and_rolled_back_checkout_leave_no_points(app, monkeypatch, login, new_customer, stocked, settings):
    customer, staff, product = new_customer(), login("staff"), stocked(3)
    cancelled = submitted(customer, product)
    result(customer.send("POST", f"/orders/{cancelled}/cancel"))
    assert result(customer.get(f"/orders/{cancelled}"))["points_earned"] is None
    sale = submitted(customer, product)
    repository = app.extensions["store_service"].repository
    settle = repository.settle_sale

    def fail_after_settlement(connection, sale_id):
        settle(connection, sale_id)
        raise AppError("TRANSACTION_FAILED", "模拟结算后请求提交前失败。", 409)

    with monkeypatch.context() as changes:
        changes.setattr(repository, "settle_sale", fail_after_settlement)
        failure(staff.send("POST", f"/orders/{sale}/settle"), 409, "TRANSACTION_FAILED")
    draft = result(customer.get(f"/orders/{sale}"))
    assert draft["status"] == "DRAFT" and draft["points_earned"] is None
    assert stock(settings, product) == 3
    before = result(customer.get("/points"))
    assert (before["balance"], before["total"], before["entries"]) == (0, 0, [])
    assert result(staff.send("POST", f"/orders/{sale}/settle"))["points_earned"] == 6
    after = result(customer.get("/points"))
    assert (after["balance"], after["total"], stock(settings, product)) == (6, 1, 2)


def test_point_accounts_are_private_in_api_and_database_views(app, login, new_customer):
    admin, owner, other = login("admin"), new_customer(), new_customer()
    owner_id, other_id = owner.user["user_id"], other.user["user_id"]
    path = f"/points/{owner_id}"
    result(admin.send("POST", path + "/adjust", adjustment(7)))
    assert result(admin.get(path)) == result(owner.get("/points"))
    failure(other.get(path), 403, "FORBIDDEN")
    mine = result(other.get("/points", query_string={"user_id": owner_id}))
    assert (mine["user_id"], mine["balance"], mine["entries"]) == (other_id, 0, [])
    # 即使漏写应用层的 WHERE，顾客视图也只能看到自己的账户与流水。
    with app.extensions["database"].transaction("CUSTOMER", other_id) as connection:
        assert [r[0] for r in connection.execute("SELECT user_id FROM app.v_PointMembers")] == [other_id]
        assert connection.execute("SELECT COUNT(*) FROM app.v_PointEntries").fetchval() == 0
    page = result(admin.get("/points/members", query_string={"q": owner.user["username"]}))
    [member] = page["items"]
    assert page["total"] == 1
    assert member == {k: owner.user[k] for k in ("user_id", "username", "display_name")} | {"balance": 7}
    for user_id in (admin.user["user_id"], 999999999):
        failure(admin.get(f"/points/{user_id}"), 404, "NOT_FOUND")
        failure(admin.send("POST", f"/points/{user_id}/adjust", adjustment(1)), 404, "NOT_FOUND")


def test_adjustment_replay_returns_original_receipt_and_checks_payload(login, new_customer):
    admin, owner = login("admin"), new_customer()
    user_id = owner.user["user_id"]
    path = f"/points/{user_id}/adjust"
    credit = adjustment(9, "  更正漏记  ")
    receipt = result(admin.send("POST", path, credit))
    assert receipt["user_id"] == user_id and receipt["balance_after"] == 9 and not receipt["replayed"]
    result(admin.send("POST", path, adjustment(-4, "重复登记冲正")))
    assert result(admin.send("POST", path, credit)) == {**receipt, "replayed": True}
    for conflict in ({"change": 10}, {"reason": "不同原因"}):
        failure(admin.send("POST", path, {**credit, **conflict}), 409, "DUPLICATE_RECORD")
    failure(admin.send("POST", path, adjustment(-6)), 409, "BUSINESS_RULE")
    first = result(owner.get("/points", query_string={"limit": 1}))
    second = result(owner.get("/points", query_string={"limit": 1, "offset": 1}))
    assert first["balance"] == second["balance"] == 5 and first["total"] == second["total"] == 2
    [debit], [original] = first["entries"], second["entries"]
    assert debit["entry_id"] > original["entry_id"] == receipt["entry_id"]
    assert (debit["change"], debit["balance_after"], original["reason"]) == (-4, 5, "更正漏记")
    assert all(row["kind"] == "ADJUST" and row["sale_no"] is None for row in (debit, original))


def test_adjustment_validation_and_query_limits(login, new_customer):
    admin, owner = login("admin"), new_customer()
    path = f"/points/{owner.user['user_id']}/adjust"
    valid = adjustment(1)
    invalid = [
        {"change": 0}, {"change": True}, {"change": "1"}, {"change": 1.5},
        {"change": 2147483648}, {"change": -2147483648}, {"reason": "  "},
        {"reason": "😀" * 50 + "字"}, {"request_id": uuid4().hex}, {"request_id": None},
        {"operator_id": admin.user["user_id"]}, {"balance_after": 99},
    ]
    for patch in invalid:
        failure(admin.send("POST", path, {**valid, **patch}), 400, "INVALID_INPUT")
    for key in valid:
        failure(admin.send("POST", path, {k: v for k, v in valid.items() if k != key}), 400, "INVALID_INPUT")
    assert result(owner.get("/points"))["total"] == 0
    for query in ({"limit": 0}, {"limit": 101}, {"offset": -1}, {"offset": 1000001}):
        failure(owner.get("/points", query_string=query), 400, "INVALID_INPUT")
        failure(admin.get("/points/members", query_string=query), 400, "INVALID_INPUT")
    result(admin.send("POST", path, adjustment(2147483647, "😀" * 50)))
    assert result(owner.get("/points"))["entries"][0]["reason"] == "😀" * 50
    assert result(admin.send("POST", path, adjustment(-2147483647)))["balance_after"] == 0


def test_concurrent_adjustments_do_not_double_credit_or_overdraw(login, new_customer):
    owner = new_customer()
    path = f"/points/{owner.user['user_id']}/adjust"
    sessions = [login("admin"), login("admin")]

    def submit_pair(payloads):
        start = threading.Barrier(2, timeout=10)

        def post(session, payload):
            start.wait()
            return session.send("POST", path, payload)

        with ThreadPoolExecutor(2) as workers:
            return list(workers.map(post, sessions, payloads))

    request = adjustment(10)
    receipts = [result(response) for response in submit_pair([request, request])]
    assert receipts[0]["entry_id"] == receipts[1]["entry_id"]
    assert sorted(row["replayed"] for row in receipts) == [False, True]
    # 两个不同请求都想扣 6 分，但可用余额仅够执行其中一次。
    ok, refused = sorted(submit_pair([adjustment(-6), adjustment(-6)]), key=lambda r: r.status_code)
    assert result(ok)["balance_after"] == 4
    failure(refused, 409, "BUSINESS_RULE")
    final = result(owner.get("/points"))
    assert (final["balance"], final["total"]) == (4, 2)
    assert [entry["change"] for entry in final["entries"]] == [-6, 10]


# ---------- POST /cart/items ----------

def test_cart_creates_a_draft_and_returns_the_order(new_customer, stocked, settings):
    customer, product_id = new_customer(), stocked(10)
    response = customer.send("POST", "/cart/items", {"product_id": product_id, "quantity": 2})
    order = result(response)
    assert response.json["message"] == "商品已加入购物车。"
    assert set(order) == ORDER_KEYS and set(order["items"][0]) == ITEM_KEYS
    assert order["status"] == "DRAFT" and order["submitted_at"] is None
    assert order["owner_user_id"] == customer.user["user_id"] and order["is_customer_order"] == 1
    assert [(i["product_id"], i["quantity"], i["unit_price"]) for i in order["items"]] == [(product_id, 2, "6.50")]
    assert order["draft_amount"] == "13.00" and stock(settings, product_id) == 10


def test_same_product_added_twice_merges_into_one_line_of_one_draft(new_customer, stocked):
    customer, first, second = new_customer(), stocked(10), stocked(10)
    one = add(customer, first, 2)
    two = add(customer, first, 3)
    assert two["sale_id"] == one["sale_id"]
    assert [(i["product_id"], i["quantity"]) for i in two["items"]] == [(first, 5)]
    three = add(customer, second, 1)
    assert three["sale_id"] == one["sale_id"] and len(three["items"]) == 2
    listing = drafts(customer)
    assert listing["total"] == 1 and listing["items"][0]["sale_id"] == one["sale_id"]
    assert result(customer.get(f"/orders/{one['sale_id']}"))["draft_amount"] == "39.00"


def test_adding_after_submit_starts_a_new_draft_and_leaves_the_submitted_order(new_customer, stocked):
    customer, product_id = new_customer(), stocked(10)
    old = submitted(customer, product_id, 2)
    before = result(customer.get(f"/orders/{old}"))
    fresh = add(customer, product_id, 1)
    assert fresh["sale_id"] != old and fresh["submitted_at"] is None
    assert [(i["product_id"], i["quantity"]) for i in fresh["items"]] == [(product_id, 1)]
    assert result(customer.get(f"/orders/{old}")) == before
    assert drafts(customer)["total"] == 2
    assert add(customer, product_id, 4)["sale_id"] == fresh["sale_id"]


def test_cart_is_private_to_each_customer(new_customer, stocked):
    first, second, product_id = new_customer(), new_customer(), stocked(10)
    mine, theirs = add(first, product_id), add(second, product_id)
    assert mine["sale_id"] != theirs["sale_id"]
    failure(second.get(f"/orders/{mine['sale_id']}"), 404, "NOT_FOUND")
    assert drafts(second)["total"] == 1


def test_staff_cart_belongs_to_the_staff_account(login, stocked, settings):
    staff, product_id = login("staff"), stocked(10)
    order = add(staff, product_id, 2)
    assert order["owner_user_id"] == staff.user["user_id"] and order["is_customer_order"] == 0
    assert scalar(settings, "SELECT EmployeeNo FROM dbo.Employee WHERE EmployeeID=?;", order["employee_id"]) == "E003"
    assert add(staff, product_id, 1)["sale_id"] == order["sale_id"]
    result(staff.send("POST", f"/orders/{order['sale_id']}/cancel"))


def test_cart_rejects_quantity_beyond_the_limit_and_keeps_the_line(new_customer, stocked):
    customer, product_id = new_customer(), stocked(10)
    sale_id = add(customer, product_id, 1000000)["sale_id"]
    failure(customer.send("POST", "/cart/items", {"product_id": product_id, "quantity": 1}), 400, "INVALID_INPUT")
    order = result(customer.get(f"/orders/{sale_id}"))
    assert [(i["quantity"]) for i in order["items"]] == [1000000]


def test_cart_with_unavailable_product_does_not_leave_an_empty_draft(login, new_customer, stocked, product_data):
    admin, customer, product_id = login("admin"), new_customer(), stocked(10)
    sku = next(row["sku"] for row in result(admin.get("/products", query_string={
        "q": "A", "status": "all", "page_size": "100"}))["items"] if row["product_id"] == product_id)
    result(admin.send("PUT", f"/products/{product_id}", {**product_data, "sku": sku, "status": 0}))
    failure(customer.send("POST", "/cart/items", {"product_id": product_id, "quantity": 1}), 409, "BUSINESS_RULE")
    failure(customer.send("POST", "/cart/items", {"product_id": 999999999, "quantity": 1}), 409, "BUSINESS_RULE")
    assert drafts(customer)["total"] == 0


@pytest.mark.parametrize("data", [
    {"product_id": "1", "quantity": 1}, {"product_id": True, "quantity": 1}, {"product_id": 1.5, "quantity": 1},
    {"product_id": 0, "quantity": 1}, {"product_id": None, "quantity": 1},
    {"product_id": 1, "quantity": "1"}, {"product_id": 1, "quantity": True}, {"product_id": 1, "quantity": 1.0},
    {"product_id": 1, "quantity": 0}, {"product_id": 1, "quantity": -1}, {"product_id": 1, "quantity": 1000001},
    {"product_id": 1}, {"quantity": 1}, {},
    {"product_id": 1, "quantity": 1, "unit_price": "0.01"}, {"product_id": 1, "quantity": 1, "sale_id": 1},
])
def test_cart_rejects_bad_input_without_creating_a_draft(new_customer, data):
    customer = new_customer()
    failure(customer.send("POST", "/cart/items", data), 400, "INVALID_INPUT")
    assert drafts(customer)["total"] == 0


def test_concurrent_cart_adds_keep_a_single_draft_and_the_full_quantity(login, new_customer, stocked):
    first, product_id = new_customer(), stocked(10)
    sessions = [first] + [login(first.user["username"]) for _ in range(3)]
    with ThreadPoolExecutor(len(sessions)) as pool:
        responses = list(pool.map(lambda user: user.send(
            "POST", "/cart/items", {"product_id": product_id, "quantity": 1}), sessions))
    for response in responses:
        result(response)
    listing = drafts(first)
    assert listing["total"] == 1
    order = result(first.get(f"/orders/{listing['items'][0]['sale_id']}"))
    assert [(i["product_id"], i["quantity"]) for i in order["items"]] == [(product_id, 4)]



@pytest.mark.parametrize("editor_role", ["customer", "staff"])
def test_cart_add_uses_quantity_saved_by_a_concurrent_edit(
        app, login, new_customer, stocked, monkeypatch, editor_role):
    customer, product_id = new_customer(), stocked(10)
    order = add(customer, product_id)
    sale_id, item_id = order["sale_id"], order["items"][0]["item_id"]
    cart_session = login(customer.user["username"])
    editor = login(customer.user["username"] if editor_role == "customer" else "staff")
    repository = app.extensions["store_service"].repository
    paused, resume = threading.Event(), threading.Event()

    def pause_before_write(function):
        def wrapped(*args, **kwargs):
            if threading.current_thread().name.startswith("cart-add"):
                paused.set()
                assert resume.wait(15), "Concurrent edit did not finish"
            return function(*args, **kwargs)
        return wrapped

    # Let another real HTTP request save quantity 5 before the cart write.
    # The old Python calculation has already produced 2; atomic addition must yield 6.
    for name in ("write_item", "add_cart_item"):
        if hasattr(repository, name):
            monkeypatch.setattr(repository, name, pause_before_write(getattr(repository, name)))
    with ThreadPoolExecutor(1, thread_name_prefix="cart-add") as pool:
        adding = pool.submit(cart_session.send, "POST", "/cart/items",
                             {"product_id": product_id, "quantity": 1})
        try:
            assert paused.wait(15), "Cart request did not reach the write"
            result(editor.send("PATCH", f"/orders/{sale_id}/items/{item_id}", {"quantity": 5}))
        finally:
            resume.set()
        result(adding.result(timeout=20))
    after = result(customer.get(f"/orders/{sale_id}"))
    assert [(i["item_id"], i["quantity"]) for i in after["items"]] == [(item_id, 6)]
    assert after["draft_amount"] == "39.00"


def test_order_patch_preserves_a_concurrently_saved_field(app, login, monkeypatch):
    first, second = login("staff"), login("staff")
    sale_id = result(first.send("POST", "/orders", {"remark": "旧备注"}), 201)["sale_id"]
    repository = app.extensions["store_service"].repository
    original = repository.update_order
    paused, resume = threading.Event(), threading.Event()

    def write(*args, **kwargs):
        if threading.current_thread().name.startswith("payment-patch"):
            paused.set()
            assert resume.wait(15), "Concurrent remark did not finish"
        return original(*args, **kwargs)

    monkeypatch.setattr(repository, "update_order", write)
    with ThreadPoolExecutor(1, thread_name_prefix="payment-patch") as pool:
        payment = pool.submit(first.send, "PATCH", f"/orders/{sale_id}", {"payment_method": "BANK_CARD"})
        try:
            assert paused.wait(15), "Payment request did not reach the write"
            result(second.send("PATCH", f"/orders/{sale_id}", {"remark": "并发新备注"}))
        finally:
            resume.set()
        after = result(payment.result(timeout=20))
    assert (after["payment_method"], after["remark"]) == ("BANK_CARD", "并发新备注")
    after = result(second.send("PATCH", f"/orders/{sale_id}", {"remark": None}))
    assert (after["payment_method"], after["remark"]) == ("BANK_CARD", None)


# ---------- PATCH /inventory/<id>/quantity ----------


def test_adjust_inventory_returns_new_quantity_and_writes_a_log(login, stocked, settings):
    admin, product_id = login("admin"), stocked(10)
    response = admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": 14, "reason": "  盘点盘盈  "})
    data = result(response)
    assert response.json["message"] == "库存数量已调整。"
    assert data == {"product_id": product_id, "quantity": 14}
    assert stock(settings, product_id) == 14
    row = next(r for r in result(admin.get("/inventory", query_string={"q": ""})) if r["product_id"] == product_id)
    assert row["quantity"] == 14
    latest = logs(admin, product_id)["items"][0]
    assert (latest["change_type"], latest["change_quantity"], latest["before_quantity"], latest["after_quantity"]) == (
        "STOCKTAKE_IN", 4, 10, 14)
    assert latest["remark"] == "盘点盘盈" and latest["employee_no"] == "E001" and latest["business_no"] is None
    result(admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": 0, "reason": "清零"}))
    assert stock(settings, product_id) == 0
    result(admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": 1000000, "reason": "上限"}))
    assert stock(settings, product_id) == 1000000


def test_adjust_inventory_rejects_unchanged_quantity_and_unknown_product(login, stocked):
    admin, product_id = login("admin"), stocked(10)
    assert "没有变化" in failure(admin.send("PATCH", f"/inventory/{product_id}/quantity",
                                           {"new_quantity": 10, "reason": "x"}), 409, "BUSINESS_RULE")
    failure(admin.send("PATCH", "/inventory/999999999/quantity", {"new_quantity": 1, "reason": "x"}), 404, "NOT_FOUND")


@pytest.mark.parametrize("data", [
    {"new_quantity": "5", "reason": "x"}, {"new_quantity": True, "reason": "x"}, {"new_quantity": 5.5, "reason": "x"},
    {"new_quantity": 5.0, "reason": "x"}, {"new_quantity": None, "reason": "x"},
    {"new_quantity": -1, "reason": "x"}, {"new_quantity": 1000001, "reason": "x"},
    {"new_quantity": 5}, {"reason": "x"}, {},
    {"new_quantity": 5, "reason": ""}, {"new_quantity": 5, "reason": "   "},
    {"new_quantity": 5, "reason": "\t\n \u3000"}, {"new_quantity": 5, "reason": None},
    {"new_quantity": 5, "reason": 123}, {"new_quantity": 5, "reason": ["x"]},
    {"new_quantity": 5, "reason": "x", "quantity": 5}, {"new_quantity": 5, "reason": "x", "min_quantity": 1},
    {"new_quantity": 5, "reason": "a\u0000b"},
], ids=lambda data: json.dumps(data, ensure_ascii=True)[:60])
def test_adjust_inventory_rejects_bad_input_without_changes(login, stocked, settings, data):
    admin, product_id = login("admin"), stocked(10)
    failure(admin.send("PATCH", f"/inventory/{product_id}/quantity", data), 400, "INVALID_INPUT")
    assert stock(settings, product_id) == 10 and logs(admin, product_id)["total"] == 1


def test_adjust_inventory_rejects_a_lone_surrogate_in_the_reason(login, stocked, settings):
    admin, product_id = login("admin"), stocked(10)
    response = admin.client.patch(f"/api/inventory/{product_id}/quantity", headers={"X-CSRF-Token": admin.token},
                                  data='{"new_quantity": 3, "reason": "\\ud83d"}', content_type="application/json")
    failure(response, 400, "INVALID_INPUT")
    assert stock(settings, product_id) == 10


@pytest.mark.parametrize("reason,label", [("汉" * 256, "256个汉字"), ("😀" * 128, "128个emoji"),
                                         ("😀" * 127 + "字" + "x", "256单位"), (" " * 3 + "汉" * 256, "空格后256个汉字")])
def test_overlong_reason_is_rejected_by_utf16_length(login, stocked, settings, reason, label):
    admin, product_id = login("admin"), stocked(10)
    failure(admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": 3, "reason": reason}),
            400, "INVALID_INPUT")
    assert stock(settings, product_id) == 10 and logs(admin, product_id)["total"] == 1


@pytest.mark.parametrize("reason", ["😀" * 127 + "字", "汉" * 255, "😀" * 127 + "字 "])
def test_reason_of_255_utf16_units_is_saved_completely(login, stocked, settings, reason):
    admin, product_id = login("admin"), stocked(10)
    result(admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": 3, "reason": reason}))
    saved = scalar(settings, "SELECT Remark FROM dbo.InventoryLog WHERE ProductID=? AND AfterQuantity=3;", product_id)
    assert saved == reason.strip() and len(saved.encode("utf-16-le")) // 2 == 255
    assert logs(admin, product_id)["items"][0]["remark"] == reason.strip()


# ---------- GET /inventory/<id>/logs ----------

def test_inventory_logs_are_paginated_newest_first_and_per_product(login, stocked):
    admin, product_id, other = login("admin"), stocked(10), stocked(10)
    for quantity in (12, 7, 9):
        result(admin.send("PATCH", f"/inventory/{product_id}/quantity", {"new_quantity": quantity, "reason": f"调整{quantity}"}))
    page = logs(admin, product_id)
    assert set(page) == {"items", "total", "page", "page_size"} and (page["total"], page["page"], page["page_size"]) == (4, 1, 20)
    assert all(set(row) == LOG_KEYS and row["product_id"] == product_id for row in page["items"])
    assert [row["after_quantity"] for row in page["items"]] == [9, 7, 12, 10]
    assert [row["remark"] for row in page["items"]][:3] == ["调整9", "调整7", "调整12"]
    second = logs(admin, product_id, page="2", page_size="3")
    assert (second["total"], second["page"], second["page_size"]) == (4, 2, 3)
    assert [row["after_quantity"] for row in second["items"]] == [10]
    assert logs(admin, product_id, page="3", page_size="3")["items"] == []
    assert logs(admin, other)["total"] == 1


def test_inventory_logs_reject_bad_parameters_and_unknown_products(login, stocked):
    admin, product_id = login("admin"), stocked(10)
    for query in ({"page": "0"}, {"page": "x"}, {"page": "'"}, {"page_size": "0"}, {"page_size": "101"}, {"page_size": "-1"}):
        failure(admin.get(f"/inventory/{product_id}/logs", query_string=query), 400, "INVALID_INPUT")
    failure(admin.get("/inventory/999999999/logs"), 404, "NOT_FOUND")


def test_existing_minimum_update_still_works_next_to_the_quantity_route(login, stocked, settings):
    admin, product_id = login("admin"), stocked(10)
    assert result(admin.send("PATCH", f"/inventory/{product_id}", {"min_quantity": 3})) == {
        "product_id": product_id, "min_quantity": 3}
    assert stock(settings, product_id) == 10
    failure(admin.send("PATCH", f"/inventory/{product_id}", {"new_quantity": 3, "reason": "x"}), 400, "INVALID_INPUT")


# ---------- GET /orders?pending=1 ----------

def test_pending_filter_returns_only_submitted_drafts(login, new_customer, stocked):
    staff, customer, other, product_id = login("staff"), new_customer(), new_customer(), stocked(20)
    waiting = submitted(customer, product_id)
    unsubmitted = add(customer, product_id)["sale_id"]
    done = submitted(customer, product_id)
    result(staff.send("POST", f"/orders/{done}/settle", {}))
    cancelled = submitted(customer, product_id)
    result(customer.send("POST", f"/orders/{cancelled}/cancel"))
    numbers = {sale: result(staff.get(f"/orders/{sale}"))["sale_no"] for sale in (waiting, unsubmitted, done, cancelled)}

    def pending(user, sale, **extra):
        return result(user.get("/orders", query_string={"pending": "1", "q": numbers[sale], **extra}))

    found = pending(staff, waiting)
    assert found["total"] == 1 and found["items"][0]["sale_id"] == waiting
    assert (found["items"][0]["status"], bool(found["items"][0]["submitted_at"])) == ("DRAFT", True)
    for sale in (unsubmitted, done, cancelled):
        assert pending(staff, sale)["total"] == 0
    assert pending(customer, waiting)["total"] == 1 and pending(other, waiting)["total"] == 0
    assert pending(staff, waiting, status="COMPLETED")["total"] == 0
    everything = result(staff.get("/orders", query_string={"pending": "1", "page_size": "100"}))
    assert everything["items"] and all(row["status"] == "DRAFT" and row["submitted_at"] for row in everything["items"])
    unfiltered = result(staff.get("/orders", query_string={"q": numbers[unsubmitted]}))
    assert unfiltered["total"] == 1


@pytest.mark.parametrize("value", ["2", "0", "", "true", "-1", "1 ", "01", "yes"])
def test_pending_filter_rejects_other_values(login, value):
    for username in ("staff", "customer"):
        failure(login(username).get("/orders", query_string={"pending": value}), 400, "INVALID_INPUT")


# ---------- GET /products?category_id ----------

def category_ids(user):
    return {row["category_name"]: row["category_id"] for row in result(user.get("/categories"))}


def listed(user, **query):
    return result(user.get("/products", query_string={"page_size": 100, **query}))


def skus(user, **query):
    return {row["sku"] for row in listed(user, **query)["items"]}


@pytest.mark.parametrize("username", ["admin", "staff", "customer"])
def test_category_filter_returns_that_category_and_its_children(login, username):
    user = login(username)
    ids = category_ids(user)
    drinks = skus(user, category_id=ids["饮料"])
    assert {"P0001", "P0003"} <= drinks and not drinks & {"P0002", "P0004", "P0005", "P0006"}
    food = skus(user, category_id=ids["食品"])
    assert {"P0001", "P0003", "P0004", "P0005"} <= food and not food & {"P0002", "P0006"}
    assert "P0002" in skus(user, category_id=ids["日用品"])


def test_category_filter_combines_with_search_and_paging(login, stocked, product_data, settings):
    admin = login("admin")
    product_id = stocked(0)
    sku = scalar(settings, "SELECT SKU FROM dbo.Product WHERE ProductID=?;", product_id)
    own, other = product_data["category_id"], category_ids(admin)["食品"]
    assert listed(admin, category_id=own, q=sku)["total"] == 1
    assert listed(admin, category_id=other, q=sku)["total"] == 0
    page = listed(admin, category_id=own, page_size=1)
    assert len(page["items"]) == 1
    assert page["total"] == scalar(settings, "SELECT COUNT(*) FROM dbo.Product WHERE CategoryID=?;", own)


def test_empty_category_filter_means_all_and_unknown_category_is_empty(login):
    user = login("customer")
    assert skus(user, category_id="") == skus(user)
    assert listed(user, category_id=999999)["total"] == 0


@pytest.mark.parametrize("value", ["abc", "0", "-1", "1.5", "1 OR 1=1", "1000001"])
def test_bad_category_filter_is_rejected(login, value):
    failure(login("customer").get("/products", query_string={"category_id": value}), 400, "INVALID_INPUT")


def test_disabled_category_stays_hidden_from_customers_in_the_filter(login, stocked, product_data, settings):
    admin, customer = login("admin"), login("customer")
    stocked(0)
    category = product_data["category_id"]
    connection = administrative_connection(settings["DB_SERVER"], settings["DB_DATABASE"])
    try:
        connection.execute("UPDATE dbo.Category SET Status=0 WHERE CategoryID=?;", category)
        assert listed(customer, category_id=category)["total"] == 0
        assert listed(admin, category_id=category)["total"] >= 1
    finally:
        connection.execute("UPDATE dbo.Category SET Status=1 WHERE CategoryID=?;", category)
        connection.close()


# ---------- GET /reports 与经办信息 ----------

def test_reports_are_for_staff_and_admin_only(client, login):
    failure(client.get("/api/reports"), 401, "AUTH_REQUIRED")
    failure(login("customer").get("/reports"), 403, "FORBIDDEN")
    keys = {"start_date", "end_date", "summary", "daily_sales", "product_sales"}
    assert set(result(login("staff").get("/reports"))) == keys
    assert set(result(login("admin").get("/reports"))) == keys | {"supplier_purchases"}


@pytest.mark.parametrize("query", [
    {"start": "2026-13-01"}, {"start": "abc"}, {"end": "2026/01/01"}, {"start": "2026-02-30"},
    {"start": "2026-02-01", "end": "2026-01-01"}, {"start": "2024-01-01", "end": "2026-01-01"},
])
def test_reports_reject_bad_date_ranges(login, query):
    failure(login("staff").get("/reports", query_string=query), 400, "INVALID_INPUT")


@pytest.mark.parametrize("end", ["0001-01-01", "9999-12-31"])
def test_reports_handle_supported_date_boundaries(login, end):
    query = {"end": end}
    if end == "9999-12-31":
        query["start"] = end
    report = result(login("staff").get("/reports", query_string=query))
    assert report["start_date"] == report["end_date"] == end
    assert report["summary"]["order_count"] == 0
    assert report["product_sales"] == []
    assert [row["sale_date"] for row in report["daily_sales"]] == [end]


def test_reports_use_window_functions_over_a_date_range(login, settings):
    report = result(login("staff").get("/reports", query_string={"start": "2000-01-01", "end": "2000-01-10"}))
    assert (report["start_date"], report["end_date"]) == ("2000-01-01", "2000-01-10")
    assert len(report["daily_sales"]) == 10 and report["product_sales"] == []
    assert report["summary"]["order_count"] == 0 and report["summary"]["sales_amount"] == "0.00"
    assert {row["window_days"] for row in report["daily_sales"]} == {1, 2, 3}
    today = scalar(settings, "SELECT CONVERT(varchar(10),CONVERT(date,SYSDATETIME()),23);")
    recent = result(login("admin").get("/reports", query_string={"start": today, "end": today}))
    completed = " FROM dbo.SaleOrder WHERE Status='COMPLETED' AND CONVERT(date,SaleTime)=CONVERT(date,SYSDATETIME());"
    assert recent["summary"]["order_count"] == scalar(settings, "SELECT COUNT(*)" + completed)
    assert recent["daily_sales"][0]["cumulative_amount"] == recent["daily_sales"][0]["sales_amount"]
    ranks = [row["row_no"] for row in recent["product_sales"]]
    assert ranks == list(range(1, len(ranks) + 1))


def test_reports_match_completed_sales_and_received_purchases(login, new_customer, stocked, settings):
    admin, staff, customer = login("admin"), login("staff"), new_customer()
    product_id = stocked(10, "3.00")
    sku = scalar(settings, "SELECT SKU FROM dbo.Product WHERE ProductID=?;", product_id)
    result(staff.send("POST", f"/orders/{submitted(customer, product_id, 2)}/settle", {}))
    cancelled = submitted(customer, product_id, 1)
    result(customer.send("POST", f"/orders/{cancelled}/cancel"))
    report = result(admin.get("/reports"))
    row = next(r for r in report["product_sales"] if r["sku"] == sku)
    assert (row["sold_quantity"], row["sales_amount"]) == (2, "6.00")
    today = scalar(settings, "SELECT CONVERT(varchar(10),CONVERT(date,SYSDATETIME()),23);")
    day = next(r for r in report["daily_sales"] if r["sale_date"] == today)
    completed = " FROM dbo.SaleOrder WHERE Status='COMPLETED' AND CONVERT(date,SaleTime)=CONVERT(date,SYSDATETIME());"
    assert day["order_count"] == scalar(settings, "SELECT COUNT(*)" + completed)
    assert day["sales_amount"] == format(scalar(settings, "SELECT SUM(PayableAmount)" + completed), ".2f")
    for supplier in report["supplier_purchases"]:
        assert supplier["received_count"] == scalar(
            settings, "SELECT COUNT(*) FROM dbo.PurchaseOrder WHERE Status='RECEIVED' AND SupplierID=?;", supplier["supplier_id"])


def test_settled_order_shows_handler_to_staff_but_not_customer(login, new_customer, stocked):
    admin, customer = login("admin"), new_customer()
    sale_id = submitted(customer, stocked(5), 1)
    draft = result(admin.get(f"/orders/{sale_id}"))
    assert draft["settled_at"] is None and draft["employee_no"] == "E003"
    result(admin.send("POST", f"/orders/{sale_id}/settle", {}))
    done = result(admin.get(f"/orders/{sale_id}"))
    assert done["employee_no"] == "E001" and done["employee_name"] and done["settled_at"]
    mine = result(customer.get(f"/orders/{sale_id}"))
    assert mine["settled_at"] == done["settled_at"]
    assert mine["employee_no"] is None and mine["employee_name"] is None


def test_purchase_shows_handler_and_received_time(login, stocked):
    admin = login("admin")
    order = result(admin.send("POST", "/purchases", {"supplier_id": 1, "items": [
        {"product_id": stocked(0), "quantity": 2, "unit_cost": "1.00"}]}), 201)
    assert order["received_time"] is None and order["employee_no"] == "E001" and order["employee_name"]
    received = result(admin.send("POST", f"/purchases/{order['purchase_id']}/confirm"))
    assert received["received_time"] is not None


# ---------- PATCH /orders/<id> 顾客改备注的回归 ----------

@pytest.mark.parametrize("username", ["admin", "staff", "customer"])
@pytest.mark.parametrize("unexpected", ["status", "employee_id", "owner_user_id", "total_amount",
                                       "payable_amount", "submitted_at", "payment_methd"])
def test_order_patch_rejects_unknown_fields_without_partial_updates(login, stocked, username, unexpected):
    user = login(username)
    before = result(user.send("POST", "/orders", {
        "remark": "original", "items": [{"product_id": stocked(10), "quantity": 1}]}), 201)
    path = f"/orders/{before['sale_id']}"
    failure(user.send("PATCH", path, {unexpected: "unexpected", "remark": "must not be saved",
                                      "payment_method": "ALIPAY"}), 400, "INVALID_INPUT")
    assert result(user.get(path)) == before


def test_customer_can_edit_remark_and_payment_and_sees_the_member_discount(login, new_customer, stocked):
    staff, customer = login("staff"), new_customer()
    sale_id = add(customer, stocked(10, "20.00"), 2)["sale_id"]
    path = f"/orders/{sale_id}"
    edited = result(customer.send("PATCH", path, {"remark": "放前台"}))
    assert (edited["remark"], edited["discount_rate"], edited["discount_amount"]) == ("放前台", "0.0500", "2.00")
    edited = result(customer.send("PATCH", path, {"payment_method": "ALIPAY"}))
    assert (edited["payment_method"], edited["remark"]) == ("ALIPAY", "放前台")
    for who in (customer, staff):
        failure(who.send("PATCH", path, {"discount_amount": "1.00", "remark": "越权"}), 400, "INVALID_INPUT")
    after = result(customer.get(path))
    assert (after["remark"], after["discount_amount"]) == ("放前台", "2.00")


def test_customer_without_discount_can_still_edit_and_cannot_set_one(login, new_customer, stocked):
    customer = new_customer()
    sale_id = add(customer, stocked(10))["sale_id"]
    path = f"/orders/{sale_id}"
    assert result(customer.send("PATCH", path, {"remark": "备注"}))["remark"] == "备注"
    failure(customer.send("PATCH", path, {"discount_amount": "0.00"}), 400, "INVALID_INPUT")
    long_remark = "😀" * 128
    failure(customer.send("PATCH", path, {"remark": long_remark}), 400, "INVALID_INPUT")
    assert result(customer.send("PATCH", path, {"remark": "😀" * 127 + "字"}))["remark"] == "😀" * 127 + "字"


# ---------- 第十至十二周：补货建议单 ----------

def test_admin_creates_a_restock_draft_from_low_stock(login, stocked, settings):
    # 新商品预警下限默认为 10，库存 2 低于下限；补货量由 dbo.fn_RestockQuantity 计算，补到 20 需要 18。
    admin, product_id = login("admin"), stocked(2)
    response = admin.send("POST", "/purchases/restock", {"supplier_id": 1})
    order = result(response, 201)
    item = next(i for i in order["items"] if i["product_id"] == product_id)
    assert order["status"] == "DRAFT" and item["quantity"] == 18 and order["employee_no"] == "E001"
    assert stock(settings, product_id) == 2
    received = result(admin.send("POST", f"/purchases/{order['purchase_id']}/confirm"))
    assert received["status"] == "RECEIVED" and stock(settings, product_id) == 20
    failure(admin.send("POST", f"/purchases/{order['purchase_id']}/confirm"), 409, "BUSINESS_RULE")
    assert stock(settings, product_id) == 20


def test_restock_uses_same_quantity_limit_as_purchase_editor(login, stocked, settings):
    admin, product_id = login("admin"), stocked(2)
    result(admin.send("PATCH", f"/inventory/{product_id}", {"min_quantity": 1000000}))

    order = result(admin.send("POST", "/purchases/restock", {"supplier_id": 1}), 201)
    purchase_id = order["purchase_id"]
    item = next(item for item in order["items"] if item["product_id"] == product_id)
    assert item["quantity"] == 999998
    assert stock(settings, product_id) == 2

    item_path = f"/purchases/{purchase_id}/items/{item['item_id']}"
    result(admin.send("PATCH", item_path, {"quantity": 999997, "unit_cost": "3.90"}))
    result(admin.send("PATCH", item_path, {"quantity": 999998, "unit_cost": "3.90"}))
    received = result(admin.send("POST", f"/purchases/{purchase_id}/confirm"))
    assert received["status"] == "RECEIVED"
    assert stock(settings, product_id) == 1000000

    extra = result(admin.send("POST", "/purchases", {
        "supplier_id": 1, "items": [{"product_id": product_id, "quantity": 1, "unit_cost": "3.90"}],
    }), 201)
    extra_path = f"/purchases/{extra['purchase_id']}"
    before = logs(admin, product_id)
    message = failure(admin.send("POST", extra_path + "/confirm"), 409, "BUSINESS_RULE")
    assert "100 万件" in message
    assert stock(settings, product_id) == 1000000
    assert result(admin.get(extra_path))["status"] == "DRAFT"
    assert logs(admin, product_id) == before


def test_stocktake_can_correct_legacy_stock_above_limit(login, stocked, settings):
    admin, product_id = login("admin"), stocked(0)
    connection = administrative_connection(settings["DB_SERVER"], settings["DB_DATABASE"])
    try:
        connection.execute("EXEC sys.sp_set_session_context @key=N'CampusStoreInventoryWrite', @value=1;")
        connection.execute("UPDATE dbo.Inventory SET Quantity=2000001 WHERE ProductID=?;", product_id)
    finally:
        connection.close()

    result(admin.send("PATCH", f"/inventory/{product_id}/quantity",
                      {"new_quantity": 1000000, "reason": "修正旧版超限库存"}))
    assert stock(settings, product_id) == 1000000
    entries = logs(admin, product_id)["items"]
    assert any(entry["change_type"] == "STOCKTAKE_OUT" and entry["change_quantity"] == -1000001
               and entry["before_quantity"] == 2000001 and entry["after_quantity"] == 1000000 for entry in entries)


def test_restock_draft_is_admin_only_and_validates_supplier(login):
    failure(login("staff").send("POST", "/purchases/restock", {"supplier_id": 1}), 403, "FORBIDDEN")
    failure(login("customer").send("POST", "/purchases/restock", {"supplier_id": 1}), 403, "FORBIDDEN")
    admin = login("admin")
    failure(admin.send("POST", "/purchases/restock", {}), 400, "INVALID_INPUT")
    failure(admin.send("POST", "/purchases/restock", {"supplier_id": "1"}), 400, "INVALID_INPUT")
    failure(admin.send("POST", "/purchases/restock", {"supplier_id": 999999999}), 409, "BUSINESS_RULE")
