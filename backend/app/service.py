import json
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .config import ACTIVE_REFUND_STATUSES
from .database import SessionLocal
from .models import Conversation, Logistics, Message, Order, Refund, ToolCallLog


def _dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def get_order_dict(order_no: str) -> dict | None:
    db = SessionLocal()
    try:
        order = db.scalar(select(Order).where(Order.order_no == order_no))
        if not order:
            return None
        return {
            "order_no": order.order_no,
            "customer_name": order.customer_name,
            "item_name": order.item_name,
            "item_type": order.item_type,
            "status": order.status,
            "amount": order.amount,
            "purchased_at": _dt(order.purchased_at),
            "delivered_at": _dt(order.delivered_at),
            "activated": order.activated,
        }
    finally:
        db.close()


def get_logistics_dict(order_no: str) -> dict | None:
    db = SessionLocal()
    try:
        row = db.scalar(select(Logistics).where(Logistics.order_no == order_no))
        if not row:
            return None
        return {
            "order_no": row.order_no,
            "carrier": row.carrier,
            "tracking_no": row.tracking_no,
            "status": row.status,
            "timeline": json.loads(row.timeline_json or "[]"),
            "last_update": _dt(row.last_update),
        }
    finally:
        db.close()


def get_active_refund_dict(order_no: str) -> dict | None:
    db = SessionLocal()
    try:
        rows = db.scalars(select(Refund).where(Refund.order_no == order_no)).all()
        active = [r for r in rows if r.status in ACTIVE_REFUND_STATUSES]
        if not active:
            return None
        r = active[0]
        return {
            "id": r.id,
            "order_no": r.order_no,
            "amount": r.amount,
            "status": r.status,
            "created_at": _dt(r.created_at),
        }
    finally:
        db.close()


def create_refund(proposal: dict, idempotency_key: str, requires_human_review: bool) -> dict:
    db = SessionLocal()
    try:
        existing = db.scalar(select(Refund).where(Refund.idempotency_key == idempotency_key))
        if existing:
            return _refund_dict(existing)

        refund = Refund(
            id=proposal["id"],
            order_no=proposal["order_no"],
            amount=float(proposal["amount"]),
            reason=proposal.get("reason", ""),
            status="PENDING_REVIEW" if requires_human_review else "APPROVED",
            idempotency_key=idempotency_key,
            confirmed_at=datetime.now(),
        )
        db.add(refund)
        db.commit()
        db.refresh(refund)
        return _refund_dict(refund)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Refund).where(Refund.idempotency_key == idempotency_key))
        return _refund_dict(existing)
    finally:
        db.close()


def _refund_dict(r: Refund) -> dict:
    return {
        "id": r.id,
        "order_no": r.order_no,
        "amount": r.amount,
        "reason": r.reason,
        "status": r.status,
        "idempotency_key": r.idempotency_key,
        "created_at": _dt(r.created_at),
        "reviewed_at": _dt(r.reviewed_at),
        "reviewer": r.reviewer,
    }


def list_refunds(status: str | None = None) -> list[dict]:
    db = SessionLocal()
    try:
        stmt = select(Refund).order_by(Refund.created_at.desc())
        if status:
            stmt = stmt.where(Refund.status == status)
        return [_refund_dict(r) for r in db.scalars(stmt).all()]
    finally:
        db.close()


def review_refund(refund_id: str, approve: bool, reviewer: str = "客服张三") -> dict | None:
    db = SessionLocal()
    try:
        refund = db.get(Refund, refund_id)
        if not refund:
            return None
        refund.status = "APPROVED" if approve else "REJECTED"
        refund.reviewed_at = datetime.now()
        refund.reviewer = reviewer
        db.commit()

        conv = db.scalar(select(Conversation).where(Conversation.pending_proposal_id == refund_id))
        if conv:
            conv.state = refund.status
            conv.version += 1
            conv.pending_proposal_id = None
            conv.updated_at = datetime.now()
            db.commit()
        return _refund_dict(refund)
    finally:
        db.close()


def get_or_create_conversation(session_id: str) -> dict:
    db = SessionLocal()
    try:
        conv = db.get(Conversation, session_id)
        if not conv:
            conv = Conversation(session_id=session_id, state="NEW")
            db.add(conv)
            db.commit()
            db.refresh(conv)
        return _conversation_dict(conv)
    finally:
        db.close()


def _conversation_dict(c: Conversation) -> dict:
    return {
        "session_id": c.session_id,
        "state": c.state,
        "current_order_no": c.current_order_no,
        "pending_proposal_id": c.pending_proposal_id,
        "version": c.version,
    }


def update_conversation(session_id: str, **fields) -> dict:
    db = SessionLocal()
    try:
        conv = db.get(Conversation, session_id)
        if not conv:
            conv = Conversation(session_id=session_id, state="NEW")
            db.add(conv)
            db.flush()
        for key, value in fields.items():
            if hasattr(conv, key):
                setattr(conv, key, value)
        conv.version += 1
        conv.updated_at = datetime.now()
        db.commit()
        db.refresh(conv)
        return _conversation_dict(conv)
    finally:
        db.close()


def save_message(session_id: str, role: str, content: str, tool_calls: list | None = None) -> None:
    db = SessionLocal()
    try:
        db.add(Message(
            session_id=session_id,
            role=role,
            content=content,
            tool_calls_json=json.dumps(tool_calls or [], ensure_ascii=False),
        ))
        db.commit()
    finally:
        db.close()


def get_messages(session_id: str, limit: int = 20) -> list[dict]:
    db = SessionLocal()
    try:
        rows = db.scalars(
            select(Message).where(Message.session_id == session_id).order_by(Message.created_at.asc()).limit(limit)
        ).all()
        return [
            {
                "role": r.role,
                "content": r.content,
                "tool_calls": json.loads(r.tool_calls_json or "[]"),
            }
            for r in rows
        ]
    finally:
        db.close()


def log_tool_call(session_id: str, tool_name: str, args: dict, result: dict, latency_ms: int) -> None:
    db = SessionLocal()
    try:
        db.add(ToolCallLog(
            session_id=session_id,
            tool_name=tool_name,
            args_json=json.dumps(args, ensure_ascii=False, default=str),
            result_json=json.dumps(result, ensure_ascii=False, default=str),
            latency_ms=latency_ms,
        ))
        db.commit()
    finally:
        db.close()
