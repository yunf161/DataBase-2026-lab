WITH CustomerOrders AS (
    SELECT
        u.UserID,
        so.SaleID,
        so.SaleTime,
        ROW_NUMBER() OVER (PARTITION BY u.UserID ORDER BY so.SaleTime, so.SaleID) AS rn
    FROM app.AppUser u
    JOIN app.SaleOwner so_owner ON u.UserID = so_owner.UserID
    JOIN dbo.SaleOrder so ON so_owner.SaleID = so.SaleID
    WHERE u.RoleName = 'CUSTOMER'
      AND so.Status = 'COMPLETED'
)
SELECT
    u.UserID AS 账号ID,
    first_order.SaleID AS 首单ID,
    first_order.SaleTime AS 首购时间,
    second_order.SaleID AS 次单ID,
    second_order.SaleTime AS 次购时间,
    CASE
        WHEN second_order.SaleID IS NOT NULL
             AND DATEDIFF(SECOND, first_order.SaleTime, second_order.SaleTime) <= 168 * 3600
        THEN 1 ELSE 0
    END AS 七日复购标记
FROM app.AppUser u
LEFT JOIN CustomerOrders first_order
    ON u.UserID = first_order.UserID AND first_order.rn = 1
LEFT JOIN CustomerOrders second_order
    ON u.UserID = second_order.UserID AND second_order.rn = 2
WHERE u.RoleName = 'CUSTOMER'
ORDER BY u.UserID;
