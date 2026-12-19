-- 会员积分扩展。先安装账号与订单归属，再部署本脚本、订单完成事务和应用包装过程。
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'CampusStoreDB[_]W7[_]%' OR OBJECT_ID(N'app.SaleOwner',N'U') IS NULL
    THROW 52100,N'仅支持有顾客账号和订单归属的 W7 应用库',1;

-- 账号即会员。按会员串行追加，最新一笔的 BalanceAfter 即余额，未发生业务时为 0。
-- 0 分的结算也保存订单依据，但不在用户的积分变动列表中显示。
IF OBJECT_ID(N'app.MemberPointEntry',N'U') IS NULL
BEGIN
    CREATE TABLE app.MemberPointEntry(
        EntryID bigint IDENTITY PRIMARY KEY,
        UserID bigint NOT NULL REFERENCES app.AppUser(UserID),
        Kind varchar(8) NOT NULL,
        Delta bigint NOT NULL,
        BalanceAfter bigint NOT NULL,
        SaleID bigint NULL REFERENCES dbo.SaleOrder(SaleID),
        AdminID bigint NULL REFERENCES app.AppUser(UserID),
        RequestID uniqueidentifier NULL,
        Reason nvarchar(100) NOT NULL,
        CreatedAt datetime2(3) NOT NULL DEFAULT SYSDATETIME(),
        CONSTRAINT CK_Point_Balance CHECK (BalanceAfter BETWEEN 0 AND 9007199254740991
            AND BalanceAfter-Delta BETWEEN 0 AND 9007199254740991),
        CONSTRAINT CK_Point_Source CHECK (
            (Kind='EARN' AND Delta>=0 AND SaleID IS NOT NULL AND AdminID IS NULL AND RequestID IS NULL)
            OR (Kind='ADJUST' AND Delta<>0 AND Delta BETWEEN -2147483647 AND 2147483647
                AND SaleID IS NULL AND AdminID IS NOT NULL AND RequestID IS NOT NULL)),
        CONSTRAINT CK_Point_Reason CHECK (LEN(LTRIM(RTRIM(Reason)))>0)
    );
    CREATE UNIQUE INDEX UX_Point_Sale ON app.MemberPointEntry(SaleID) WHERE SaleID IS NOT NULL;
    CREATE UNIQUE INDEX UX_Point_Request ON app.MemberPointEntry(RequestID) WHERE RequestID IS NOT NULL;
    CREATE INDEX IX_Point_Member ON app.MemberPointEntry(UserID,EntryID DESC) INCLUDE(BalanceAfter);
END;
GO
CREATE OR ALTER VIEW app.v_PointMembers AS
SELECT u.UserID AS user_id,u.Username AS username,u.DisplayName AS display_name,
       COALESCE(last_entry.BalanceAfter,CONVERT(bigint,0)) AS balance
FROM app.AppUser u
OUTER APPLY (SELECT TOP(1) e.BalanceAfter FROM app.MemberPointEntry e
            WHERE e.UserID=u.UserID ORDER BY e.EntryID DESC) last_entry
WHERE u.RoleName='CUSTOMER' AND u.Status=1 AND
      (USER_NAME()=N'WebAdmin' OR (USER_NAME()=N'WebCustomer'
       AND u.UserID=TRY_CONVERT(bigint,SESSION_CONTEXT(N'WebUserID'))));
GO
CREATE OR ALTER VIEW app.v_PointEntries AS
SELECT p.UserID AS user_id,p.EntryID AS entry_id,p.Kind AS kind,p.Delta AS [change],
       p.BalanceAfter AS balance_after,s.SaleNo AS sale_no,p.Reason AS reason,p.CreatedAt AS created_at
FROM app.MemberPointEntry p
JOIN app.v_PointMembers m ON m.user_id=p.UserID
LEFT JOIN dbo.SaleOrder s ON s.SaleID=p.SaleID
WHERE p.Delta<>0;
GO
-- 只有同一所有者的结算和调账过程可调用，Web 身份不能直接执行。
CREATE OR ALTER PROCEDURE app.PostMemberPoints
    @SaleID bigint=NULL,@UserID bigint=NULL,@Change bigint=NULL,@Reason nvarchar(max)=NULL,
    @RequestID uniqueidentifier=NULL,@AdminID bigint=NULL
AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT=0 THROW 52106,N'积分必须在业务事务内记账',1;
    DECLARE @lock int,@resource nvarchar(255),@entry bigint,@balance bigint=0;
    IF @SaleID IS NOT NULL
    BEGIN
        -- 读取数据库已结算的折后实付，忽略外部传入的会员和积分数。
        SET @UserID=NULL;
        SELECT @UserID=u.UserID,@Change=CONVERT(bigint,FLOOR(s.PayableAmount))
        FROM dbo.SaleOrder s JOIN app.SaleOwner o WITH(HOLDLOCK) ON o.SaleID=s.SaleID
        JOIN app.AppUser u WITH(HOLDLOCK) ON u.UserID=o.UserID
        WHERE s.SaleID=@SaleID AND s.Status='COMPLETED' AND u.RoleName='CUSTOMER';
        IF @UserID IS NULL OR @Change IS NULL OR @Change<0
            THROW 52106,N'积分与结算订单不符',1;
        SELECT @AdminID=NULL,@RequestID=NULL,@Reason=N'会员订单结算';
    END
    ELSE
    BEGIN
        SET @resource=CONCAT(N'CampusStore/PointRequest/',CONVERT(nvarchar(36),@RequestID));
        EXEC @lock=sys.sp_getapplock @Resource=@resource,@LockMode='Exclusive',
            @LockOwner='Transaction',@LockTimeout=8000;
        IF @lock<0 THROW 52106,N'调账请求繁忙',1;
        SELECT @entry=EntryID FROM app.MemberPointEntry WHERE RequestID=@RequestID;
        IF @entry IS NOT NULL
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM app.MemberPointEntry
                WHERE EntryID=@entry AND UserID=@UserID AND AdminID=@AdminID AND Delta=@Change
                AND CONVERT(varbinary(max),Reason)=CONVERT(varbinary(max),@Reason))
                THROW 52105,N'请求编号已用于其他调账',1;
            SELECT EntryID AS entry_id,UserID AS user_id,BalanceAfter AS balance_after,
                   CONVERT(bit,1) AS replayed FROM app.MemberPointEntry WHERE EntryID=@entry;
            RETURN;
        END;
    END;

    -- 同一会员的结算和调账共用一把事务锁，包括首次记账时还没有任何积分行的情况。
    SET @resource=CONCAT(N'CampusStore/Points/',@UserID);
    EXEC @lock=sys.sp_getapplock @Resource=@resource,@LockMode='Exclusive',
        @LockOwner='Transaction',@LockTimeout=8000;
    IF @lock<0 THROW 52106,N'会员积分账户繁忙',1;
    SELECT TOP (1) @balance=BalanceAfter FROM app.MemberPointEntry
        WHERE UserID=@UserID ORDER BY EntryID DESC;
    SET @balance=@balance+@Change;
    IF @balance<0 OR @balance>9007199254740991 THROW 52104,N'积分不足或超出余额上限',1;
    INSERT app.MemberPointEntry(UserID,Kind,Delta,BalanceAfter,SaleID,AdminID,RequestID,Reason)
    VALUES(@UserID,IIF(@SaleID IS NULL,'ADJUST','EARN'),@Change,@balance,@SaleID,@AdminID,@RequestID,@Reason);
    IF @SaleID IS NULL
        SELECT CONVERT(bigint,SCOPE_IDENTITY()) AS entry_id,@UserID AS user_id,
               @balance AS balance_after,CONVERT(bit,0) AS replayed;
END;
GO
CREATE OR ALTER PROCEDURE app.AdjustMemberPoints
    @UserID bigint,@Change bigint,@Reason nvarchar(max),@RequestID uniqueidentifier
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @admin bigint=TRY_CONVERT(bigint,SESSION_CONTEXT(N'WebUserID')),@outer int=@@TRANCOUNT;
    SET @Reason=LTRIM(RTRIM(@Reason));
    IF @Change IS NULL OR @Change=0 OR @Change NOT BETWEEN -2147483647 AND 2147483647
       OR @Reason IS NULL OR DATALENGTH(@Reason)>200 OR @RequestID IS NULL
       OR LEN(REPLACE(REPLACE(REPLACE(@Reason,NCHAR(9),N''),NCHAR(10),N''),NCHAR(13),N''))=0
        THROW 52102,N'请检查调整数量、原因和请求编号',1;
    BEGIN TRY
        IF @outer=0 BEGIN TRAN;
        IF USER_NAME()<>N'WebAdmin' OR NOT EXISTS (
            SELECT 1 FROM app.AppUser u WITH (HOLDLOCK) JOIN dbo.Employee e WITH(HOLDLOCK)
            ON e.EmployeeID=u.EmployeeID
            WHERE u.UserID=@admin AND u.Status=1 AND u.RoleName='ADMIN' AND e.Status=1 AND e.RoleName='ADMIN')
            THROW 52103,N'仅启用的管理员可以调整积分',1;
        IF NOT EXISTS (SELECT 1 FROM app.AppUser WITH(HOLDLOCK)
                       WHERE UserID=@UserID AND RoleName='CUSTOMER' AND Status=1)
            THROW 52101,N'会员不存在或不可用',1;
        EXEC app.PostMemberPoints @UserID=@UserID,@Change=@Change,@Reason=@Reason,
              @RequestID=@RequestID,@AdminID=@admin;
        IF @outer=0 COMMIT;
    END TRY
    BEGIN CATCH
        IF @outer=0 AND XACT_STATE()<>0 ROLLBACK;
        THROW;
    END CATCH;
END;
GO
GRANT SELECT ON app.v_PointMembers TO WebCustomerRole,WebAdminRole;
GRANT SELECT ON app.v_PointEntries TO WebCustomerRole,WebAdminRole;
GRANT EXECUTE ON app.AdjustMemberPoints TO WebAdminRole;
GO
