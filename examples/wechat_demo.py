from pathlib import Path
from core.workflows.wechat_story import run_wechat_story
from core.config import load_all_configs
from core.agents.router import Router

if __name__ == "__main__":
    sample = """
    小明在森林里散步，偶遇一只受伤的小鹿，他决定帮助它。他把小鹿带到附近小屋，对其进行包扎。天色渐暗，小明陪着小鹿一起休息，窗外星光点点。第二天清晨，小鹿恢复了精神，朝小明点头致谢。他们在林间小路告别，小明继续踏上回家的旅程。
    """.strip()

    # 加载配置（包含 env 与 models.defaults），并注入 Router，确保可读取到 SILICONFLOW_API_KEY
    base_dir = Path(__file__).resolve().parents[1]
    cfg = load_all_configs(base_dir / "config")
    router = Router(config=cfg)

    result = run_wechat_story(sample, style="watercolor", max_beats=5, router=router)

    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / "story.html").write_text(result["article_html"], encoding="utf-8")
    print("生成完成: out/story.html")
    print("provider:", result.get("meta", {}).get("provider"))