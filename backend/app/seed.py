import json
from datetime import datetime, timedelta

from sqlalchemy import select

from .database import SessionLocal
from .models import Logistics, Order, Refund


def _timeline(signed: bool, delivered_at: datetime) -> str:
    items = [
        {"time": (delivered_at - timedelta(days=4)).strftime("%Y-%m-%d %H:%M"), "status": "商家已发货", "location": "上海仓库"},
        {"time": (delivered_at - timedelta(days=2)).strftime("%Y-%m-%d %H:%M"), "status": "运输中", "location": "杭州转运中心"},
        {"time": delivered_at.strftime("%Y-%m-%d %H:%M"), "status": "已签收" if signed else "派送中", "location": "客户地址"},
    ]
    return json.dumps(items, ensure_ascii=False)


def seed_data() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(Order).limit(1)) is not None:
            return

        now = datetime.now()
        orders = [
            Order(
                order_no="OD202412001", customer_name="张敏", item_name="无线降噪耳机",
                item_type="physical", status="SIGNED", amount=299.0,
                purchased_at=now - timedelta(days=6), delivered_at=now - timedelta(days=2), activated=False,
            ),
            Order(
                order_no="OD202412002", customer_name="李强", item_name="笔记本电脑",
                item_type="physical", status="SIGNED", amount=1299.0,
                purchased_at=now - timedelta(days=8), delivered_at=now - timedelta(days=3), activated=False,
            ),
            Order(
                order_no="OD202412003", customer_name="王芳", item_name="机械键盘",
                item_type="physical", status="SIGNED", amount=199.0,
                purchased_at=now - timedelta(days=20), delivered_at=now - timedelta(days=12), activated=False,
            ),
            Order(
                order_no="OD202412004", customer_name="陈晨", item_name="软件激活码",
                item_type="virtual", status="SIGNED", amount=88.0,
                purchased_at=now - timedelta(days=2), delivered_at=now - timedelta(days=1), activated=True,
            ),
            Order(
                order_no="OD202412005", customer_name="赵磊", item_name="蓝牙音箱",
                item_type="physical", status="SHIPPED", amount=399.0,
                purchased_at=now - timedelta(days=2), delivered_at=None, activated=False,
            ),
            Order(
                order_no="OD202412006", customer_name="刘洋", item_name="智能手表",
                item_type="physical", status="SIGNED", amount=159.0,
                purchased_at=now - timedelta(days=4), delivered_at=now - timedelta(days=1), activated=False,
            ),
        ]
        db.add_all(orders)
        db.flush()

        logistics = [
            Logistics(order_no="OD202412001", carrier="顺丰速运", tracking_no="SF1234567890", status="已签收", timeline_json=_timeline(True, now - timedelta(days=2))),
            Logistics(order_no="OD202412002", carrier="京东物流", tracking_no="JD9876543210", status="已签收", timeline_json=_timeline(True, now - timedelta(days=3))),
            Logistics(order_no="OD202412003", carrier="中通快递", tracking_no="ZT5555666677", status="已签收", timeline_json=_timeline(True, now - timedelta(days=12))),
            Logistics(order_no="OD202412004", carrier="电子交付", tracking_no="VIRTUAL", status="已交付", timeline_json=_timeline(True, now - timedelta(days=1))),
            Logistics(order_no="OD202412005", carrier="圆通速递", tracking_no="YT2222333344", status="运输中", timeline_json=_timeline(False, now)),
            Logistics(order_no="OD202412006", carrier="韵达快递", tracking_no="YD8888999900", status="已签收", timeline_json=_timeline(True, now - timedelta(days=1))),
        ]
        db.add_all(logistics)

        db.add(Refund(
            id="RF-SEED-006",
            order_no="OD202412006",
            amount=159.0,
            reason="用户已提交退款申请",
            status="PENDING_REVIEW",
            idempotency_key="seed-refund-006",
            created_at=now - timedelta(hours=6),
        ))
        db.commit()
    finally:
        db.close()
