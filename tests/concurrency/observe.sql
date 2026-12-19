/* 在第三个窗口、等待仍然存在时执行。A/B 脚本将连接分别标为 W13A/W13B。
   保存会话、阻塞链、KEY/PAGE/OBJECT/XACT 等资源及 GRANT/WAIT/CONVERT 状态。
   DMV 需有查看这两个会话的权限，可由实验管理员在观察窗口执行。 */
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' THROW 51900,N'请选择正在实验的测试库',1;
DECLARE @sessions TABLE (session_id int PRIMARY KEY, role_name char(1));
INSERT @sessions
-- B 在当前批次设置标记后可能立刻等待，批次结束前只有活动请求暴露了新标记。
-- A 通常在两个步骤之间没有活动请求，此时使用其已完成批次留在会话上的标记。
SELECT s.session_id, CASE WHEN v.tag=0x57313341 THEN 'A' ELSE 'B' END
FROM sys.dm_exec_sessions AS s
OUTER APPLY (
    SELECT TOP (1) r.database_id, r.context_info
    FROM sys.dm_exec_requests AS r WHERE r.session_id=s.session_id ORDER BY r.request_id DESC
) AS active
CROSS APPLY (VALUES (COALESCE(NULLIF(SUBSTRING(active.context_info,1,4),0x),
                              SUBSTRING(s.context_info,1,4)))) AS v(tag)
WHERE COALESCE(active.database_id,s.database_id)=DB_ID() AND v.tag IN (0x57313341,0x57313342);
SELECT GETDATE() AS ObservedAt, v.role_name, s.session_id, s.open_transaction_count,
       s.transaction_isolation_level AS IsolationLevel, d.is_read_committed_snapshot_on AS RCSI,
       r.status AS RequestStatus, r.blocking_session_id, r.wait_type, r.wait_resource
FROM @sessions AS v JOIN sys.dm_exec_sessions AS s ON s.session_id=v.session_id
LEFT JOIN sys.dm_exec_requests AS r ON r.session_id=s.session_id
CROSS JOIN sys.databases AS d WHERE d.database_id=DB_ID();

SELECT v.role_name, l.request_session_id, l.resource_type, l.resource_description,
       l.request_mode, l.request_status, l.resource_associated_entity_id,
       OBJECT_NAME(CASE WHEN l.resource_type='OBJECT' THEN CONVERT(int,l.resource_associated_entity_id)
                        ELSE p.object_id END,DB_ID()) AS ObjectName
FROM sys.dm_tran_locks AS l JOIN @sessions AS v ON v.session_id=l.request_session_id
LEFT JOIN sys.partitions AS p ON p.hobt_id=l.resource_associated_entity_id AND l.resource_type IN ('KEY','PAGE','RID','HOBT')
WHERE l.resource_database_id=DB_ID()
ORDER BY l.request_session_id, l.resource_type, l.request_status;

-- 夹具在开始实验前已提交。观察连接仅从夹具读取单据编号，避免自己读取被锁的业务行而等待。
IF OBJECT_ID(N'dbo.Week13Fixture', N'U') IS NOT NULL
    SELECT N'锁等待、隔离与双商品死锁' AS Scenario, P AS ProductP, Q AS ProductQ,
           SaleID, PurchaseID, PairSaleID, PairPurchaseID FROM dbo.Week13Fixture;
IF OBJECT_ID(N'dbo.Week13BusinessCase', N'U') IS NOT NULL
    SELECT TOP (1) N'两笔销售订单争购' AS Scenario, ProductID AS ProductP, SaleA, SaleB
    FROM dbo.Week13BusinessCase ORDER BY ProductID DESC;
