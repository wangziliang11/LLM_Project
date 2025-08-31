from __future__ import annotations
import base64
from typing import Optional
import httpx

from .base import ChatProvider, VisionProvider


class OllamaProvider(ChatProvider, VisionProvider):
    """Ollama 本地模型提供商（支持 Chat 与 Vision）。

    - base_url: 如 http://localhost:11434
    - chat_model: 例如 llama3.2 / qwen2 / mistral 等
    - vision_model: 例如 llama3.2-vision / llava 等
    - 接口：/api/generate（非流式），对多模态传入 images: [b64]
    """

    def __init__(self, base_url: str = "http://localhost:11434", chat_model: str = "llama3.2", vision_model: str = "llama3.2-vision", timeout: float = 60.0):
        if not base_url:
            raise ValueError("Ollama base_url is required")
        self.base_url = base_url.rstrip("/")
        self.chat_model = chat_model
        self.vision_model = vision_model
        self.timeout = timeout
        self._client = httpx.Client(timeout=self.timeout)

    def chat(self, prompt: str, system: Optional[str] = None, model: Optional[str] = None) -> str:
        used_model = model or self.chat_model
        final_prompt = f"[System]\n{system}\n\n[User]\n{prompt}" if system else prompt
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": used_model,
            "prompt": final_prompt,
            "stream": False,
        }
        resp = self._client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "")

    def describe_image(self, image_bytes: bytes) -> str:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        url = f"{self.base_url}/api/generate"
        prompt = "Describe this image in Chinese with key objects, scene, style and mood."
        payload = {
            "model": self.vision_model,
            "prompt": prompt,
            "images": [b64],
            "stream": False,
        }
        resp = self._client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data.get("response", "")

    def __del__(self):
        try:
            self._client.close()
        except Exception:
            pass