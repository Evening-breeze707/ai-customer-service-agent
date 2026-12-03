from datetime import datetime, timedelta

from app.rules import check_refund_rules


def make_order(**overrides):
    order = {
        "order_no": "OD202412001",
        "status": "SIGNED",
        "amount": 299.0,
        "item_type": "physical",
        "activated": False,
        "delivered_at": (datetime.now() - timedelta(days=2)).isoformat(),
    }
    order.update(overrides)
    return order


def test_eligible_small_amount():
    result = check_refund_rules(make_order(), None)
    assert result["eligible"] is True
    assert result["requires_human_review"] is False
    assert result["suggested_amount"] == 299.0


def test_eligible_large_amount_requires_human_review():
    result = check_refund_rules(make_order(amount=1299.0), None)
    assert result["eligible"] is True
    assert result["requires_human_review"] is True


def test_over_refund_window_rejected():
    order = make_order(delivered_at=(datetime.now() - timedelta(days=12)).isoformat())
    result = check_refund_rules(order, None)
    assert result["eligible"] is False
    assert any("退款期限" in reason for reason in result["reasons"])


def test_activated_virtual_good_rejected():
    result = check_refund_rules(make_order(item_type="virtual", activated=True), None)
    assert result["eligible"] is False
    assert any("虚拟商品" in reason for reason in result["reasons"])


def test_existing_active_refund_rejected():
    existing = {"id": "RF1", "status": "PENDING_REVIEW", "amount": 299.0}
    result = check_refund_rules(make_order(), existing)
    assert result["eligible"] is False
    assert any("已存在" in reason for reason in result["reasons"])
