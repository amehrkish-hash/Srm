"""LangGraph SRM agent with provider keys kept server-side and a deterministic demo mode."""

import os
from typing import Annotated, Sequence, TypedDict

try:
    from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
except ImportError:  # demo-only mode does not require the LangChain stack
    class BaseMessage:
        def __init__(self, content: str):
            self.content = content
    class HumanMessage(BaseMessage):
        pass
    class SystemMessage(BaseMessage):
        pass

try:
    from langgraph.graph import END, StateGraph
    from langgraph.prebuilt import ToolNode
    from langgraph.graph.message import add_messages
except ImportError:  # demo-only environments may omit LangGraph
    END = None
    StateGraph = None
    ToolNode = None
    add_messages = None

from app.tools.srm_tools import (
    SRM_TOOLS,
    get_critical_parts_at_risk,
    get_inventory_status,
    get_management_summary,
    get_supplier_performance,
    search_part,
    suggest_purchase,
)


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


SYSTEM_PROMPT = """تو دستیار تخصصی بازرگانی پارس فولاد سبزوار هستی.
همیشه فارسی پاسخ بده. برای اطلاعات موجودی، قطعات، تامین‌کنندگان و پیشنهاد خرید فقط از ابزارهای متصل به داده‌ها استفاده کن و حدس نزن.
هیچ سفارش خرید یا تغییر داده‌ای را به‌عنوان اقدام انجام‌شده اعلام نکن؛ ابزارهای گفتگو فقط برای تحلیل و خواندن طراحی شده‌اند.
ارقام و واحد پول را دقیق و با توجه به داده منبع نمایش بده. داده‌های نمونه را واقعی معرفی نکن."""


def get_llm():
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
    if provider == "demo" or os.getenv("SRM_DEMO_MODE", "false").lower() == "true":
        raise RuntimeError("Demo mode does not require an LLM client.")
    try:
        from langchain_openai import ChatOpenAI
    except ImportError as exc:
        raise RuntimeError("Install requirements.txt to enable live AI mode.") from exc
    if provider == "deepseek":
        api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("DEEPSEEK_API_KEY is missing. Configure it in .env or enable demo mode.")
        return ChatOpenAI(
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            api_key=api_key,
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            temperature=0.2,
            timeout=45,
            max_retries=2,
        )
    if provider != "openai":
        raise RuntimeError("LLM_PROVIDER must be openai, deepseek, or demo.")
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing. Configure it in .env or enable demo mode.")
    return ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        api_key=api_key,
        temperature=0.2,
        timeout=45,
        max_retries=2,
    )


def create_srm_agent():
    if StateGraph is None or ToolNode is None:
        raise RuntimeError("LangGraph is not installed. Install requirements.txt for live AI mode.")
    llm_with_tools = get_llm().bind_tools(SRM_TOOLS)

    def agent_node(state: AgentState):
        messages = state["messages"]
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    tool_node = ToolNode(SRM_TOOLS)

    def should_continue(state: AgentState):
        last_message = state["messages"][-1]
        return "tools" if getattr(last_message, "tool_calls", None) else END

    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    workflow.add_edge("tools", "agent")
    return workflow.compile()


class SRMAgent:
    """An instance must be owned by one authenticated Streamlit session only."""

    def __init__(self):
        self.demo_mode = (
            os.getenv("LLM_PROVIDER", "openai").strip().lower() == "demo"
            or os.getenv("SRM_DEMO_MODE", "false").lower() == "true"
        )
        self.app = None if self.demo_mode else create_srm_agent()
        self.conversation_history: list[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT)]

    def _demo_chat(self, message: str) -> str:
        """Rule-based data-backed assistant for offline demonstrations, not an LLM."""
        q = (message or "").strip().lower()
        if any(term in q for term in ("خلاصه", "مدیریتی", "وضعیت کلی", "گزارش")):
            return get_management_summary() + "\n\n[حالت نمایشی: پاسخ بر اساس داده‌های نمونه محلی است.]"
        if any(term in q for term in ("بحرانی", "ریسک", "توقف", "خطر")):
            return get_critical_parts_at_risk() + "\n\n[حالت نمایشی: پاسخ بر اساس داده‌های نمونه محلی است.]"
        if any(term in q for term in ("پیشنهاد خرید", "خرید هوشمند", "چه بخریم")):
            return suggest_purchase(only_critical=True, top_n=10) + "\n\n[حالت نمایشی: این خروجی پیش‌فاکتور یا سفارش خرید نیست.]"
        if any(term in q for term in ("تامین‌کننده", "تأمین‌کننده", "فروشنده")):
            return get_supplier_performance() + "\n\n[حالت نمایشی: پاسخ بر اساس داده‌های نمونه محلی است.]"
        if any(term in q for term in ("موجودی", "انبار", "زیر نقطه سفارش")):
            return get_inventory_status(only_below_reorder=True) + "\n\n[حالت نمایشی: پاسخ بر اساس داده‌های نمونه محلی است.]"
        if any(term in q for term in ("جستجو", "پیدا کن", "قطعه")):
            query = message
            for marker in ("جستجوی", "جستجو", "پیدا کن", "قطعه"):
                query = query.replace(marker, " ")
            query = query.strip(" ؟?،,.")
            if query:
                return search_part(query) + "\n\n[حالت نمایشی: پاسخ بر اساس داده‌های نمونه محلی است.]"
        return (
            "حالت نمایشی فعال است و کلید سرویس هوش مصنوعی تنظیم نشده. می‌توانید درباره موجودی، "
            "قطعات بحرانی، پیشنهاد خرید یا عملکرد تأمین‌کنندگان سؤال کنید. این حالت از قواعد ساده "
            "و داده‌های نمونه استفاده می‌کند و جایگزین مدل زبانی زنده نیست."
        )

    def chat(self, user_message: str) -> str:
        if not isinstance(user_message, str) or not user_message.strip():
            raise ValueError("پیام خالی است.")
        if len(user_message) > 4000:
            raise ValueError("طول پیام بیش از حد مجاز است (۴۰۰۰ نویسه).")
        if self.demo_mode:
            answer = self._demo_chat(user_message)
            self.conversation_history.extend([HumanMessage(content=user_message), HumanMessage(content=f"[DEMO RESPONSE]\n{answer}")])
            return answer

        # Keep the complete LangGraph result, including AI tool calls and ToolMessages.
        # Dropping ToolMessages makes subsequent invocations invalid for tool-call turns.
        self.conversation_history.append(HumanMessage(content=user_message))
        result = self.app.invoke({"messages": self.conversation_history})
        self.conversation_history = list(result["messages"])
        final_message = self.conversation_history[-1]
        return str(final_message.content)

    def reset(self):
        self.conversation_history = [SystemMessage(content=SYSTEM_PROMPT)]
