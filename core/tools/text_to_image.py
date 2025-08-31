from typing import List
from urllib.parse import quote
import html


def _svg_for_prompt(text: str, style: str = "painterly", width: int = 768, height: int = 512) -> str:
    # 简单风格到配色映射
    palette = {
        "painterly": ("#fdf2f8", "#a78bfa"),
        "watercolor": ("#e0f2fe", "#60a5fa"),
        "comic": ("#fef9c3", "#fb7185"),
        "noir": ("#111827", "#6b7280"),
        "sketch": ("#ffffff", "#1f2937"),  # 简笔画：白底+深灰线
    }
    bg, fg = palette.get(style, ("#f1f5f9", "#0ea5e9"))
    safe_text = html.escape(text)

    if style == "sketch":
        # 简笔画风格：白底、深灰描边、手绘感虚线边框
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">
  <rect width="100%" height="100%" fill="{bg}"/>
  <rect x="16" y="16" width="{width-32}" height="{height-32}" rx="8" ry="8" fill="none" stroke="{fg}" stroke-width="2" stroke-dasharray="6 6"/>
  <g font-family="Courier New, monospace" fill="{fg}">
    <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" font-size="26">
      {safe_text}
    </text>
  </g>
</svg>'''
    else:
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg}"/>
      <stop offset="100%" stop-color="{fg}"/>
    </linearGradient>
  </defs>
  <rect width="100%" height="100%" fill="url(#g)"/>
  <rect x="24" y="24" width="{width-48}" height="{height-48}" rx="16" ry="16" fill="rgba(255,255,255,0.25)"/>
  <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" font-size="24" font-family="Segoe UI, Arial" fill="#111827">
    {safe_text}
  </text>
</svg>'''
    # 转为 data URL
    return "data:image/svg+xml;utf8," + quote(svg)


def text_to_image(prompts: List[str], style: str = "painterly") -> List[str]:
    """基于本地 SVG 生成的演示版文生图，返回 data URL 列表。"""
    return [_svg_for_prompt(p, style=style) for p in prompts]