import time
import uuid

from langchain_core.tools import tool

from . import service
from .rules import check_refund_rules


@tool
def query_order(order_no: str) -> dict:
    """查询订单基本信息，包括金额、状态和签收时间。

    Args:
        order_no: 订单号，例如 OD202412001
    """
    return service.get_order_dict(order_no) or {"error": "订单不存在"}


@tool
def query_logistics(order_no: str) -> dict:
    """查询订单物流状态和运输时间线。

    Args:
        order_no: 订单号，例如 OD202412001
    """
    result = service.get_logistics_dict(order_no) or {"error": "暂无物流信息"}
    return result


@tool
def check_refund_eligibility(order_no: str) -> dict:
    """根据确定性业务规则判断订单是否满足退款条件，不由 LLM 决策。

    Args:
        order_no: 订单号，例如 OD202412001
    """
    order = service.get_order_dict(order_no)
    if not order:
        return {"order_no": order_no, "eligible": False, "reasons": ["订单不存在"], "requires_human_review": False, "suggested_amount": 0.0}
    existing = service.get_active_refund_dict(order_no)
    return check_refund_rules(order, existing)


@tool
def create_refund_proposal(order_no: str, amount: float, reason: str) -> dict:
    """生成退款方案草稿，不写数据库，仅用于展示给用户确认。

    Args:
        order_no: 订单号
        amount: 退款金额
        reason: 退款原因
    """
    return {
        "id": f"RF-{uuid.uuid4().hex[:10].upper()}",
        "order_no": order_no,
        "amount": float(amount),
        "reason": reason or "用户主动申请退款",
        "method": "原路退回",
        "eta": "1-3 个工作日",
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


@tool
def confirm_refund(
    proposal_id: str,
    order_no: str,
    amount: float,
    reason: str,
    idempotency_key: str,
    requires_human_review: bool,
) -> dict:
    """用户确认后创建退款单，写数据库，并通过幂等键防止重复提交。

    Args:
        proposal_id: 退款方案 ID
        order_no: 订单号
        amount: 退款金额
        reason: 退款原因
        idempotency_key: 前端生成的幂等键
        requires_human_review: 是否超过自动通过金额阈值
    """
    proposal = {
        "id": proposal_id,
        "order_no": order_no,
        "amount": float(amount),
        "reason": reason,
    }
    return service.create_refund(proposal, idempotency_key, requires_human_review)


ALL_TOOLS = [
    query_order,
    query_logistics,
    check_refund_eligibility,
    create_refund_proposal,
    confirm_refund,
]

TOOL_MAP = {t.name: t for t in ALL_TOOLS}
