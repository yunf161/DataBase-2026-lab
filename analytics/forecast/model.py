"""按商品拟合单变量线性回归。测试集只参与评价，正式预测时才纳入历史。"""

import math
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from sklearn.linear_model import LinearRegression

from analytics.sales.export import require


def day_index(row):
    """假期 0、普通周末 1、实际工作日 2。调休周六仍为工作日。"""
    day = row["SaleDate"]
    weekend = day.isoweekday() >= 6
    holiday, makeup = row["IsHoliday"], row["IsMakeupDay"]
    require(
        all(row[k] in (0, 1) for k in ("IsWeekend", "IsHoliday", "IsMakeupDay", "IsWorkday")),
        f"{day} 存在无效日历标志",
    )
    require(row["WeekdayNo"] == day.isoweekday() and row["IsWeekend"] == weekend, f"{day} 星期信息不符")
    require(not makeup or (weekend and not holiday), f"{day} 调休标志不符")
    work = not holiday and (not weekend or makeup)
    require(row["IsWorkday"] == work, f"{day} 工作日标志不符")
    return 2 if work else 0 if holiday else 1


def quantity(value):
    """保存到数据库的原值保留 8 位小数，避免浮点尾差把整数多进 1 件。"""
    require(math.isfinite(value), "预测值必须有限")
    return Decimal(str(value)).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)


def fit(rows):
    features = [[day_index(r)] for r in rows]
    require(len({x[0] for x in features}) > 1, "样本日型无变化，无法估计斜率")
    return LinearRegression().fit(features, [r["UnitsSold"] for r in rows])


def forecast(history, tomorrow):
    """返回各商品正式预测及测试集逐日结果。输入已按商品日校验。"""
    output, tests = [], []
    for pid in sorted({r["ProductID"] for r in history}):
        items = [r for r in history if r["ProductID"] == pid]
        train = [r for r in items if r["SplitName"] == "train"]
        test = [r for r in items if r["SplitName"] == "test"]
        require(
            train
            and test
            and train + test == items
            and train[-1]["SaleDate"] < test[0]["SaleDate"]
            and items[-1]["SaleDate"] + timedelta(days=1) == tomorrow["SaleDate"],
            "训练、测试和预测的时间顺序不符",
        )
        evaluation = fit(train)
        baseline = quantity(sum(r["UnitsSold"] for r in train) / len(train))
        estimates = evaluation.predict([[day_index(r)] for r in test])
        for row, value in zip(test, estimates):
            tests.append((pid, row["SaleDate"], row["UnitsSold"], quantity(value), baseline))
        final = fit(items)
        raw = quantity(final.predict([[day_index(tomorrow)]])[0])
        output.append(
            (
                pid,
                raw,
                quantity(final.intercept_),
                quantity(final.coef_[0]),
                quantity(evaluation.intercept_),
                quantity(evaluation.coef_[0]),
            )
        )
    return output, tests
