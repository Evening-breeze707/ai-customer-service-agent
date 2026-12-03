import json
import re
import sqlite3
import time
import uuid
from typing import Any, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from . import service
from .config import DB_PATH
from .llm import get_llm
from .tools import (
    check_refund_eligibility,
    confirm_refund,
    create_refund_proposal,
    query_logistics,
    query_order,
)


class AgentState(TypedDict, total=False):
    session_id: str
    user_message: str
    intent: str
    order_no: str | None
    order: dict | None
    logistics: dict | None
    eligibility: dict | None
    proposal: dict | None
    refund: dict | None
    reply: str
    state: str
    actions: list[dict[str, Any]]
    tool_trace: list[dict[str, Any]]
    context: dict[str, Any]
    need_confirm: bool
    confirmed: bool
    idempotency_key: str | None
    should_end: bool


def _fallback_parse(text: str) -> tuple[str, str | None]:
    if re.search(r"退款|退货|退钱|申请退|想退", text):
        intent = "refund"
    elif re.search(r"物流|快递|到哪|发货|运单|签收", text):
        intent = "logistics"
    elif re.search(r"订单|买了|下单|查单|买了什么", text):
        intent = "order"
    else:
        intent = "unknown"

    match = re.search(r"\b([A-Z]{2}\d{9})\b", text, re.IGNORECASE)
    if not match:
        match = re.search(r"订单号?\s*[:：]?\s*([A-Za-z0-9-]{6,})", text)
    return intent, match.group(1).upper() if match else None


def _call_tool(state: AgentState, tool: Any, args: dict) -> dict:
    started = time.perf_counter()
    result = tool.invoke(args)
    latency_ms = int((time.perf_counter() - started) * 1000)
    trace = {
        "tool": tool.name,
        "args": args,
        "result": result,
        "latency_ms": latency_ms,
    }
    state.setdefault("tool_trace", []).append(trace)
    service.log_tool_call(state.get("session_id", ""), tool.name, args, result, latency_ms)
    return result


def understand(state: AgentState) -> AgentState:
    text = state["user_message"].strip()
    parsed: dict | None = None

    llm = get_llm()
    if llm is not None:
        try:
            response = llm.invoke([
                SystemMessage(content=(
                    "你是电商客服 Agent 的意图识别器。只输出 JSON，不要解释。"
                    "intent 只能是 order/logistics/refund/unknown，order_no 没有就填空字符串。"
                )),
                HumanMessage(content=text),
            ])
            content = str(response.content).strip()
            content = re.sub(r"^```json", "", content).strip()
            content = re.sub(r"```$", "", content).strip()
            candidate = json.loads(content)
            if candidate.get("intent") in {"order", "logistics", "refund", "unknown"}:
                parsed = candidate
        except Exception:
            parsed = None

    if parsed:
        intent = parsed["intent"]
        order_no = (parsed.get("order_no") or "").strip() or None
    else:
        intent, order_no = _fallback_parse(text)

    if not order_no:
        order_no = state.get("order_no")

    state["intent"] = intent
    state["order_no"] = order_no
    state["actions"] = []
    state["tool_trace"] = []
    state["context"] = {}
    state["reply"] = ""
    state["should_end"] = False
    state["need_confirm"] = False
    state["confirmed"] = False

    if intent == "unknown":
        state["reply"] = "我可以帮你查订单、查物流或申请退款。请告诉我订单号，例如 OD202412001。"
        state["state"] = "NEW"
        state["should_end"] = True
    elif not order_no:
        state["reply"] = "好的，请提供订单号，例如 OD202412001，我马上帮你查询。"
        state["state"] = "COLLECTING_ORDER"
        state["should_end"] = True
    else:
        state["state"] = "QUERYING"
    return state


def query_info(state: AgentState) -> AgentState:
    order_no = state["order_no"]
    order = _call_tool(state, query_order, {"order_no": order_no})
    state["order"] = order
    state["context"]["order"] = order

    if order.get("error"):
        state["reply"] = f"没有查到订单 {order_no}，请核对订单号后重试。"
        state["state"] = "CLOSED"
        state["should_end"] = True
        return state

    if state.get("intent") in ("logistics", "order"):
        logistics = _call_tool(state, query_logistics, {"order_no": order_no})
        state["logistics"] = logistics
        state["context"]["logistics"] = logistics
    return state


def check_rules(state: AgentState) -> AgentState:
    order_no = state["order_no"]
    eligibility = _call_tool(state, check_refund_eligibility, {"order_no": order_no})
    state["eligibility"] = eligibility
    state["context"]["eligibility"] = eligibility

    if eligibility.get("eligible"):
        proposal = _call_tool(state, create_refund_proposal, {
            "order_no": order_no,
            "amount": eligibility["suggested_amount"],
            "reason": "用户主动申请退款",
        })
        state["proposal"] = proposal
        state["context"]["proposal"] = proposal
        state["need_confirm"] = True
        state["state"] = "AWAIT_USER_CONFIRM"
        state["actions"] = [{"type": "show_proposal", "proposal_id": proposal["id"]}]
    else:
        state["need_confirm"] = False
        state["state"] = "CLOSED"
    return state


def human_confirm(state: AgentState) -> AgentState:
    if not state.get("need_confirm") or state.get("confirmed"):
        return state
    decision = interrupt({
        "type": "REFUND_CONFIRMATION",
        "proposal": state.get("proposal"),
        "eligibility": state.get("eligibility"),
    })
    if isinstance(decision, dict):
        state["confirmed"] = bool(decision.get("confirmed"))
        state["idempotency_key"] = decision.get("idempotency_key") or uuid.uuid4().hex
    else:
        state["confirmed"] = bool(decision)
        state["idempotency_key"] = uuid.uuid4().hex
    return state


def write_refund(state: AgentState) -> AgentState:
    if not state.get("confirmed"):
        state["state"] = "CANCELLED"
        state["reply"] = "已取消退款申请，订单保持原状。"
        state["refund"] = None
        state["need_confirm"] = False
        return state

    proposal = state["proposal"]
    eligibility = state.get("eligibility") or {}
    refund = _call_tool(state, confirm_refund, {
        "proposal_id": proposal["id"],
        "order_no": proposal["order_no"],
        "amount": proposal["amount"],
        "reason": proposal.get("reason", ""),
        "idempotency_key": state.get("idempotency_key") or uuid.uuid4().hex,
        "requires_human_review": bool(eligibility.get("requires_human_review")),
    })
    state["refund"] = refund
    state["context"]["refund"] = refund
    state["need_confirm"] = False
    state["actions"] = [{"type": "show_refund", "refund_id": refund["id"]}]

    if refund["status"] == "PENDING_REVIEW":
        state["state"] = "AWAIT_AGENT_REVIEW"
        state["reply"] = (
            f"退款申请已提交，退款单 {refund['id']} 因金额超过自动通过阈值，"
            "已进入客服人工审核队列，预计 1 个工作日内处理。"
        )
    else:
        state["state"] = "REFUND_CREATED"
        state["reply"] = (
            f"退款申请已创建，退款单 {refund['id']}，金额 ¥{refund['amount']:.2f}，"
            "将原路退回，预计 1-3 个工作日到账。"
        )
    return state


def generate_reply(state: AgentState) -> AgentState:
    if state.get("reply"):
        return state

    intent = state.get("intent")
    order = state.get("order") or {}
    logistics = state.get("logistics") or {}
    eligibility = state.get("eligibility") or {}

    if intent == "order":
        state["reply"] = (
            f"查到订单 {order.get('order_no')}：{order.get('item_name')}，"
            f"金额 ¥{float(order.get('amount', 0)):.2f}，当前状态 {order.get('status')}。"
        )
    elif intent == "logistics":
        timeline = logistics.get("timeline") or []
        latest = timeline[-1]["status"] if timeline else logistics.get("status", "未知")
        state["reply"] = (
            f"订单 {order.get('order_no')} 的物流状态是 {latest}。"
            f"承运商 {logistics.get('carrier')}，运单号 {logistics.get('tracking_no')}。"
        )
    elif intent == "refund" and eligibility.get("eligible"):
        state["reply"] = "该订单符合退款条件，退款方案已展示，请确认后再提交。"
    elif intent == "refund":
        reasons = "；".join(eligibility.get("reasons") or ["暂不符合退款条件"])
        state["reply"] = f"很抱歉，该订单暂不支持退款：{reasons}。"
    else:
        state["reply"] = "我已收到你的问题，但暂时无法识别，请补充订单号或换个说法。"

    return state


def route_after_understand(state: AgentState) -> str:
    return "generate_reply" if state.get("should_end") else "query_info"


def route_after_query(state: AgentState) -> str:
    if state.get("should_end"):
        return "generate_reply"
    return "check_rules" if state.get("intent") == "refund" else "generate_reply"


def route_after_rules(state: AgentState) -> str:
    return "human_confirm" if state.get("need_confirm") else "generate_reply"


def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("understand", understand)
    builder.add_node("query_info", query_info)
    builder.add_node("check_rules", check_rules)
    builder.add_node("human_confirm", human_confirm)
    builder.add_node("write_refund", write_refund)
    builder.add_node("generate_reply", generate_reply)

    builder.add_edge(START, "understand")
    builder.add_conditional_edges("understand", route_after_understand, {
        "query_info": "query_info",
        "generate_reply": "generate_reply",
    })
    builder.add_conditional_edges("query_info", route_after_query, {
        "check_rules": "check_rules",
        "generate_reply": "generate_reply",
    })
    builder.add_conditional_edges("check_rules", route_after_rules, {
        "human_confirm": "human_confirm",
        "generate_reply": "generate_reply",
    })
    builder.add_edge("human_confirm", "write_refund")
    builder.add_edge("write_refund", "generate_reply")
    builder.add_edge("generate_reply", END)

    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    saver = SqliteSaver(conn)
    saver.setup()
    return builder.compile(checkpointer=saver)


GRAPH = build_graph()
