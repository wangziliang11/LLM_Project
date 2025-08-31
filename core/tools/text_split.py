from typing import List, Optional, TYPE_CHECKING
import re

if TYPE_CHECKING:
    # 仅用于类型标注，避免运行时强依赖
    from core.agents.router import Router


def split_summary(text: str, max_beats: int = 6) -> List[str]:
    """无需外部模型的启发式拆分与摘要：
    - 依据中英文句号/叹号/问号/换行分句
    - 合并为最多 max_beats 个要点
    - 每个要点限制到 ~30 字以内
    """
    raw = [s.strip() for s in re.split(r"[。！？!?；;…\n]+", text) if s.strip()]
    if not raw:
        return []
    # 合并成最多 max_beats 段
    if len(raw) > max_beats:
        # 粗略聚合：按均匀步长合并
        step = len(raw) / max_beats
        groups = []
        start = 0.0
        for i in range(max_beats):
            end = round((i + 1) * step)
            chunk = "，".join(raw[round(start):end])
            groups.append(chunk)
            start = (i + 1) * step
        raw = groups
    # 压缩为一句话
    beats = []
    for seg in raw:
        # 取前 30 字左右
        seg = seg.strip()
        if len(seg) > 30:
            seg = seg[:30] + "…"
        beats.append(seg)
    return beats


# ---- LLM 驱动的拆分能力（硅基 Qwen、Ollama、本地 Mock 均可通过 Router.chat 统一访问）----
SYS_PROMPT_SPLIT = (
    "你是一名擅长将长文本拆解为剧情要点的中文写作助理。"
    "请将用户提供的故事内容拆解为不超过 max_beats 条的一句话总结列表，"
    "每条尽量 20-30 字，精炼明确，避免代词指代不清。"
    "仅输出使用连字符开头的项目符号列表（- 句子），不要输出其它说明。"
)


def _parse_bullets_llm(text: str, max_beats: int) -> List[str]:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    bullets: List[str] = []
    for l in lines:
        if l.startswith("- ") or l.startswith("• ") or l.startswith("* "):
            item = l[2:].strip()
            if item:
                bullets.append(item)
        else:
            # 如果模型未严格按要求输出，则兜底尝试切分
            if len(l) > 0:
                bullets.append(l)
    # 限制数量与长度
    bullets = bullets[:max_beats]
    trimmed: List[str] = []
    for b in bullets:
        b = b.replace("\u3000", " ").strip()
        if len(b) > 30:
            b = b[:30] + "…"
        trimmed.append(b)
    return trimmed


def split_summary_llm(text: str, max_beats: int = 6, router: Optional["Router"] = None) -> List[str]:
    """使用 Router.chat（硅基/本地大模型）进行文本拆分，失败时回退启发式。

    - 优先经由 Router.chat() 选择到的 ChatProvider（如 SiliconFlow Qwen、Ollama、或 Mock）。
    - 让模型输出项目符号列表，再进行稳健解析。
    - 若调用失败或解析为空，回退到本地启发式 split_summary。
    - 支持从 models.yaml 读取覆盖：
      - defaults.split_system_prompt: 覆盖系统提示词
      - defaults.split_temperature: 浮点温度（用于提示词内的“创造性”提示，不直接传递给 Provider）
    """
    # 默认认为使用本地启发式，最终写回 router._last_split_meta
    if router is None:
        return split_summary(text, max_beats=max_beats)

    # 读取覆盖配置
    cfg = getattr(router, "config", {}) or {}
    defaults = (cfg.get("models") or {}).get("defaults") or {}
    sys_override = defaults.get("split_system_prompt")
    temp = defaults.get("split_temperature")

    system = (sys_override or SYS_PROMPT_SPLIT).replace("max_beats", str(max_beats))
    if isinstance(temp, (int, float)):
        # 将温度意图融入系统提示，影响生成风格（不改 Provider 签名）
        if float(temp) <= 0.3:
            system += "请尽量保持确定性与一致性，减少发挥。"
        elif float(temp) >= 0.8:
            system += "可以适度发挥想象，允许更具创造性的表述。"
        else:
            system += "在准确与创造之间保持平衡。"

    provider = router.chat()
    provider_name = type(provider).__name__

    try:
        prompt = (
            f"请将以下文本拆分为不超过 {max_beats} 条的一句话总结，"
            "使用连字符 - 开头的项目符号列表输出：\n\n" + text
        )
        content = provider.chat(prompt, system=system, model=None)
        beats = _parse_bullets_llm(content, max_beats=max_beats)
        if not beats:
            # 解析失败时回退
            beats = split_summary(text, max_beats=max_beats)
            setattr(router, "_last_split_meta", {"provider_chat": "heuristic-local", "used_llm": False})
            return beats
        setattr(router, "_last_split_meta", {"provider_chat": provider_name, "used_llm": True})
        return beats
    except Exception:
        # 任何异常都回退
        beats = split_summary(text, max_beats=max_beats)
        setattr(router, "_last_split_meta", {"provider_chat": "heuristic-local", "used_llm": False})
        return beats


def split_summary_auto(text: str, max_beats: int = 6, router: Optional["Router"] = None) -> List[str]:
    """自动拆分：若提供 Router 则调用大模型，否则使用启发式。"""
    if router:
        return split_summary_llm(text, max_beats=max_beats, router=router)
    return split_summary(text, max_beats=max_beats)