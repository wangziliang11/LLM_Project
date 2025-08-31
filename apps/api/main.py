from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from pathlib import Path
import os
from starlette.middleware.base import BaseHTTPMiddleware
from .schemas import StoryRequest, StoryResponse
from core.workflows.wechat_story import run_wechat_story
from core.agents.router import Router
from core.config import load_all_configs

BASE_DIR = Path(__file__).resolve().parents[2]
WEB_DIR = BASE_DIR / "apps" / "web"

app = FastAPI(title="Multi-Model AI Agent Platform", version="0.1.0")

# CORS（前端本地访问时可用）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 本地开发禁用静态资源缓存（默认开启，可通过设置 DEV_DISABLE_CACHE=0 关闭）
class _NoCacheForWeb(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path.startswith("/web/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response
if os.environ.get("DEV_DISABLE_CACHE", "1") == "1":
    app.add_middleware(_NoCacheForWeb)
# 静态前端（挂载到 /web，避免覆盖 /api）
app.mount("/web", StaticFiles(directory=str(WEB_DIR), html=True), name="web")

# 根路径跳转到控制台
@app.get("/")
def index():
    return RedirectResponse(url="/web/")

# 初始化路由器与配置
@app.on_event("startup")
def on_startup():
    cfg = load_all_configs(BASE_DIR / "config")
    app.state.router = Router(config=cfg)

@app.get("/health")
def health():
    return {"status": "ok"}

# 仅用于本地排查的轻量调试端点（不泄露敏感值）
@app.get("/api/debug/env")
def api_debug_env():
    cfg = load_all_configs(BASE_DIR / "config")
    defaults = (cfg.get("models") or {}).get("defaults") or {}
    router: Router = app.state.router

    # 脱敏：对包含 key/secret 的字段，仅返回布尔是否存在
    def _redact(d: dict):
        safe = {}
        for k, v in d.items():
            kl = str(k).lower()
            if any(x in kl for x in ["key", "secret", "token"]):
                safe[k] = bool(v)
            else:
                safe[k] = v
        return safe

    return {
        "models_defaults": _redact(defaults),
        "router": {
            "has_image": router.image() is not None,
            "has_vision": router.vision() is not None,
            "chat_type": type(router.chat()).__name__,
            "provider_chat": type(router.chat()).__name__,
        },
    }

@app.post("/api/workflows/wechat_story", response_model=StoryResponse)
def api_wechat_story(req: StoryRequest):
    router: Router = app.state.router
    result = run_wechat_story(
        text=req.text,
        style=req.style or "painterly",
        max_beats=req.max_beats,
        router=router,
    )
    return result