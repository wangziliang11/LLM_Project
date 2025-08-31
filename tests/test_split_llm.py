from typing import Optional

from core.agents.router import Router
from core.providers.base import ChatProvider
from core.tools.text_split import split_summary_llm


class DummyProvider(ChatProvider):
    def __init__(self, reply: str):
        self.reply = reply
        self.last_prompt: Optional[str] = None
        self.last_system: Optional[str] = None
        self.last_model: Optional[str] = None

    def chat(self, prompt: str, system: Optional[str] = None, model: Optional[str] = None) -> str:
        self.last_prompt = prompt
        self.last_system = system
        self.last_model = model
        return self.reply


class ErrorProvider(ChatProvider):
    def chat(self, prompt: str, system: Optional[str] = None, model: Optional[str] = None) -> str:
        raise RuntimeError("Simulated provider failure")


def test_split_summary_llm_basic():
    router = Router(config={})
    router._chat = DummyProvider("- 第一条\n- 第二条\n- 第三条")  # type: ignore[attr-defined]

    beats = split_summary_llm("这是一个很长的中文故事文本……", max_beats=2, router=router)

    assert isinstance(beats, list)
    assert 1 <= len(beats) <= 2
    assert beats[0].startswith("第一")
    meta = getattr(router, "_last_split_meta", None)
    assert meta and meta.get("used_llm") is True
    assert meta.get("provider_chat") == type(router._chat).__name__  # type: ignore[attr-defined]


def test_split_summary_llm_overrides():
    cfg = {
        "models": {
            "defaults": {
                "split_system_prompt": "系统提示-覆盖：只输出项目符号列表。",
                "split_temperature": 0.9,
            }
        }
    }
    router = Router(config=cfg)
    dummy = DummyProvider("- 第一点\n- 第二点")
    router._chat = dummy  # type: ignore[attr-defined]

    beats = split_summary_llm("请将我拆分为两条", max_beats=2, router=router)

    assert len(beats) == 2
    # 验证系统提示被覆盖且包含温度对生成风格的引导语
    assert dummy.last_system and "系统提示-覆盖" in dummy.last_system
    assert "可以适度发挥想象" in dummy.last_system

    meta = getattr(router, "_last_split_meta", None)
    assert meta and meta.get("used_llm") is True
    assert meta.get("provider_chat") == type(router._chat).__name__  # type: ignore[attr-defined]


def test_split_summary_llm_fallback():
    router = Router(config={})
    router._chat = ErrorProvider()  # type: ignore[attr-defined]

    beats = split_summary_llm("小明来到森林。发现小鹿受伤！他决定帮助？最后一起回家。", max_beats=3, router=router)

    # 回退到启发式也应返回非空列表
    assert 1 <= len(beats) <= 3
    meta = getattr(router, "_last_split_meta", None)
    assert meta and meta.get("used_llm") is False
    assert meta.get("provider_chat") == "heuristic-local"


if __name__ == "__main__":
    test_split_summary_llm_basic()
    test_split_summary_llm_overrides()
    test_split_summary_llm_fallback()
    print("LLM split tests passed!")