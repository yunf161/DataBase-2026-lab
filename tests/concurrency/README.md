# 第 13 周双会话实验操作手册

本实验在 SQL Server 的校园小卖部测试库上比较订单扣库存与补货入库同时执行的结果。A、B 执行业务，第三个连接 O 记录锁和等待。每轮的商品、单据、库存流水和审计均可按数据库主键追查。

## 准备数据库和三个窗口

1. 在已按项目 README 安装依赖的 Python 环境中，从仓库根目录执行下面的命令。在末尾找到“已保留测试库”，记下本次完整库名、实例名和时间。这里假设本地实例是 SQLEXPRESS，可替换为实际实例。

   ```powershell
   python -m tools.verify_database --server '.\SQLEXPRESS' --keep
   ```

2. 在 SSMS 中连接这个实例，开三个查询窗口并分别选中上一步生成的 `CampusStoreDB_W7_Test_…` 库。此后把对应 SQL 片段贴入原窗口执行，保证 A、B、O 各自沿用同一连接。先在 O 执行完整的 `00_setup.sql`，再在各窗口运行下面的查询，记录三个不同的 SPID 和环境。读取其他连接的锁信息需要相应的服务器状态查看权限。

   ```sql
   SELECT @@SPID AS SessionID, DB_NAME() AS DatabaseName, @@VERSION AS ServerVersion,
          s.transaction_isolation_level AS IsolationLevel,
          d.is_read_committed_snapshot_on AS RCSI
   FROM sys.dm_exec_sessions AS s CROSS JOIN sys.databases AS d
   WHERE s.session_id=@@SPID AND d.database_id=DB_ID();
   ```

3. 在下列各表的**每一行**开始前，在 O 执行完整的 `01_reset.sql`。它创建新的 P、Q，初始库存为 10、8。单商品销售单购 P×2，补货单订 P×5。双商品销售单购 P×2、Q×1，补货单订 P×5、Q×3。输出给出本轮两个商品的实际编号。可查询 `SELECT * FROM dbo.Week13Fixture` 获取单据编号。

4. 如表中写 A1，在指定的 `*_a.sql` 文件中只选中 `-- STEP A1` 到下一标记之前的内容，在 A 执行。B 同理。表中“观察”指等待的窗口保持执行，在 O 运行 `observe.sql`，再回到持锁窗口执行释放步骤。每轮两个连接返回后，在 O 执行 `SELECT * FROM dbo.Week13State`，核对终值和单据状态。

## 同一商品上的写入等待

使用 `wait_a.sql` 和 `wait_b.sql`。A 在外层事务中完成真实订单，此时本会话读到 8。B 调用入库过程并等待同一商品。A 的外层提交或回滚决定其订单、流水、审计及库存修改是否保留。

| 场景 | 依次执行 | 最终库存 P、Q | 销售单 / 补货单 |
| --- | --- | --- | --- |
| A 提交订单 | A1 → B1 等待 → 观察 → A2 提交 → B1 返回 | 13、8 | COMPLETED / RECEIVED |
| A 回滚订单 | A1 → B1 等待 → 观察 → A3 回滚 → B1 返回 | 15、8 | DRAFT / RECEIVED |

## 脏读、已提交读与可重复读

| 场景 | 脚本 | 依次执行及预期结果 |
| --- | --- | --- |
| 读未提交的入库 | `dirty_a.sql` / `dirty_b.sql` | A1 入库并暂停 → B1 用 READ UNCOMMITTED 读到 15 → A2 回滚 → B3 读到 10。补货单仍为 DRAFT。 |
| 只读已提交库存 | `dirty_a.sql` / `dirty_b.sql` | A1 → B2 用 READ COMMITTED 读取。RCSI 关闭时 B2 等待，此时观察后执行 A2，B2 返回 10。RCSI 开启时 B2 立即读到先前提交的 10，然后执行 A2。两种情况下 B3 都应读到 10。 |
| 同一事务中两次已提交读 | `repeat_a.sql` / `repeat_b.sql` | A1 第一次读到 10 → B1 入库并提交 → A3 第二次读到 15、提交。 |
| 同一事务中两次可重复读 | `repeat_a.sql` / `repeat_b.sql` | A2 用 REPEATABLE READ 读到 10 → B1 等待 → 观察 → A3 再读到 10、提交 → B1 入库完成，最终为 15。 |

RCSI 是数据库的“已提交读快照”选项。保持该库的原设置，将观察到的分支写入结果。最后一行能展示可重复读对已读取商品的保护。

## 反序造成死锁与按序改进

使用 `deadlock_a.sql` 和 `deadlock_b.sql`。暂停点位于真实的 `dbo.Inventory` 主键行。`dbo.Week13TouchInventory` 先取得该行的排他锁并更新其时间戳，A、B 随后调用真实订单或补货过程，一次性记账。B 在取得首把锁后还写入了补货单备注，可据此验证死锁受害者之前的写入已整体回滚。

| 场景 | 依次执行 | 核对结果 |
| --- | --- | --- |
| A 取 P→Q，B 取 Q→P | A1 持 P → B1 持 Q → A2 请求 Q，观察 A 等 B → B2 请求 P → 两端返回 | B 的优先级较低，返回错误 1205 且 `TranCount=0`。A 订单已完成，P=8、Q=7，有 2 条销售流水。B 补货单仍为 DRAFT、备注恢复 NULL、入库流水 0 条。 |
| 两端按 ProductID 升序取 P→Q | A3 持 P → B3 请求 P，观察 B 等 A → A4 取 Q 后完成销售并提交 → B3 返回 → B4 取 Q 后完成入库 | P=13、Q=10，销售单 COMPLETED、补货单 RECEIVED，各有 2 条流水。B 在 P 上等待期间并未持有 Q，A 可以完成事务。 |

P 在 Q 之前创建，因而本轮 P 的 ProductID 小于 Q。下图的箭头从请求锁的会话指向阻塞它的会话。

```mermaid
flowchart LR
    A["会话 A · 订单，持有 P"] -->|"请求 Q"| B["会话 B · 补货，持有 Q"]
    B -->|"请求 P"| A
```

保留 `observe.sql` 输出里的会话号、`blocking_session_id`、锁模式、资源、授予/等待状态，以及 B2 的错误号。SQL Server 解决死锁很快，即使来不及手动保存双向环，两笔取锁步骤、等待记录与 1205 结果也能复核原因。

## 两笔真实订单同时结算

在 O 运行 `business_setup.sql` 建立另一种初始库存为 10 的商品，以及两张各买 6 件的订单。在 A 执行 `business_a.sql` 的 A1，看到尚未提交的库存 4。然后在 B 执行 `business_b.sql` 的 B1，保持等待并在 O 观察。回到 A 执行 A2 提交。B 应返回库存不足错误 51305。在 O 运行 `business_verify.sql` 核对最终库存 4、成功销售单 1 张、保留草稿 1 张、出库流水与扣减审计各 1 条。

## 回收连接与测试库

每轮结束后可用 `SELECT @@SPID, @@TRANCOUNT, XACT_STATE()` 确认 A、B 事务数为 0。如中途取消，先取消仍在等待的查询，待窗口恢复后分别在 A、B 执行 `99_cleanup.sql`，回滚未结束的事务，并恢复 READ COMMITTED。随后可重置开始下一轮。

保留证据后，关闭三个测试库连接。在 SSMS 对象资源管理器里用实例名和“已保留测试库”消息核对本次唯一的完整随机库名，再右键这个库执行“删除”。手动重置生成的历史单据与流水将随测试库一起回收。

要自动执行整套第 13 周实验，在已配置的同一 Python 环境运行 `python -m tools.verify_concurrency --server '.\SQLEXPRESS'`。该命令自建并回收另一份随机测试库，在 `output/concurrency` 保存实际运行证据。
