import os

os.environ["LLM_PROVIDER"] = "demo"
os.environ["SRM_DEMO_MODE"] = "true"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.agent.srm_agent import SRMAgent


def test_demo_agent_explains_supported_actions_without_llm():
    agent = SRMAgent()
    answer = agent.chat("چه کاری می‌توانی انجام بدهی؟")
    assert "حالت نمایشی فعال است" in answer
    assert "کلید سرویس هوش مصنوعی" in answer
