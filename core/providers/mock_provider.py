from .base import ChatProvider

class MockChatProvider(ChatProvider):
    """本地演示用的简易 Provider：不调用外部 API，返回朴素摘要。"""

    def chat(self, prompt: str, system: str | None = None, model: str | None = None) -> str:
        # 非严格的演示：将 prompt 按句号拆分并提取前若干句
        import re
        text = prompt
        parts = [p.strip() for p in re.split(r"[。！？!?\n]+", text) if p.strip()]
        bullets = [p[:30] + ("…" if len(p) > 30 else "") for p in parts[:8]]
        return "\n".join(f"- {b}" for b in bullets)