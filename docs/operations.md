# 运行参考与限制

[快速启动和验证步骤](../README.md) · [用户操作手册](user-manual.md) · [数据库部署顺序](../database/README.md)

## 历史验证环境

**实际验证环境**（2026-11-04，来自 [coursework/phase2/results/doctor.txt](../coursework/phase2/results/doctor.txt) 和 [requirements-lock.txt](../requirements-lock.txt)）：

| 项目 | 版本 |
| --- | --- |
| 操作系统 | Windows x64 |
| 数据库 | SQL Server 2025 Developer，默认实例（`MSSQLSERVER`），产品版本 17.0.1000.7，服务器名写 `"."` |
| Python | 3.13.12 |
| ODBC 驱动 | ODBC Driver 18 for SQL Server |
| 主要依赖 | Flask 3.1.3、pyodbc 5.3.0、waitress 3.0.2、Werkzeug 3.1.9；开发/验收另有 pytest 9.1.1、playwright 1.64.0（共 19 个锁定包） |
| 命令行工具 | sqlcmd 17.0.1000.7（`-No` 参数可用） |

**SQL Server Express 也适用**，只是服务器名不同：Express 通常是命名实例 `.\SQLEXPRESS`，所有工具的 `--server` 参数改成它即可（工具默认值就是 `.\SQLEXPRESS`）。第 7 周曾在 SQL Server Express + Python 3.14.2 上完成验证，详见[第七周验证记录](../coursework/phase2/design/application/verification.md)。本次目录重构后使用 Express 和 Python 3.14.2 复测，结果保存在项目本地的 `output/`。

要求：Python 3.10 或更高；运行工具的 Windows 账号需能连接实例并创建数据库（`dbcreator` 或 `sysadmin`）。命令行与 SSMS 要连接同一个实例。

## 一次查询和一次修改经过哪些层

### 查询：商品列表

```mermaid
sequenceDiagram
    participant P as 页面 app.js
    participant R as routes.py
    participant S as services.py
    participant D as repositories.py + database.py
    participant Q as SQL Server
    P->>R: GET /api/products?q=可乐&status=1&page=1
    R->>R: before_request：从会话取账号并重新核对状态
    R->>S: products(user, query)
    S->>S: 校验角色、status/category_id/page/page_size，转义搜索词中的 % _ [
    S->>D: transaction(user)：新连接，写入 WebUserID，EXECUTE AS USER 受限用户 WITH NO REVERT
    D->>Q: SELECT … FROM app.v_Catalog WHERE (product_name LIKE ? OR sku LIKE ?) … OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
    Q-->>D: 视图按 USER_NAME() 过滤（顾客只看到在售商品）
    D-->>S: 行 → 字典，提交并关闭连接
    S-->>R: items、total、page、page_size
    R-->>P: {"ok":true,"code":"OK","message":…,"data":…,"request_id":…}
    P->>P: HTML 转义后渲染表格
```

### 修改：店员结算订单

```mermaid
sequenceDiagram
    participant P as 页面 app.js
    participant R as routes.py
    participant S as services.py
    participant D as repositories.py + database.py
    participant Q as SQL Server
    P->>R: POST /api/orders/{id}/settle + X-CSRF-Token
    R->>R: 核对账号状态；校验 CSRF；路径编号范围
    R->>S: settle_order(user, id, body)
    S->>S: 角色必须是 ADMIN/STAFF；字段白名单（只接受支付方式）
    S->>D: 开启事务（EXECUTE AS WebStaff）
    D->>Q: 读订单（app.v_OrderAccess），必须是 DRAFT
    D->>Q: EXEC app.UpdateSaleDraft（可选：支付方式）
    D->>Q: EXEC app.SettleSale
    Q->>Q: 锁订单；顾客订单必须已提交；商品和分类须启用；记录结算员工
    Q->>Q: dbo.usp_CompleteOrder：按商品汇总、带库存条件扣减（受影响行数不足即库存不足）、写 SALE_OUT 流水、函数算折扣、状态改 COMPLETED
    D->>Q: 重新读取订单
    D-->>S: 全部成功才提交
    S-->>R: 已完成订单（含应付金额）
    R-->>P: 200 统一响应
    Note over D,Q: 任何一步异常：整个事务回滚；pyodbc 错误交给统一处理器，按错误号映射（如 51305 → BUSINESS_RULE 409）
```

## 已知限制

- **数据库连接身份**：应用连接本身仍使用运行者的 Windows 身份，再切换到受限用户（`EXECUTE AS USER … WITH NO REVERT`），没有配置独立的低权限 SQL 登录。切换到受限用户后业务代码无法回到 dbo，但这不等于已部署了最小权限的服务账号；正式部署需要专用的低权限连接身份。
- **范围**：没有真实支付（支付方式只是订单上的一个字段）、没有供应商和分类的维护界面（供应商只能查询，分类只能选择和筛选）、没有退货（`SALE_RETURN`、`PURCHASE_RETURN` 流水类型只是预留）、没有登录限流（可以无限次尝试密码）。
- **价格**：顾客提交订单后，价格按提交时确定，之后商品调价不再影响这张订单；提交前价格变化时需要顾客重新确认一次。库存在提交时只提示不预留，库存可能在提交与结算之间被别的订单用掉，结算时会被拒绝。
- **演示账号**：`admin`、`staff`、`customer`、`customer2` 和统一密码 `Campus2026!` 只用于本地课程演示，不能用于正式环境。服务只监听 `127.0.0.1`，没有 HTTPS，`SESSION_COOKIE_SECURE` 默认关闭。
- **脚本与环境**：`tools.doctor` 要在安装依赖之后才能运行。已有可用的 Chromium 时，可给 `tools.verify_application` 传入 `--browser-executable` 和浏览器可执行文件的绝对路径。
- **最终回归的数据范围**：`final_regression.sql` 在开发库上运行，该库只有 v0.1 的演示数据（3 张已完成订单、11 条流水）；应用测试产生的订单在已清理的随机测试库里，没有在开发库上积累。
