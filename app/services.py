"""业务层：身份、输入、业务规则和一整次操作的事务边界。"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from werkzeug.security import check_password_hash, generate_password_hash

from .errors import AppError

PAYMENTS = {"CASH", "WECHAT", "ALIPAY", "BANK_CARD"}


def require_role(user, *roles):
    if not user:
        raise AppError("AUTH_REQUIRED", "请先登录后继续。", 401)
    if user["role"] not in roles:
        raise AppError("FORBIDDEN", "当前角色没有执行此操作的权限。", 403)


def fields(data, allowed, required=()):
    if not isinstance(data, dict) or set(data) - set(allowed):
        raise AppError("INVALID_INPUT", "提交内容包含不支持的字段。")
    if set(required) - set(data):
        raise AppError("INVALID_INPUT", "请填写全部必填项。")
    return data


def utf16_length(value):
    # SQL Server 的 nvarchar 按 UTF-16 代码单元计长，emoji 占两个单位；孤立代理项无法编码，按非法输入处理。
    try:
        return len(value.encode("utf-16-le")) // 2
    except UnicodeEncodeError:
        return None


def text(value, name, maximum, required=False):
    if value is None and not required:
        return None
    if not isinstance(value, str) or "\x00" in value:
        raise AppError("INVALID_INPUT", name + "格式或长度不正确。")
    value = value.strip()
    length = utf16_length(value)
    if length is None or length > maximum:
        raise AppError("INVALID_INPUT", name + "格式或长度不正确。")
    if required and not value:
        raise AppError("INVALID_INPUT", "请填写" + name + "。")
    return value or None


def integer(value, name, minimum=1, maximum=9223372036854775807):
    if type(value) is not int or not minimum <= value <= maximum:
        raise AppError("INVALID_INPUT", name + "必须是规定范围内的整数。")
    return value


def query_integer(value, name, maximum=1000000, *, minimum=1):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,18}", value):
        raise AppError("INVALID_INPUT", name + "格式不正确。")
    return integer(int(value), name, minimum, maximum)


def point_page(query):
    limit = query_integer(query.get("limit", "20"), "每页数量", 100)
    offset = query_integer(query.get("offset", "0"), "起始位置", minimum=0)
    return limit, offset


def money(value, name, maximum="99999999.99"):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise AppError("INVALID_INPUT", name + "必须是金额。")
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount < 0 or amount > Decimal(maximum) or amount != amount.quantize(Decimal(".01")):
            raise ValueError()
        return amount.quantize(Decimal(".01"))
    except (InvalidOperation, ValueError):
        raise AppError("INVALID_INPUT", name + "必须是不小于零、最多两位小数的有效金额。") from None


def query_date(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise AppError("INVALID_INPUT", name + "格式不正确，应为 YYYY-MM-DD。")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise AppError("INVALID_INPUT", name + "不是有效日期。") from None


def search_pattern(value):
    value = text(value, "搜索内容", 100) or ""
    return "%" + value.replace("[", "[[]").replace("%", "[%]").replace("_", "[_]") + "%"


def active_user(user):
    if not user or not user["status"]:
        return False
    if user["role"] == "CUSTOMER":
        return True
    return bool(user["employee_status"] and user["employee_role"] == {"ADMIN": "ADMIN", "STAFF": "CASHIER"}.get(user["role"]))


def public_user(user):
    return {key: user[key] for key in ("user_id", "username", "display_name", "role")}


class AuthService:
    def __init__(self, repository):
        self.repository = repository
        self.dummy_hash = generate_password_hash("not-a-real-account")

    def authenticate(self, data):
        fields(data, {"username", "password"}, {"username", "password"})
        username = text(data["username"], "用户名", 40, True)
        password = data["password"]
        if not isinstance(password, str) or utf16_length(password) is None or not 1 <= len(password) <= 128:
            raise AppError("INVALID_INPUT", "密码长度不正确。")
        user = self.repository.by_username(username)
        valid = check_password_hash(user["password_hash"] if user else self.dummy_hash, password)
        if not valid or not active_user(user):
            raise AppError("AUTH_FAILED", "用户名或密码不正确。", 401)
        return user

    def session_user(self, user_id):
        user = self.repository.by_id(user_id)
        return user if active_user(user) else None


class StoreService:
    def __init__(self, repository, settings):
        self.repository = repository
        self.settings = settings

    def categories(self, user):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        with self.repository.transaction(user) as connection:
            return self.repository.categories(connection)

    def products(self, user, query):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        status = query.get("status", "1" if user["role"] == "CUSTOMER" else "all")
        if status not in {"all", "0", "1"} or (user["role"] == "CUSTOMER" and status != "1"):
            raise AppError("INVALID_INPUT", "商品状态筛选不正确。")
        category = query.get("category_id", "")
        category_id = query_integer(category, "分类") if category else 0
        page = query_integer(query.get("page", "1"), "页码")
        limit = query_integer(query.get("page_size", "20"), "每页数量", 100)
        pattern = search_pattern(query.get("q", ""))
        with self.repository.transaction(user) as connection:
            result = self.repository.products(connection, pattern, -1 if status == "all" else int(status), limit, (page - 1) * limit, category_id)
        return {**result, "page": page, "page_size": limit}

    def product_data(self, data):
        allowed = {"sku", "barcode", "product_name", "category_id", "specification", "unit", "sale_price", "status"}
        fields(data, allowed, {"sku", "product_name", "category_id", "sale_price"})
        sku = text(data["sku"], "商品编号", 30, True)
        barcode = text(data.get("barcode"), "条码", 32)
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", sku) or (barcode and not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", barcode)):
            raise AppError("INVALID_INPUT", "商品编号和条码仅支持字母、数字、下划线及短横线。")
        return {
            "sku": sku, "barcode": barcode,
            "product_name": text(data["product_name"], "商品名称", 100, True),
            "category_id": integer(data["category_id"], "分类"),
            "specification": text(data.get("specification"), "规格", 100),
            "unit": text(data.get("unit", "件"), "单位", 20, True),
            "sale_price": money(data["sale_price"], "售价"),
            "status": integer(data.get("status", 1), "商品状态", 0, 1),
        }

    def create_product(self, user, data):
        require_role(user, "ADMIN")
        data = self.product_data(data)
        with self.repository.transaction(user) as connection:
            product_id = self.repository.create_product(connection, data)
            return self.repository.product(connection, product_id)

    def update_product(self, user, product_id, data):
        require_role(user, "ADMIN")
        data = self.product_data(data)
        with self.repository.transaction(user) as connection:
            if not self.repository.product(connection, product_id):
                raise AppError("NOT_FOUND", "商品不存在。", 404)
            self.repository.update_product(connection, product_id, data)
            return self.repository.product(connection, product_id)

    def delete_product(self, user, product_id):
        require_role(user, "ADMIN")
        with self.repository.transaction(user) as connection:
            self.repository.delete_product(connection, product_id)

    def inventory(self, user, query):
        require_role(user, "ADMIN", "STAFF")
        status = query.get("stock_status", "")
        if status not in {"", "NORMAL", "LOW_STOCK", "OUT_OF_STOCK"}:
            raise AppError("INVALID_INPUT", "库存状态不正确。")
        with self.repository.transaction(user) as connection:
            return self.repository.inventory(connection, search_pattern(query.get("q", "")), status)

    def update_minimum(self, user, product_id, data):
        require_role(user, "ADMIN")
        fields(data, {"min_quantity"}, {"min_quantity"})
        minimum = integer(data["min_quantity"], "库存预警下限", 0, 1000000)
        with self.repository.transaction(user) as connection:
            if not self.repository.product(connection, product_id):
                raise AppError("NOT_FOUND", "商品不存在。", 404)
            self.repository.update_minimum(connection, product_id, minimum)
        return {"product_id": product_id, "min_quantity": minimum}

    def adjust_inventory(self, user, product_id, data):
        require_role(user, "ADMIN")
        fields(data, {"new_quantity", "reason"}, {"new_quantity", "reason"})
        quantity = integer(data["new_quantity"], "库存数量", 0, 1000000)
        reason = text(data["reason"], "调整原因", 255, True)
        with self.repository.transaction(user) as connection:
            if not self.repository.product(connection, product_id):
                raise AppError("NOT_FOUND", "商品不存在。", 404)
            return self.repository.adjust_inventory(connection, product_id, quantity, reason)

    def inventory_logs(self, user, product_id, query):
        require_role(user, "ADMIN")
        page = query_integer(query.get("page", "1"), "页码")
        limit = query_integer(query.get("page_size", "20"), "每页数量", 100)
        with self.repository.transaction(user) as connection:
            if not self.repository.product(connection, product_id):
                raise AppError("NOT_FOUND", "商品不存在。", 404)
            result = self.repository.inventory_logs(connection, product_id, limit, (page - 1) * limit)
        return {**result, "page": page, "page_size": limit}

    def point_members(self, user, query):
        require_role(user, "ADMIN")
        limit, offset = point_page(query)
        pattern = search_pattern(query.get("q", ""))
        with self.repository.transaction(user) as connection:
            return self.repository.point_members(connection, pattern, limit, offset)

    def points(self, user, query, user_id=None):
        if user_id is None:
            require_role(user, "CUSTOMER")
            user_id = user["user_id"]
        else:
            require_role(user, "ADMIN")
        limit, offset = point_page(query)
        with self.repository.transaction(user) as connection:
            account = self.repository.points(connection, user_id, limit, offset)
            if not account:
                raise AppError("NOT_FOUND", "会员不存在或已停用。", 404)
            return account

    def adjust_points(self, user, user_id, data):
        require_role(user, "ADMIN")
        required = {"change", "reason", "request_id"}
        fields(data, required, required)
        change = integer(data["change"], "积分变动", -2147483647, 2147483647)
        if not change:
            raise AppError("INVALID_INPUT", "积分变动不能为零。")
        reason = text(data["reason"], "调整原因", 100, True)
        request_id = data["request_id"]
        if not isinstance(request_id, str) or not re.fullmatch(
            r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", request_id
        ):
            raise AppError("INVALID_INPUT", "请提供有效的积分调整请求编号。")
        with self.repository.transaction(user) as connection:
            return self.repository.adjust_points(connection, user_id, change, reason, request_id)

    def orders(self, user, query):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        status = query.get("status", "")
        if status not in {"", "DRAFT", "COMPLETED", "CANCELLED"}:
            raise AppError("INVALID_INPUT", "订单状态不正确。")
        pending = query.get("pending")
        if pending not in {None, "1"}:
            raise AppError("INVALID_INPUT", "待受理筛选不正确。")
        page = query_integer(query.get("page", "1"), "页码")
        limit = query_integer(query.get("page_size", "20"), "每页数量", 100)
        with self.repository.transaction(user) as connection:
            result = self.repository.orders(connection, search_pattern(query.get("q", "")), status,
                                            limit, (page - 1) * limit, pending == "1")
        return {**result, "page": page, "page_size": limit}

    def order(self, user, sale_id):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        with self.repository.transaction(user) as connection:
            order = self.repository.order(connection, sale_id)
            if not order:
                raise AppError("NOT_FOUND", "订单不存在或当前账号无法访问。", 404)
            return order

    def draft(self, connection, sale_id):
        order = self.repository.order(connection, sale_id)
        if not order:
            raise AppError("NOT_FOUND", "订单不存在或当前账号无法访问。", 404)
        if order["status"] != "DRAFT":
            raise AppError("BUSINESS_RULE", "只有草稿订单允许此操作。", 409)
        return order

    def item_data(self, user, data, creating):
        allowed = {"quantity", "unit_price"} | ({"product_id"} if creating else set())
        fields(data, allowed, {"quantity"} | ({"product_id"} if creating else set()))
        quantity = integer(data["quantity"], "数量", 1, 1000000)
        price = None
        if "unit_price" in data:
            require_role(user, "ADMIN", "STAFF")
            price = money(data["unit_price"], "成交单价")
        return integer(data["product_id"], "商品") if creating else None, quantity, price

    def responsible_employee(self, connection, user):
        if user["role"] != "CUSTOMER":
            return user["employee_id"]
        cashier = self.repository.cashier(connection, self.settings["DEFAULT_CASHIER_NO"])
        if not cashier:
            raise AppError("BUSINESS_RULE", "暂无可受理订单的店员，请稍后重试。", 409)
        return cashier["employee_id"]

    def create_order(self, user, data):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        fields(data, {"payment_method", "remark", "items"})
        payment = data.get("payment_method", "CASH")
        if not isinstance(payment, str) or payment not in PAYMENTS:
            raise AppError("INVALID_INPUT", "请选择有效支付方式。")
        remark = text(data.get("remark"), "备注", 255)
        items = data.get("items", [])
        if not isinstance(items, list) or len(items) > 100:
            raise AppError("INVALID_INPUT", "订单明细必须是最多100项的列表。")
        clean_items = [self.item_data(user, item, True) for item in items]
        with self.repository.transaction(user) as connection:
            employee_id = self.responsible_employee(connection, user)
            sale_id = self.repository.create_order(connection, employee_id, payment, remark)
            for product_id, quantity, price in clean_items:
                self.repository.write_item(connection, sale_id, product_id, quantity, price)
            return self.repository.order(connection, sale_id)

    @staticmethod
    def payment_value(payment):
        if not isinstance(payment, str) or payment not in PAYMENTS:
            raise AppError("INVALID_INPUT", "请选择有效支付方式。")
        return payment

    def update_order(self, user, sale_id, data):
        # 折扣由数据库函数 dbo.fn_DiscountRate 按会员身份和订单金额计算，不接受人工填写的优惠金额。
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        fields(data, {"payment_method", "remark"})
        payment = self.payment_value(data["payment_method"]) if "payment_method" in data else None
        remark = text(data.get("remark"), "备注", 255)
        with self.repository.transaction(user) as connection:
            self.repository.update_order(connection, sale_id, payment, remark,
                                         keep_payment="payment_method" not in data, keep_remark="remark" not in data)
            return self.repository.order(connection, sale_id)

    def submit_order(self, user, sale_id):
        require_role(user, "CUSTOMER")
        with self.repository.transaction(user) as connection:
            outcome = self.repository.submit_sale(connection, sale_id)
            return {"submitted": bool(outcome["submitted"]), "price_changed": bool(outcome["price_changed"]),
                    "order": self.repository.order(connection, sale_id)}

    def settle_order(self, user, sale_id, data):
        require_role(user, "ADMIN", "STAFF")
        fields(data, {"payment_method"})
        with self.repository.transaction(user) as connection:
            self.draft(connection, sale_id)
            if data:
                self.repository.update_order(connection, sale_id, self.payment_value(data["payment_method"]),
                                             None, keep_remark=True)
            # dbo.usp_CompleteOrder 在同一事务内完成扣库存、写流水、计算折扣、结算与会员积分入账。
            self.repository.settle_sale(connection, sale_id)
            return self.repository.order(connection, sale_id)

    def add_to_cart(self, user, data):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        fields(data, {"product_id", "quantity"}, {"product_id", "quantity"})
        product_id = integer(data["product_id"], "商品")
        quantity = integer(data["quantity"], "数量", 1, 1000000)
        with self.repository.transaction(user) as connection:
            # 同一用户的并发加购串行执行，避免同时新建多张草稿。
            if not self.repository.lock_cart(connection, user["user_id"]):
                raise AppError("TRANSACTION_FAILED", "操作因并发冲突未生效，请稍后重试。", 409)
            current = self.repository.current_draft(connection, user["user_id"])
            if current:
                sale_id = current["sale_id"]
            else:
                sale_id = self.repository.create_order(
                    connection, self.responsible_employee(connection, user), "CASH", None)
            self.repository.add_cart_item(connection, sale_id, product_id, quantity)
            return self.repository.order(connection, sale_id)

    def write_item(self, user, sale_id, data, item_id=None):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        product_id, quantity, price = self.item_data(user, data, item_id is None)
        with self.repository.transaction(user) as connection:
            self.draft(connection, sale_id)
            self.repository.write_item(connection, sale_id, product_id, quantity, price, item_id)
            return self.repository.order(connection, sale_id)

    def delete_item(self, user, sale_id, item_id):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        with self.repository.transaction(user) as connection:
            self.draft(connection, sale_id)
            self.repository.delete_item(connection, sale_id, item_id)

    def cancel_order(self, user, sale_id):
        require_role(user, "ADMIN", "STAFF", "CUSTOMER")
        with self.repository.transaction(user) as connection:
            self.draft(connection, sale_id)
            self.repository.cancel_order(connection, sale_id)

    def reports(self, user, query):
        # 默认统计最近 30 天（含今天）；开始、结束日期都包含当天，最多一年。
        require_role(user, "ADMIN", "STAFF")
        end = query_date(query["end"], "结束日期") if query.get("end") else date.today()
        start = (query_date(query["start"], "开始日期") if query.get("start")
                 else date.fromordinal(max(1, end.toordinal() - 29)))
        if start > end:
            raise AppError("INVALID_INPUT", "开始日期不能晚于结束日期。")
        if (end - start).days > 365:
            raise AppError("INVALID_INPUT", "统计范围最多一年。")
        with self.repository.transaction(user) as connection:
            result = {"start_date": start.isoformat(), "end_date": end.isoformat(),
                      "summary": self.repository.sales_summary(connection, start, end),
                      "daily_sales": self.repository.daily_sales(connection, start, end),
                      "product_sales": self.repository.product_sales(connection, start, end)}
            if user["role"] == "ADMIN":
                result["supplier_purchases"] = self.repository.supplier_purchases(connection)
            return result

    def suppliers(self, user):
        require_role(user, "ADMIN")
        with self.repository.transaction(user) as connection:
            return self.repository.suppliers(connection)

    def purchases(self, user):
        require_role(user, "ADMIN")
        with self.repository.transaction(user) as connection:
            return self.repository.purchases(connection)

    def purchase(self, user, purchase_id):
        require_role(user, "ADMIN")
        with self.repository.transaction(user) as connection:
            order = self.repository.purchase(connection, purchase_id)
            if not order:
                raise AppError("NOT_FOUND", "采购单不存在。", 404)
            return order

    def purchase_item_data(self, data, creating=True):
        fields(data, {"quantity", "unit_cost"} | ({"product_id"} if creating else set()),
               {"quantity", "unit_cost"} | ({"product_id"} if creating else set()))
        return (integer(data["product_id"], "商品") if creating else None,
                integer(data["quantity"], "采购数量", 1, 1000000),
                money(data["unit_cost"], "采购进价"))

    def create_purchase(self, user, data):
        require_role(user, "ADMIN")
        fields(data, {"supplier_id", "items"}, {"supplier_id"})
        supplier_id = integer(data["supplier_id"], "供应商")
        items = data.get("items", [])
        if not isinstance(items, list) or len(items) > 100:
            raise AppError("INVALID_INPUT", "采购明细最多100项。")
        clean_items = [self.purchase_item_data(item) for item in items]
        with self.repository.transaction(user) as connection:
            purchase_id = self.repository.create_purchase(connection, supplier_id)
            for product_id, quantity, unit_cost in clean_items:
                self.repository.write_purchase_item(connection, purchase_id, product_id, quantity, unit_cost)
            return self.repository.purchase(connection, purchase_id)

    def create_restock(self, user, data):
        # 补货量由 dbo.fn_RestockQuantity 计算，补货单由 dbo.usp_CreateRestockOrder 生成（采购草稿，不改库存）。
        require_role(user, "ADMIN")
        fields(data, {"supplier_id"}, {"supplier_id"})
        supplier_id = integer(data["supplier_id"], "供应商")
        with self.repository.transaction(user) as connection:
            purchase_id = self.repository.create_restock(connection, supplier_id)
            return self.repository.purchase(connection, purchase_id)

    def confirm_purchase(self, user, purchase_id):
        require_role(user, "ADMIN")
        with self.repository.transaction(user) as connection:
            order = self.repository.purchase(connection, purchase_id)
            if not order:
                raise AppError("NOT_FOUND", "采购单不存在。", 404)
            if order["status"] != "DRAFT":
                raise AppError("BUSINESS_RULE", "只有草稿采购单可以确认入库。", 409)
            self.repository.confirm_purchase(connection, purchase_id)
            return self.repository.purchase(connection, purchase_id)

    def purchase_draft(self, connection, purchase_id):
        order = self.repository.purchase(connection, purchase_id)
        if not order:
            raise AppError("NOT_FOUND", "采购单不存在。", 404)
        if order["status"] != "DRAFT":
            raise AppError("BUSINESS_RULE", "只有草稿采购单可以修改。", 409)
        return order

    def write_purchase_item(self, user, purchase_id, data, item_id=None):
        require_role(user, "ADMIN")
        product_id, quantity, unit_cost = self.purchase_item_data(data, item_id is None)
        with self.repository.transaction(user) as connection:
            self.purchase_draft(connection, purchase_id)
            self.repository.write_purchase_item(connection, purchase_id, product_id, quantity, unit_cost, item_id)
            return self.repository.purchase(connection, purchase_id)

    def delete_purchase_item(self, user, purchase_id, item_id):
        require_role(user, "ADMIN")
        with self.repository.transaction(user) as connection:
            self.purchase_draft(connection, purchase_id)
            self.repository.delete_purchase_item(connection, purchase_id, item_id)

    def cancel_purchase(self, user, purchase_id):
        require_role(user, "ADMIN")
        with self.repository.transaction(user) as connection:
            self.purchase_draft(connection, purchase_id)
            self.repository.cancel_purchase(connection, purchase_id)
            return self.repository.purchase(connection, purchase_id)
