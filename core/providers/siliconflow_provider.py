from __future__ import annotations
import base64
from typing import Optional
import httpx

from .base import ImageProvider, ChatProvider


class SiliconFlowImageProvider(ImageProvider):
    """SiliconFlow 文生图适配器（使用 OpenAI 兼容的 images API）。

    依赖：
      - api_key: 环境变量或配置中提供的 SILICONFLOW_API_KEY
      - base_url: 默认 https://api.siliconflow.cn/v1
      - model: 例如 stabilityai/stable-diffusion-xl-base-1.0
    """

    def __init__(self, api_key: str, base_url: str = "https://api.siliconflow.cn/v1", model: str = "stabilityai/stable-diffusion-xl-base-1.0", timeout: float = 60.0):
        if not api_key:
            raise ValueError("SiliconFlow api_key is required")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._client = httpx.Client(timeout=self.timeout)

    def text_to_image(self, prompt: str, style: Optional[str] = None) -> bytes:
        # 风格映射：使用更强的正向描述 + 抑制项（以自然语言融入 prompt，避免非兼容字段）
        style_prefix = None
        if style:
            m = style.strip().lower()
            if m in ("sketch", "lineart", "stickman", "simple"):
                style_prefix = (
                    "A black-and-white line art sketch, simple outlines, minimal details, ink pen drawing, white background. "
                    "No color, no shading, no gradients, no photorealism."
                )
            elif m == "watercolor":
                style_prefix = (
                    "A soft watercolor painting style with translucent washes, paper texture, soft edges, gentle bleeding. "
                    "Avoid hard outlines and heavy shading."
                )
            elif m == "comic":
                style_prefix = (
                    "A comic book style illustration with bold ink outlines, flat colors, cel shading, halftone dots, high contrast. "
                    "Not photorealistic."
                )
            elif m == "noir":
                style_prefix = (
                    "A noir film style image: monochrome black-and-white, high contrast, dramatic shadows, grainy texture, cinematic lighting. "
                    "No color."
                )
            elif m == "painterly":
                style_prefix = (
                    "A painterly style with visible brushstrokes, soft edges, artistic impression, harmonious palette. "
                    "Not photorealistic."
                )

        combined_prompt = f"{style_prefix} {prompt}".strip() if style_prefix else prompt

        payload = {
            "model": self.model,
            "prompt": combined_prompt,
            "size": "1024x1024",
            # 有些模型/网关不一定返回 b64_json，这里依然声明期望，解析时做兼容
            "response_format": "b64_json",
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/images/generations"
        resp = self._client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

        # 兼容多种返回：
        # - OpenAI 风格：{"data": [{"b64_json": "..."}]} 或 {"data": [{"url": "..."}]}
        # - SiliconFlow 风格：{"images": [{"b64_json": "..."}]} 或 {"images": [{"url": "..."}]}
        def _fetch_url(u: str) -> bytes:
            r = self._client.get(u)
            r.raise_for_status()
            return r.content

        # 优先解析 data 数组
        try:
            if isinstance(data, dict):
                arr = data.get("data")
                if isinstance(arr, list) and arr:
                    first = arr[0]
                    if isinstance(first, dict):
                        if "b64_json" in first and first["b64_json"]:
                            return base64.b64decode(first["b64_json"]) 
                        if "url" in first and first["url"]:
                            return _fetch_url(first["url"]) 
                # 再尝试 images 数组
                arr2 = data.get("images")
                if isinstance(arr2, list) and arr2:
                    first2 = arr2[0]
                    if isinstance(first2, dict):
                        if "b64_json" in first2 and first2["b64_json"]:
                            return base64.b64decode(first2["b64_json"]) 
                        if "url" in first2 and first2["url"]:
                            return _fetch_url(first2["url"]) 
        except Exception as e:
            raise RuntimeError(f"SiliconFlow image response parse error: {data}") from e

        # 两类结构都不存在，报错
        raise RuntimeError(f"SiliconFlow image response parse error: {data}")

    def __del__(self):
        try:
            self._client.close()
        except Exception:
            pass


class SiliconFlowChatProvider(ChatProvider):
    """SiliconFlow Chat 适配器（OpenAI Chat Completions 兼容）。

    - 使用 /chat/completions 接口
    - 默认模型：Qwen/Qwen3-14B
    """

    def __init__(self, api_key: str, base_url: str = "https://api.siliconflow.cn/v1", model: str = "Qwen/Qwen3-14B", timeout: float = 60.0):
        if not api_key:
            raise ValueError("SiliconFlow api_key is required")
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._client = httpx.Client(timeout=self.timeout)

    def chat(self, prompt: str, system: Optional[str] = None, model: Optional[str] = None) -> str:
        used_model = model or self.model
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": used_model,
            "messages": messages,
            "temperature": 0.3,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"
        resp = self._client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        try:
            content = data["choices"][0]["message"]["content"].strip()
        except Exception as e:
            raise RuntimeError(f"SiliconFlow chat response parse error: {data}") from e
        return content

    def __del__(self):
        try:
            self._client.close()
        except Exception:
            pass