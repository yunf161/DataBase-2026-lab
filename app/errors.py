import re
from dataclasses import dataclass

import pyodbc


@dataclass
class AppError(Exception):
    code: str
    message: str
    status: int = 400


UNAVAILABLE = AppError("DATABASE_UNAVAILABLE", "系统暂时无法连接数据服务，请稍后重试。", 503)
STATE_CHANGED = "订单状态已变化，请刷新后查看。"
GENERIC_RULE = "当前数据或订单状态不允许此操作，请刷新后检查。"
ERROR_MAP = {
    4060: UNAVAILABLE, 18456: UNAVAILABLE,
    1205: AppError("TRANSACTION_FAILED", "操作因并发冲突未生效，请稍后重试。", 409),
    229: AppError("FORBIDDEN", "当前账号没有执行此操作的权限。", 403),
    230: AppError("FORBIDDEN", "当前账号没有执行此操作的权限。", 403),
    2601: AppError("DUPLICATE_RECORD", "编号、条码或订单中的商品已存在，请检查后重试。", 409),
    51804: AppError("NOT_FOUND", "记录不存在或当前账号无法访问。", 404),
    51305: AppError("BUSINESS_RULE", "部分商品库存不足，订单未结算，请调整数量后重试。", 409),
    51302: AppError("BUSINESS_RULE", "订单还没有商品，无法继续。", 409),
    51303: AppError("BUSINESS_RULE", "优惠金额超过商品合计，请修改后重试。", 409),
    51304: AppError("BUSINESS_RULE", "订单含已停用商品，请移除后重试。", 409),
    51301: AppError("BUSINESS_RULE", "请先选择支付方式。", 409),
    51306: AppError("BUSINESS_RULE", "经办员工无收银职责，请联系管理员。", 409),
    51011: AppError("BUSINESS_RULE", "库存数量只能通过业务流程修改。", 409),
    51811: AppError("BUSINESS_RULE", "订单已提交，不能再修改，如需变更请先取消。", 409),
    51812: AppError("BUSINESS_RULE", "顾客尚未提交此订单，暂不能结算。", 409),
    51813: AppError("BUSINESS_RULE", "库存数量没有变化。", 409),
    52101: AppError("NOT_FOUND", "会员不存在或已停用。", 404),
    52102: AppError("INVALID_INPUT", "请检查积分变动、调整原因和请求编号。"),
    52103: AppError("FORBIDDEN", "当前账号没有执行此操作的权限。", 403),
    52104: AppError("BUSINESS_RULE", "积分余额不足或超出允许范围。", 409),
    52105: AppError("DUPLICATE_RECORD", "此请求编号已用于其他积分调整，请刷新后核对流水。", 409),
    52106: AppError("TRANSACTION_FAILED", "积分入账失败，本次操作已回滚，请刷新后重试。", 409),
}
ERROR_MAP.update({n: ERROR_MAP[1205] for n in (1222, 3960, 3930)})
ERROR_MAP[51815] = AppError("INVALID_INPUT", "数量必须是1至1000000范围内的整数。", 400)
ERROR_MAP.update({n: ERROR_MAP[2601] for n in (2627,)})
ERROR_MAP[51808] = AppError("BUSINESS_RULE", "商品已停用或不存在，请刷新后重试。", 409)
ERROR_MAP.update({n: AppError("BUSINESS_RULE", STATE_CHANGED, 409)
                  for n in (51300, 51400, 51411, 51803, 51310, 51320, 51321, 51322)})
ERROR_MAP.update({
    51201: AppError("BUSINESS_RULE", "采购单还没有明细，无法确认入库。", 409),
    51202: AppError("BUSINESS_RULE", "商品缺少库存记录，请联系管理员。", 409),
    51203: AppError("BUSINESS_RULE", "经办员工无采购职责，请联系管理员。", 409),
    51204: AppError("BUSINESS_RULE", "供应商已停用，无法确认入库。", 409),
    51814: AppError("BUSINESS_RULE", "供应商不存在或已停用，请刷新后重试。", 409),
})
ERROR_MAP.update({n: AppError("BUSINESS_RULE", "采购单状态已变化，请刷新后查看。", 409)
                  for n in (51200, 51210, 51222, 51410)})
ERROR_MAP.update({n: AppError("BUSINESS_RULE", GENERIC_RULE, 409)
                  for n in (51801, 51802, 51805, 51806, 51807, 51810, 51220, 51221, 51401, 51402)})
# 第十至十二周的存储过程、函数与触发器
ERROR_MAP.update({n: AppError("INVALID_INPUT", "统计日期范围不正确，请检查开始和结束日期。", 400) for n in (51701, 51702, 51703)})
ERROR_MAP.update({
    51710: AppError("NOT_FOUND", "商品不存在或已删除，请刷新后重试。", 404),
    51711: AppError("BUSINESS_RULE", "调整数量无效，请检查后重试。", 409),
    51712: AppError("BUSINESS_RULE", "库存不足，调整后数量不能为负。", 409),
    51713: AppError("BUSINESS_RULE", "操作员工无效或没有相应职责，请联系管理员。", 409),
    51714: AppError("BUSINESS_RULE", "请填写调整原因。", 409),
    51720: AppError("BUSINESS_RULE", "供应商不存在或已停用，请刷新后重试。", 409),
    51721: AppError("BUSINESS_RULE", "当前没有低于预警下限、需要补货的商品。", 409),
    51730: AppError("NOT_FOUND", "记录不存在或当前账号无法访问。", 404),
    51731: AppError("BUSINESS_RULE", "订单已完成，不能重复结算。", 409),
    51732: AppError("BUSINESS_RULE", "订单已取消，不能结算。", 409),
    51733: AppError("BUSINESS_RULE", "购买数量必须大于零。", 409),
    51734: AppError("BUSINESS_RULE", "折扣计算结果异常，订单未结算。", 409),
    51740: AppError("NOT_FOUND", "采购单不存在。", 404),
    51741: AppError("BUSINESS_RULE", "采购单已入库，不能重复入库。", 409),
    51742: AppError("BUSINESS_RULE", "采购单已取消，不能入库。", 409),
    51743: AppError("BUSINESS_RULE", "采购数量必须大于零。", 409),
    51744: AppError("BUSINESS_RULE", "采购单含不存在或已停用的商品，请修改后重试。", 409),
    51745: AppError("BUSINESS_RULE", "入库后单品库存不能超过 100 万件，请修改采购数量后重试。", 409),
})
ERROR_MAP.update({n: AppError("BUSINESS_RULE", "订单不满足完成条件，未结算，请刷新后检查。", 409)
                  for n in (51750, 51751, 51752, 51753, 51754, 51755, 51756)})
ERROR_MAP.update({n: AppError("CONSTRAINT_CONFLICT", "数据与现有记录或数量、金额限制冲突，请检查后重试。", 409)
                  for n in (547, 8115, 8152, 2628)})
# 只接受后面紧跟 (SQLxxx)、"; ["（pyodbc 连接多条错误的格式）或文本结尾的括号数字，避免把用户数据中的数字当作错误号
NATIVE = re.compile(r"\((\d+)\)(?=\s*(?:\(SQL|;\s*\[|$))")


def database_error(error):
    args = error.args
    state = str(args[0]) if args else ""
    text = str(args[1]) if len(args) > 1 else str(error)
    natives = [int(n) for n in NATIVE.findall(text)]
    if state in {"HYT00", "HYT01"}:
        # 连接阶段超时才是服务不可用；语句执行超时多为锁等待，按并发冲突处理。
        return UNAVAILABLE if "SQLDriverConnect" in text else ERROR_MAP[1205]
    if state.startswith("08") or state in {"IM002", "28000"}:
        return UNAVAILABLE
    if state == "40001":
        return ERROR_MAP[1205]
    for number in natives:
        if number in ERROR_MAP:
            return ERROR_MAP[number]
    if isinstance(error, pyodbc.IntegrityError):
        return ERROR_MAP[547]
    return AppError("INTERNAL_ERROR", "系统暂时无法完成操作，请稍后重试。", 500)
