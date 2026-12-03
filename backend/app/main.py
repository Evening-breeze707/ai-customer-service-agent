import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from langgraph.types import Command

from . import service
from .database import init_db
from .graph import GRAPH
from .schemas import ChatRequest, ChatResponse, RefundConfirmRequest, RefundOut

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI 客服与售后 Agent", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "agent": "customer-service-refund"}


def _config(session_id: str) -> dict:
    return {"configurable": {"thread_id": session_id}}


def _values_to_response(
    session_id: str,
    values: dict[str, Any],
    reply_override: str | None = None,
) -> ChatResponse:
    reply = reply_override or values.get("reply") or "我已处理你的请求。"
    return ChatResponse(
        session_id=session_id,
        reply=reply,
        state=values.get("state", "NEW"),
        intent=values.get("intent", "unknown"),
        actions=values.get("actions") or [],
        tool_trace=values.get("tool_trace") or [],
        proposal=values.get("proposal"),
        context=values.get("context") or {},
    )


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    session_id = request.session_id or str(uuid.uuid4())
    conversation = service.get_or_create_conversation(session_id)
    config = _config(session_id)

    state_input = {
        "session_id": session_id,
        "user_message": request.message,
        "order_no": conversation.get("current_order_no"),
        "state": conversation.get("state", "NEW"),
        "intent": "unknown",
        "reply": "",
        "actions": [],
        "tool_trace": [],
        "context": {},
        "need_confirm": False,
        "confirmed": False,
        "should_end": False,
    }

    result = GRAPH.invoke(state_input, config=config)
    service.save_message(session_id, "user", request.message)

    if "__interrupt__" in result:
        values = dict(GRAPH.get_state(config).values or {})
        proposal = values.get("proposal") or {}
        reply = (
            f"订单 {values.get('order_no')} 符合退款条件。退款方案："
            f"金额 ¥{float(proposal.get('amount', 0)):.2f}，{proposal.get('method', '原路退回')}，"
            f"预计 {proposal.get('eta', '1-3 个工作日')} 到账。请确认是否提交退款申请。"
        )
        service.update_conversation(
            session_id,
            state="AWAIT_USER_CONFIRM",
            current_order_no=values.get("order_no"),
            pending_proposal_id=proposal.get("id"),
        )
        service.save_message(session_id, "assistant", reply, values.get("tool_trace"))
        return _values_to_response(session_id, values, reply)

    values = dict(result)
    pending = values.get("proposal") if values.get("state") == "AWAIT_USER_CONFIRM" else None
    service.update_conversation(
        session_id,
        state=values.get("state", "NEW"),
        current_order_no=values.get("order_no"),
        pending_proposal_id=pending.get("id") if pending else None,
    )
    service.save_message(session_id, "assistant", values.get("reply", ""), values.get("tool_trace"))
    return _values_to_response(session_id, values)


@app.post("/api/refunds/confirm", response_model=ChatResponse)
def confirm_refund_endpoint(request: RefundConfirmRequest) -> ChatResponse:
    conversation = service.get_or_create_conversation(request.session_id)
    if conversation.get("pending_proposal_id") != request.proposal_id:
        raise HTTPException(status_code=409, detail="退款方案已失效或已被处理")

    config = _config(request.session_id)
    result = GRAPH.invoke(
        Command(resume={
            "confirmed": request.confirmed,
            "idempotency_key": request.idempotency_key,
        }),
        config=config,
    )
    values = dict(result)
    service.update_conversation(
        request.session_id,
        state=values.get("state", "NEW"),
        pending_proposal_id=None,
    )
    service.save_message(
        request.session_id,
        "assistant",
        values.get("reply", ""),
        values.get("tool_trace"),
    )
    return _values_to_response(request.session_id, values)


@app.get("/api/sessions/{session_id}")
def get_session(session_id: str) -> dict:
    conversation = service.get_or_create_conversation(session_id)
    return {
        **conversation,
        "messages": service.get_messages(session_id),
    }


@app.get("/api/admin/refunds", response_model=list[RefundOut])
def admin_refunds(status: str | None = None) -> list[dict]:
    return service.list_refunds(status)


@app.post("/api/admin/refunds/{refund_id}/review", response_model=RefundOut)
def admin_review(refund_id: str, approve: bool, reviewer: str = "客服张三") -> dict:
    refund = service.review_refund(refund_id, approve, reviewer)
    if not refund:
        raise HTTPException(status_code=404, detail="退款单不存在")
    return refund
