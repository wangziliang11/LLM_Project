from core.providers.base import ChatProvider, ImageProvider, VisionProvider, VideoProvider
from core.providers.mock_provider import MockChatProvider
from typing import Dict, Any

# 延迟导入，避免在缺少依赖时启动失败
try:
    from core.providers.siliconflow_provider import (
        SiliconFlowImageProvider,  # type: ignore
        SiliconFlowChatProvider,   # type: ignore
    )
except Exception:  # pragma: no cover
    SiliconFlowImageProvider = None  # type: ignore
    SiliconFlowChatProvider = None   # type: ignore

try:
    from core.providers.ollama_provider import OllamaProvider  # type: ignore
except Exception:  # pragma: no cover
    OllamaProvider = None  # type: ignore


class Router:
    """极简路由实现：根据配置与可用性选择 Provider。
    - 默认返回本地 MockChatProvider，保证开箱即用。
    - 当检测到配置时：
      - 文生图 → 硅基流动（SiliconFlow）
      - 文本拆分/聊天 → 优先硅基流动 Qwen；否则回退本地 Ollama；最后 Mock
    后续可扩展为按 routing.yaml 的优先级与能力标签打分路由。
    """

    def __init__(self, config: Dict[str, Any] | None = None):
        self.config = config or {}
        # 从 models.yaml 的 defaults 读取所需参数（不再依赖环境变量）
        defaults = (self.config.get("models") or {}).get("defaults", {})

        # Chat/Vision 默认使用 Mock，若可用再切换到 SiliconFlow 或 Ollama
        self._chat: ChatProvider = MockChatProvider()
        self._vision: VisionProvider | None = None
        self._image: ImageProvider | None = None
        self._video: VideoProvider | None = None

        # 尝试接入 SiliconFlow（Chat 优先）
        sflow_key = defaults.get("siliconflow_api_key")
        if sflow_key and SiliconFlowChatProvider is not None:
            try:
                base_url = (defaults.get("siliconflow_base_url") or "https://api.siliconflow.cn/v1").strip()
                chat_model = (defaults.get("siliconflow_chat_model") or "Qwen/Qwen3-14B").strip()
                self._chat = SiliconFlowChatProvider(api_key=sflow_key, base_url=base_url, model=chat_model)
            except Exception:
                # 初始化失败则保持为 Mock，后续再尝试 Ollama
                pass

        # 尝试接入 Ollama（Chat + Vision），仅当当前 chat 仍为 Mock 时
        if isinstance(self._chat, MockChatProvider) and OllamaProvider is not None:
            try:
                ollama_base = defaults.get("ollama_base_url")
                if isinstance(ollama_base, str):
                    ollama_base = ollama_base.strip()
                if ollama_base:
                    chat_model = (defaults.get("ollama_chat_model") or "llama3.2").strip()
                    vision_model = (defaults.get("ollama_vision_model") or "llama3.2-vision").strip()
                    ollama = OllamaProvider(base_url=ollama_base, chat_model=chat_model, vision_model=vision_model)
                    self._chat = ollama
                    self._vision = ollama
            except Exception:
                pass

        # 尝试接入 SiliconFlow（Image）
        if sflow_key and SiliconFlowImageProvider is not None:
            try:
                base_url = (defaults.get("siliconflow_base_url") or "https://api.siliconflow.cn/v1").strip()
                image_model = (defaults.get("siliconflow_image_model") or "stabilityai/stable-diffusion-xl-base-1.0").strip()
                self._image = SiliconFlowImageProvider(api_key=sflow_key, base_url=base_url, model=image_model)
            except Exception:
                # 若初始化失败则置空，工作流中会回退到本地 SVG 占位图
                self._image = None

    def chat(self) -> ChatProvider:
        return self._chat

    def image(self) -> ImageProvider | None:
        return self._image

    def vision(self) -> VisionProvider | None:
        return self._vision

    def video(self) -> VideoProvider | None:
        return self._video