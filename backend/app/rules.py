from dataclasses import asdict, dataclass
from datetime import datetime

from .config import AUTO_APPROVE_LIMIT, ACTIVE_REFUND_STATUSES, REFUND_WINDOW_DAYS


@dataclass
class EligibilityResult:
    order_no: str
    eligible: bool
    reasons: list[str]
    requires_human_review: bool
    suggested_amount: float


def _parse_dt(value) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def check_refund_rules(order: dict, existing_refund: dict | None) -> dict:
    reasons: list[str] = []
    order_no = order.get("order_no", "")
    amount = float(order.get("amount") or 0.0)

    if order.get("status") not in ("DELIVERED", "SIGNED"):
        reasons.append("订单尚未签收，暂不支持退款")

    delivered_at = _parse_dt(order.get("delivered_at"))
    if delivered_at is None:
        reasons.append("缺少签收时间，无法判断退款时效")
    else:
        days = (datetime.now() - delivered_at).days
        if days > REFUND_WINDOW_DAYS:
            reasons.append(f"已超过签收后 {REFUND_WINDOW_DAYS} 天退款期限")

    if order.get("item_type") == "virtual" and order.get("activated"):
        reasons.append("虚拟商品已激活，不支持退款")

    if existing_refund and existing_refund.get("status") in ACTIVE_REFUND_STATUSES:
        reasons.append("该订单已存在进行中的退款申请")

    eligible = len(reasons) == 0
    return asdict(EligibilityResult(
        order_no=order_no,
        eligible=eligible,
        reasons=reasons,
        requires_human_review=eligible and amount > AUTO_APPROVE_LIMIT,
        suggested_amount=amount,
    ))
