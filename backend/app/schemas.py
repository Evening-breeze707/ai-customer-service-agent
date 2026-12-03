from typing import Any, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str = Field(min_length=1)


class RefundConfirmRequest(BaseModel):
    session_id: str
    proposal_id: str
    idempotency_key: str
    confirmed: bool = True


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    state: str
    intent: str = "unknown"
    actions: list[dict[str, Any]] = Field(default_factory=list)
    tool_trace: list[dict[str, Any]] = Field(default_factory=list)
    proposal: Optional[dict[str, Any]] = None
    context: dict[str, Any] = Field(default_factory=dict)


class RefundOut(BaseModel):
    id: str
    order_no: str
    amount: float
    reason: str
    status: str
    idempotency_key: str
    created_at: str
    reviewed_at: Optional[str] = None
    reviewer: Optional[str] = None
