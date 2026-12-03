from langchain_openai import ChatOpenAI

from .config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL

_client: ChatOpenAI | None = None


def get_llm() -> ChatOpenAI | None:
    """无 API Key 时返回 None，由规则解析器兜底，保证演示可复现。"""
    global _client
    if not LLM_API_KEY:
        return None
    if _client is None:
        _client = ChatOpenAI(
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
            model=LLM_MODEL,
            temperature=0,
            timeout=20,
            max_retries=1,
        )
    return _client
