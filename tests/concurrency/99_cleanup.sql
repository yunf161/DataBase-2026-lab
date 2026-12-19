/* 首先取消未完成的查询，在 A、B 各运行本脚本，确认 TranCount=0 再断开。
   待两端都释放锁后可运行 01_reset 开始下一轮。历史订单、流水、审计保留在测试库；
   全部实验结束后，创建该随机库的验证工具统一删除它。 */
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]Test[_]%' THROW 51900,N'请选择实验测试库',1;
IF XACT_STATE()<>0 ROLLBACK;
SET DEADLOCK_PRIORITY NORMAL;
SET LOCK_TIMEOUT -1;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
SET CONTEXT_INFO 0x00;
SELECT @@SPID AS SessionID, @@TRANCOUNT AS TranCount, XACT_STATE() AS XactState;
