from typing import Dict, Any
from core.tools.text_split import split_summary_auto
from core.tools.text_to_image import text_to_image as local_text_to_image
from core.agents.router import Router
import base64


def compose_story_article(beats: list[str], images: list[str]) -> str:
    # 组装为简单的图文 HTML
    blocks = []
    for i, (b, img) in enumerate(zip(beats, images), 1):
        blocks.append(
            f"""
            <figure class="block">
              <img src="{img}" alt="scene-{i}"/>
              <figcaption>{b}</figcaption>
            </figure>
            """
        )
    html = f"""
    <article class="story">
      <h1>图文故事</h1>
      {''.join(blocks)}
    </article>
    """
    return html


def _bytes_to_data_url(data: bytes, mime: str = "image/png") -> str:
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{b64}"


def run_wechat_story(text: str, style: str = "painterly", max_beats: int = 6, router: Router | None = None) -> Dict[str, Any]:
    router = router or Router()

    # 第一步：统一调用文本拆分（优先 LLM，失败回退本地启发式）
    beats = split_summary_auto(text, max_beats=max_beats, router=router)
    last_meta = getattr(router, "_last_split_meta", None) or {}
    provider_chat = last_meta.get("provider_chat", "heuristic-local")

    # 第二步：根据要点用硅基流动 Kolors 文生图，失败则回退 SVG
    img_provider = router.image()
    images: list[str]
    provider_image = "mock-local"
    used_remote_any = False
    if img_provider is not None:
        gen_bytes: list[bytes | None] = []
        for b in beats:
            try:
                img = img_provider.text_to_image(b, style=style)
                gen_bytes.append(img)
            except Exception:
                gen_bytes.append(None)
        # 判断是否至少成功生成过一张远程图片
        used_remote_any = any(isinstance(b, (bytes, bytearray)) for b in gen_bytes)
        images = [
            _bytes_to_data_url(b) if isinstance(b, (bytes, bytearray)) else local_text_to_image([beats[i]], style=style)[0]
            for i, b in enumerate(gen_bytes)
        ]
        provider_image = "siliconflow" if used_remote_any else "mock-local"
    else:
        images = local_text_to_image(beats, style=style)

    article_html = compose_story_article(beats, images)
    return {
        "beats": beats,
        "images": images,
        "article_html": article_html,
        "meta": {
            "style": style,
            "max_beats": max_beats,
            "provider": provider_image,
            "provider_chat": provider_chat,
            "provider_image_used_llm": used_remote_any,
        },
    }