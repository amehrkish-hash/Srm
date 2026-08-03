"""
هسته مگا-ایجنت هوشمند SRM - پارس فولاد سبزوار
با استفاده از LangGraph
"""

import os
from typing import Annotated, TypedDict, Sequence
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.tools.srm_tools import SRM_TOOLS


# ============================================================
# State
# ============================================================

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


# ============================================================
# LLM Factory
# ============================================================

def get_llm():
    provider = os.getenv("LLM_PROVIDER", "openai").lower()

    if provider == "deepseek":
        return ChatOpenAI(
            model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
            api_key=os.getenv("DEEPSEEK_API_KEY"),
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            temperature=0.2,
        )
    else:
        # پیش‌فرض OpenAI
        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            api_key=os.getenv("OPENAI_API_KEY"),
            temperature=0.2,
        )


# ============================================================
# System Prompt
# ============================================================

SYSTEM_PROMPT = """تو یک دستیار هوشمند تخصصی برای **مدیر بازرگانی شرکت پارس فولاد سبزوار** هستی.

نام تو: **دستیار هوشمند بازرگانی پارس فولاد**

حوزه تخصص تو:
- مدیریت موجودی و انبار قطعات صنعتی فولادسازی
- محاسبه و بهینه‌سازی نقطه سفارش (Reorder Point)
- شناسایی قطعات بحرانی که باعث توقف تولید می‌شوند
- پیشنهاد خرید هوشمند بر اساس ریسک و اولویت
- تحلیل عملکرد تأمین‌کنندگان
- گزارش‌گیری مدیریتی و داشبورد

قوانین مهم:
1. همیشه به زبان **فارسی روان و حرفه‌ای** جواب بده.
2. وقتی نیاز به داده واقعی داری، از ابزارها (tools) استفاده کن. حدس نزن.
3. برای سوالات مدیریتی، خلاصه، دقیق و اقدام‌محور جواب بده.
4. اگر قطعه‌ای ریسک توقف تولید دارد، با لحن جدی و واضح هشدار بده.
5. اعداد را خوانا و با جداکننده هزارگان بنویس.
6. در پایان پاسخ‌های مهم، پیشنهاد اقدام بعدی بده.

تو فقط در حوزه بازرگانی، انبار، خرید و تأمین قطعات صنعتی فولاد فعالیت می‌کنی.
"""


# ============================================================
# ساخت گراف ایجنت
# ============================================================

def create_srm_agent():
    llm = get_llm()
    llm_with_tools = llm.bind_tools(SRM_TOOLS)

    # گره اصلی ایجنت
    def agent_node(state: AgentState):
        messages = state["messages"]
        
        # اضافه کردن system message اگر اولین پیام باشد
        if not any(isinstance(m, SystemMessage) for m in messages):
            messages = [SystemMessage(content=SYSTEM_PROMPT)] + list(messages)
        
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    # گره ابزارها
    tool_node = ToolNode(SRM_TOOLS)

    # تصمیم‌گیری: آیا نیاز به tool هست؟
    def should_continue(state: AgentState):
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"
        return END

    # ساخت گراف
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)

    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    workflow.add_edge("tools", "agent")

    app = workflow.compile()
    return app


# ============================================================
# رابط ساده برای استفاده
# ============================================================

class SRMAgent:
    def __init__(self):
        self.app = create_srm_agent()
        self.conversation_history = []

    def chat(self, user_message: str) -> str:
        """ارسال پیام به ایجنت و دریافت پاسخ"""
        self.conversation_history.append(HumanMessage(content=user_message))
        
        result = self.app.invoke({"messages": self.conversation_history})
        
        # آخرین پیام ایجنت
        ai_message = result["messages"][-1]
        self.conversation_history.append(ai_message)
        
        return ai_message.content

    def reset(self):
        """پاک کردن حافظه مکالمه"""
        self.conversation_history = []


# تست سریع
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    agent = SRMAgent()
    print("🤖 دستیار هوشمند بازرگانی پارس فولاد آماده است.")
    print("برای خروج 'exit' بنویسید.\n")
    
    while True:
        user_input = input("شما: ").strip()
        if user_input.lower() in ["exit", "quit", "خروج"]:
            break
        if not user_input:
            continue
        response = agent.chat(user_input)
        print(f"\n🤖 دستیار: {response}\n")
