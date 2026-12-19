WITH MemberOrders AS (
    SELECT o.SaleID,
           o.OwnerUserID,
           o.SaleTime,
           o.PayableAmount
    FROM (
        SELECT s.SaleID,
               s.SaleTime,
               s.PayableAmount,
               so.UserID AS OwnerUserID
        FROM dbo.SaleOrder s
        INNER JOIN app.SaleOwner so
            ON so.SaleID = s.SaleID
        INNER JOIN app.AppUser u
            ON u.UserID = so.UserID
        WHERE s.Status = 'COMPLETED'
          AND u.RoleName = 'CUSTOMER'
    ) o
)
, EndPoints AS (
    SELECT DISTINCT OwnerUserID, SaleTime AS EndTime
    FROM MemberOrders
)
, Aggregated AS (
    SELECT ep.OwnerUserID,
           ep.EndTime,
           COUNT(*) AS OrderCount,
           SUM(mo.PayableAmount) AS PayableTotal
    FROM EndPoints ep
    INNER JOIN MemberOrders mo
        ON mo.OwnerUserID = ep.OwnerUserID
       AND mo.SaleTime > DATEADD(HOUR, -24, ep.EndTime)
       AND mo.SaleTime <= ep.EndTime
    GROUP BY ep.OwnerUserID, ep.EndTime
)
, Ranked AS (
    SELECT a.OwnerUserID,
           a.EndTime,
           a.OrderCount,
           a.PayableTotal,
           ROW_NUMBER() OVER (
               PARTITION BY a.OwnerUserID
               ORDER BY a.PayableTotal DESC, a.EndTime ASC
           ) AS rn
    FROM Aggregated a
)
SELECT OwnerUserID,
       EndTime,
       OrderCount,
       PayableTotal
FROM Ranked
WHERE rn = 1
ORDER BY OwnerUserID;
