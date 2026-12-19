WITH line_base AS (
    SELECT
        si.SaleID,
        si.ProductID,
        si.LineAmount,
        so.TotalAmount,
        so.DiscountAmount,
        ROW_NUMBER() OVER (
            PARTITION BY si.SaleID
            ORDER BY si.LineAmount DESC, si.ProductID ASC
        ) AS rn
    FROM dbo.SaleItem si
    JOIN dbo.SaleOrder so ON so.SaleID = si.SaleID
    WHERE so.Status = 'COMPLETED'
),
line_round AS (
    SELECT
        lb.SaleID,
        lb.ProductID,
        lb.LineAmount,
        lb.TotalAmount,
        lb.DiscountAmount,
        lb.rn,
        CASE
            WHEN lb.TotalAmount = 0 THEN CAST(0.00 AS decimal(12,2))
            ELSE ROUND(lb.DiscountAmount * lb.LineAmount / lb.TotalAmount, 2)
        END AS RoundedDiscount
    FROM line_base lb
),
sale_check AS (
    SELECT
        SaleID,
        DiscountAmount,
        SUM(CAST(RoundedDiscount AS decimal(38,10))) AS SumRounded
    FROM line_round
    GROUP BY SaleID, DiscountAmount
),
line_final AS (
    SELECT
        lr.SaleID,
        lr.ProductID,
        lr.LineAmount,
        lr.RoundedDiscount
            + CASE
                WHEN lr.rn = 1
                    THEN lr.DiscountAmount - sc.SumRounded
                ELSE 0
              END AS AllocatedDiscount
    FROM line_round lr
    JOIN sale_check sc ON sc.SaleID = lr.SaleID
)
SELECT
    p.ProductID,
    CAST(ISNULL(SUM(lf.AllocatedDiscount), 0) AS decimal(19,2)) AS TotalAllocatedDiscount,
    CAST(ISNULL(SUM(lf.LineAmount - lf.AllocatedDiscount), 0) AS decimal(19,2)) AS TotalNetReceived
FROM dbo.Product p
LEFT JOIN line_final lf ON lf.ProductID = p.ProductID
GROUP BY p.ProductID
ORDER BY p.ProductID ASC;
