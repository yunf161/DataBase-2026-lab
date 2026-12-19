"""数据访问层：SQL 只出现在此层和数据库脚本；用户数据均通过 ? 绑定。"""
from .database import one, records

PRODUCT_FIELDS = """
product_id,sku,barcode,product_name,category_id,category_name,specification,
unit,sale_price,status,quantity,updated_at
"""
USER_QUERY = """
SELECT u.UserID AS user_id,u.Username AS username,u.PasswordHash AS password_hash,
 u.DisplayName AS display_name,u.RoleName AS role,u.EmployeeID AS employee_id,
 u.Status AS status,e.Status AS employee_status,e.RoleName AS employee_role
FROM app.AppUser u LEFT JOIN dbo.Employee e ON e.EmployeeID=u.EmployeeID
"""


def order_record(record):
    """折扣率是 decimal(5,4)，与普通金额的两位小数不同；在订单边界显式保留四位。"""
    if record is not None and record.get("discount_rate") is not None:
        record["discount_rate"] = format(record["discount_rate"], ".4f")
    return record


class AuthRepository:
    def __init__(self, database):
        self.database = database

    def by_username(self, username):
        with self.database.transaction("AUTH") as connection:
            return one(connection, USER_QUERY + " WHERE u.Username=?;", username)

    def by_id(self, user_id):
        with self.database.transaction("AUTH") as connection:
            return one(connection, USER_QUERY + " WHERE u.UserID=?;", user_id)


class StoreRepository:
    def __init__(self, database):
        self.database = database

    def transaction(self, user):
        return self.database.transaction(user["role"], user["user_id"])

    def products(self, connection, pattern, status, limit, offset, category_id=0):
        where = """ FROM app.v_Catalog
            WHERE (product_name LIKE ? OR sku LIKE ?) AND (?=-1 OR status=?)
            AND (?=0 OR category_id IN (SELECT member_id FROM app.v_CategoryScope WHERE category_id=?)) """
        total = one(connection, "SELECT COUNT(*) AS total" + where,
                    pattern, pattern, status, status, category_id, category_id)["total"]
        result = records(
            connection, "SELECT " + PRODUCT_FIELDS + where +
            " ORDER BY product_id OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;",
            pattern, pattern, status, status, category_id, category_id, offset, limit,
        )
        return {"items": result, "total": total}

    def product(self, connection, product_id):
        return one(connection, "SELECT " + PRODUCT_FIELDS + " FROM app.v_Catalog WHERE product_id=?;", product_id)

    def categories(self, connection):
        return records(connection, "SELECT category_id,category_name FROM app.v_Categories ORDER BY category_id;")

    def create_product(self, connection, data):
        return one(connection, """
          INSERT dbo.Product(SKU,Barcode,ProductName,CategoryID,Specification,Unit,SalePrice,Status)
          VALUES(?,?,?,?,?,?,?,?);
          SELECT CONVERT(bigint,SCOPE_IDENTITY()) AS product_id;
        """, data["sku"], data["barcode"], data["product_name"], data["category_id"],
           data["specification"], data["unit"], data["sale_price"], data["status"])["product_id"]

    def update_product(self, connection, product_id, data):
        connection.execute("""
          UPDATE dbo.Product SET SKU=?,Barcode=?,ProductName=?,CategoryID=?,Specification=?,
            Unit=?,SalePrice=?,Status=? WHERE ProductID=?;
        """, data["sku"], data["barcode"], data["product_name"], data["category_id"],
           data["specification"], data["unit"], data["sale_price"], data["status"], product_id)

    def delete_product(self, connection, product_id):
        connection.execute("EXEC app.DeleteUnusedProduct @ProductID=?;", product_id)

    def inventory(self, connection, pattern, stock_status):
        return records(connection, """
          SELECT product_id,sku,product_name,category_name,quantity,min_quantity,stock_status
          FROM app.v_Inventory WHERE (product_name LIKE ? OR sku LIKE ?)
           AND (?='' OR stock_status=?) ORDER BY product_id;
        """, pattern, pattern, stock_status, stock_status)

    def update_minimum(self, connection, product_id, minimum):
        connection.execute("UPDATE dbo.Inventory SET MinQuantity=? WHERE ProductID=?;", minimum, product_id)

    def point_members(self, connection, pattern, limit, offset):
        where = " FROM app.v_PointMembers WHERE username LIKE ? OR display_name LIKE ? "
        total = one(connection, "SELECT COUNT(*) AS total" + where, pattern, pattern)["total"]
        items = records(connection, "SELECT user_id,username,display_name,balance" + where +
                        "ORDER BY user_id OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;",
                        pattern, pattern, offset, limit)
        return {"items": items, "total": total}

    def points(self, connection, user_id, limit, offset):
        # 查询期间保持该会员账户的读锁，避免并发记账导致余额与最新流水不一致。
        account = one(connection, """
            SELECT user_id,username,display_name,balance FROM app.v_PointMembers WITH (HOLDLOCK)
            WHERE user_id=?;
        """, user_id)
        if not account:
            return None
        where = " FROM app.v_PointEntries WHERE user_id=? "
        account["total"] = one(connection, "SELECT COUNT(*) AS total" + where, user_id)["total"]
        account["entries"] = records(connection,
            "SELECT entry_id,kind,[change],balance_after,sale_no,reason,created_at" + where +
            "ORDER BY entry_id DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;", user_id, offset, limit)
        return account

    def adjust_points(self, connection, user_id, change, reason, request_id):
        return one(connection, """
            EXEC app.AdjustMemberPoints @UserID=?,@Change=?,@Reason=?,@RequestID=?;
        """, user_id, change, reason, request_id)

    def orders(self, connection, pattern, status, limit, offset, pending=False):
        where = """ FROM app.v_OrderAccess WHERE sale_no LIKE ? AND (?='' OR status=?)
            AND (?=0 OR (status='DRAFT' AND submitted_at IS NOT NULL)) """
        total = one(connection, "SELECT COUNT(*) AS total" + where, pattern, status, status, int(pending))["total"]
        data = [order_record(row) for row in records(connection, "SELECT *" + where +
                "ORDER BY sale_id DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;",
                pattern, status, status, int(pending), offset, limit)]
        return {"items": data, "total": total}

    def lock_cart(self, connection, user_id):
        return one(connection, """
            DECLARE @result int;
            EXEC @result=sys.sp_getapplock @Resource=?,@LockMode=N'Exclusive',
                 @LockOwner=N'Transaction',@LockTimeout=10000;
            SELECT @result AS result;
        """, "cart:" + str(user_id))["result"] >= 0

    def current_draft(self, connection, user_id):
        return order_record(one(connection, """
            SELECT TOP 1 * FROM app.v_OrderAccess
            WHERE owner_user_id=? AND status='DRAFT' AND submitted_at IS NULL
            ORDER BY sale_id DESC;
        """, user_id))

    def order(self, connection, sale_id):
        order = order_record(one(connection, "SELECT * FROM app.v_OrderAccess WHERE sale_id=?;", sale_id))
        if order:
            order["items"] = records(connection,
                "SELECT * FROM app.v_OrderItems WHERE sale_id=? ORDER BY item_id;", sale_id)
        return order

    def cashier(self, connection, employee_no):
        return one(connection, "SELECT employee_id FROM app.v_Cashiers WHERE employee_no=?;", employee_no)

    def create_order(self, connection, employee_id, payment_method, remark):
        return one(connection,
            "EXEC app.CreateSaleDraft @EmployeeID=?,@PaymentMethod=?,@Remark=?;",
            employee_id, payment_method, remark)["sale_id"]

    def write_item(self, connection, sale_id, product_id, quantity, unit_price=None, item_id=None):
        return one(connection, """
            EXEC app.WriteSaleItem @SaleID=?,@ProductID=?,@Quantity=?,@UnitPrice=?,@SaleItemID=?;
        """, sale_id, product_id, quantity, unit_price, item_id)["item_id"]

    def delete_item(self, connection, sale_id, item_id):
        connection.execute("EXEC app.DeleteSaleItem @SaleID=?,@SaleItemID=?;", sale_id, item_id)

    def add_cart_item(self, connection, sale_id, product_id, quantity):
        return one(connection,
                   "EXEC app.AddCartItem @SaleID=?,@ProductID=?,@Quantity=?;",
                   sale_id, product_id, quantity)["item_id"]

    def update_order(self, connection, sale_id, payment, remark, *, keep_payment=False, keep_remark=False):
        connection.execute(
            "EXEC app.UpdateSaleDraft @SaleID=?,@PaymentMethod=?,@Remark=?,@KeepPayment=?,@KeepRemark=?;",
            sale_id, payment, remark, keep_payment, keep_remark,
        )

    def cancel_order(self, connection, sale_id):
        connection.execute("EXEC app.CancelSaleDraft @SaleID=?;", sale_id)

    def submit_sale(self, connection, sale_id):
        return one(connection, "EXEC app.SubmitSale @SaleID=?;", sale_id)

    def settle_sale(self, connection, sale_id):
        return one(connection, "EXEC app.SettleSale @SaleID=?;", sale_id)

    def adjust_inventory(self, connection, product_id, new_quantity, reason):
        return one(connection, "EXEC app.AdjustInventory @ProductID=?,@NewQuantity=?,@Reason=?;",
                   product_id, new_quantity, reason)

    def inventory_logs(self, connection, product_id, limit, offset):
        where = " FROM app.v_InventoryLog WHERE product_id=? "
        total = one(connection, "SELECT COUNT(*) AS total" + where, product_id)["total"]
        data = records(connection, "SELECT *" + where +
                       "ORDER BY log_id DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;", product_id, offset, limit)
        return {"items": data, "total": total}

    def sales_summary(self, connection, start, end):
        # 过程返回两个结果集（区间汇总、商品明细），这里只取第一个；商品明细由 product_sales 带排名查询。
        return one(connection, "EXEC dbo.usp_SalesStatistics @StartDate=?,@EndDate=?;", start, end)

    def daily_sales(self, connection, start, end):
        return records(connection, """
            SELECT sale_date,order_count,original_amount,discount_amount,sales_amount,
                   cumulative_amount,moving_avg_3d,window_days
            FROM app.fn_DailySalesTrend(?,?) ORDER BY sale_date DESC;""", start, end)

    def product_sales(self, connection, start, end):
        return records(connection, """
            SELECT product_id,sku,product_name,category_name,sold_quantity,sales_amount,order_count,
                   sales_rank,dense_sales_rank,row_no
            FROM app.fn_ProductSalesRank(?,?) ORDER BY row_no;""", start, end)

    def supplier_purchases(self, connection):
        return records(connection, """
            SELECT supplier_id,supplier_code,supplier_name,received_count,purchase_amount
            FROM app.v_SupplierPurchases ORDER BY purchase_amount DESC,supplier_id;""")

    def suppliers(self, connection):
        return records(connection, "SELECT supplier_id,supplier_code,supplier_name FROM app.v_Suppliers ORDER BY supplier_id;")

    def purchases(self, connection):
        return records(connection, "SELECT * FROM app.v_PurchaseOrders ORDER BY purchase_id DESC;")

    def purchase(self, connection, purchase_id):
        order = one(connection, "SELECT * FROM app.v_PurchaseOrders WHERE purchase_id=?;", purchase_id)
        if order:
            order["items"] = records(connection,
                "SELECT * FROM app.v_PurchaseItems WHERE purchase_id=? ORDER BY item_id;", purchase_id)
        return order

    def create_purchase(self, connection, supplier_id):
        return one(connection, "EXEC app.CreatePurchaseDraft @SupplierID=?;", supplier_id)["purchase_id"]

    def write_purchase_item(self, connection, purchase_id, product_id, quantity, unit_cost, item_id=None):
        return one(connection, """
            EXEC app.WritePurchaseItem @PurchaseID=?,@ProductID=?,@Quantity=?,@UnitCost=?,@PurchaseItemID=?;
        """, purchase_id, product_id, quantity, unit_cost, item_id)["item_id"]

    def create_restock(self, connection, supplier_id):
        return one(connection, "EXEC app.CreateRestockDraft @SupplierID=?;", supplier_id)["purchase_id"]

    def confirm_purchase(self, connection, purchase_id):
        connection.execute("EXEC app.ConfirmPurchase @PurchaseID=?;", purchase_id)

    def delete_purchase_item(self, connection, purchase_id, item_id):
        connection.execute("EXEC app.DeletePurchaseItem @PurchaseID=?,@PurchaseItemID=?;", purchase_id, item_id)

    def cancel_purchase(self, connection, purchase_id):
        connection.execute("EXEC app.CancelPurchaseDraft @PurchaseID=?;", purchase_id)
