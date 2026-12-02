# 订单并发与字段校验修正记录

执行日期：2026-11-07。环境为 Windows、SQL Server Express `17.0.1000.7`（`.\SQLEXPRESS`）、Python 3.14.2、
ODBC Driver 18、pytest 9.1.1、Playwright 1.64.0，浏览器验收使用本机 Microsoft Edge。
本目录补充最终版的修正证据，原 `results/app-test/`、各周冻结包和已有截图保持原样。

## 问题与修正

1. 原加购先在 Python 中读取明细数量，再计算并写回；在这两步之间，另一请求已保存的数量可能被覆盖。
   现在由 `app.AddCartItem` 在业务层事务内先以 `UPDLOCK,HOLDLOCK` 锁订单头，再读取最新明细数量并累加，
   最后复用 `app.WriteSaleItem`。普通明细修改也先锁同一订单头，因此读取、累加和写回之间不会插入其他明细修改。
   原账号级 `sp_getapplock` 继续用于防止多个并发加购新建多张购物车。
2. 原订单 PATCH 未检查字段白名单，未知字段被忽略且返回成功。现在只接受 `payment_method`、`discount_amount`、`remark`，
   任何未知字段均在打开业务事务前返回 400 `INVALID_INPUT`，同一请求中的合法字段也不写入。

加购的数量上限仍为 1000000，累加超限返回 400，原数量不变；现有明细保留原成交单价。新过程只接受当前账号拥有的未提交草稿。

## 回归证据

正式库及开发库原有数据保持不变，测试库已清理，旧截图和冻结提交目录未修改，核对结果见
[data-preservation.json](data-preservation.json)。

| 验证 | 实际结果 | 证据 |
| --- | --- | --- |
| 旧实现运行新增用例 | 23 项失败，证明回归可捕获原问题 | [before-fix.txt](before-fix.txt) |
| 修正后的针对性验证 | 48 项通过，93 项未选择 | [targeted-after-fix.txt](targeted-after-fix.txt) |
| 完整集成测试 | 347 项通过，0 失败 | [integration-output.txt](integration-output.txt)、[逐项 JSON](integration-results.json)、[JUnit](integration-junit.xml) |
| 实际浏览器验收 | 27 项通过，0 个未捕获 JavaScript 错误 | [browser-results.json](browser-results.json)、[输出](browser-output.txt) |
| 开发库只读回归 | 30 项通过，0 失败 | [final-regression.txt](final-regression.txt) |
| 重启后的本地服务 | 登录和商品查询 200；非法订单字段 400；已有订单不变 | [development-smoke.json](development-smoke.json) |

新增的 23 项用例位于 `tests/week7/test_api_v2.py`：

- 2 项受控并发：顾客加购进入数据库写入前，分别由另一顾客会话或店员会话把数量从 1 保存为 5，随后恢复加购。
  使用真实请求和 SQL Server；修正前最终数量为 2，修正后为 6，明细合计为 39.00。
- 21 项字段校验：管理员、店员、顾客分别提交 7 种未知或只读字段，同时混入合法备注和支付方式，均拒绝整次请求并保持订单不变。

测试数量从原 324 项增加为 347 项；`test_api_v2.py` 从 118 项增加为 141 项，其他测试模块数量不变。
集成测试和浏览器验收各使用随机测试库，结束后清理。本次新截图保存在独立的本地验证目录，没有替换仓库里的原截图。

## 复现

在仓库根目录运行，先确认 SQL Server 实例名。完整验证：

```powershell
$env:PYTEST_ADDOPTS = '--basetemp=instance/order-mutation-pytest-temp'
.\.venv\Scripts\python.exe -m tools.verify_week7 --server '.\SQLEXPRESS' --output 'instance/order-mutation-verification' --browser-executable 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
```

`--basetemp` 必须是专用于本次测试的临时目录；pytest 会清理该目录，不要指向业务文件目录。若已安装 Playwright Chromium，可省略 `--browser-executable`。

已有第七至九周开发库需补部署新过程，之后重启应用；此操作不删除订单、商品或库存数据：

```powershell
.\.venv\Scripts\python.exe -m tools.upgrade_week9 --server '.\SQLEXPRESS' --database CampusStoreDB_W7_Development
.\.venv\Scripts\python.exe -m app --port 5070
```

全新数据库仍按根 README 使用 `tools.prepare_week7` 创建，准备工具自动包含本次过程。不要在已有开发库上重跑建库工具。
