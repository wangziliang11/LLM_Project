# 多模型 AI Agent 平台（内容生产 Demo）

本项目实现了一个可插拔、可路由的多模型智能体最小可用版本，围绕“文本拆分 + 文生图 + 图文拼装”的公众号图文生产流程，提供脚本示例、HTTP API 与可视化前端控制台。

## 项目结构总览（三层）

```
LLM_Project/
├── apps/
│   ├── api/                       # FastAPI 服务层（HTTP 入口）
│   │   ├── main.py                # 路由、启动、静态站点挂载
│   │   └── schemas.py             # 请求/响应数据模型（Pydantic）
│   └── web/                       # 前端静态控制台
│       ├── index.html
│       ├── app.js
│       └── styles.css
├── core/
│   ├── agents/
│   │   └── router.py              # 路由器：按配置选择 Chat/Image/Vision Provider
│   ├── providers/                 # 各平台的 Provider 适配层
│   │   ├── base.py                # 抽象接口：ChatProvider/ImageProvider 等
│   │   ├── siliconflow_provider.py# SiliconFlow Chat/Image 实现
│   │   ├── ollama_provider.py     # 本地 Ollama 备选
│   │   └── mock_provider.py       # Mock 兜底
│   ├── tools/
│   │   ├── text_split.py          # 文本拆分（启发式 / LLM / 自动）
│   │   └── text_to_image.py       # 本地 SVG 占位图生成
│   └── workflows/
│       └── wechat_story.py        # 两步法工作流：拆分 → 文生图 → 组装
├── config/                        # 配置（支持 *.local.yaml 覆盖，深度合并）
│   ├── models.yaml                # 默认模型/网关/参数
│   ├── models.local.yaml          # 私有覆盖（忽略提交）
│   └── routing.yaml               # 轻量路由配置（预留扩展）
├── examples/
│   └── wechat_demo.py             # CLI 示例脚本
├── apps/web/                      # 静态前端（通过 /web 挂载）
├── tests/                         # 测试用例
└── README.md / requirements.txt / .gitignore
```

## 模块依赖与调用关系

- 依赖图（文字版）
  - 前端 apps/web 仅通过 HTTP 调用 apps/api。
  - apps/api/main.py 依赖：
    - core/workflows/wechat_story.py（编排业务）
    - core/agents/router.Router（选择具体 Provider）
    - core/config.load_all_configs（加载合并配置）
  - core/workflows/wechat_story.py 依赖：
    - core/tools/text_split.split_summary_auto（文本拆分）
    - core/agents/router.Router.image（文生图 Provider）
    - core/tools/text_to_image（远程失败时的本地 SVG 回退）
  - core/agents/router.Router 依赖：
    - core/providers/base.py 抽象接口
    - core/providers/siliconflow_provider.py / ollama_provider.py / mock_provider.py 具体实现
    - config/{models.yaml, models.local.yaml} 配置选择/注入
  - core/providers/* 依赖：
    - httpx 等第三方库；远程调用外部模型网关（如 SiliconFlow）
  - apps/web/app.js 依赖：
    - POST /api/workflows/wechat_story（提交 text/style/max_beats）并渲染返回

- 时序流程（请求 → 响应）
  1) 浏览器在 /web/ 选择风格与要点数量，点击“生成图文”。
  2) app.js 向 POST /api/workflows/wechat_story 发送 { text, style, max_beats }。
  3) FastAPI 端点将请求交给 run_wechat_story(text, style, max_beats, router)。
  4) 文本拆分：split_summary_auto → 优先 Router.chat（SiliconFlow Chat），失败回退启发式。
  5) 文生图：Router.image 若可用，则逐条调用 provider.text_to_image(beat, style)。
     - 若任一条远程生成失败则该条回退为本地 SVG（text_to_image.py）。
  6) 组装：compose_story_article 将 beats 与图片 data URL 拼装为 article_html。
  7) 返回：beats、images（data URL）、article_html、meta（style、max_beats、provider、provider_chat、provider_image_used_llm）。
  8) 前端渲染结果并显示 Debug 区域信息。

- 运行时回退策略
  - 拆分：LLM 失败 → 启发式 split_summary。
  - 图片：远程 Provider 失败或未配置 → 本地 SVG 占位图（同样尊重 style）。

- 配置加载关系
  - core.config.load_all_configs 会读取 config/*.yaml，并以 models.local.yaml 对 models.yaml 深度合并覆盖（字典递归；列表/标量以 local 为准；local 为 null 时回退默认）。

## 当前已实现
- 工作流：两步法微信图文流程（core/workflows/wechat_story.py）
  1) 文本拆分为“剧情要点”并生成一句话总结列表（优先走硅基流动 Qwen/Qwen3-14B，经 ChatProvider）。
  2) 基于要点使用硅基流动 Kwai-Kolors/Kolors 进行文生图（ImageProvider）。
  - 失败时降级：文本拆分回退本地启发式；图片回退本地 SVG 占位图。
  - 返回 meta 中包含 provider 与 provider_chat 以便调试。
- Provider：
  - SiliconFlow Chat（Qwen/Qwen3-14B，/chat/completions）
  - SiliconFlow Image（Kwai-Kolors/Kolors，文生图）
  - Ollama（本地备选，有限支持）与 Mock（兜底）
- 路由器：按配置优先选择 SiliconFlow（存在 API Key 时），否则回退到 Ollama，再到 Mock。
- 配置：支持 *.local.yaml 深度合并覆盖，不读取系统环境变量，避免泄露默认配置。
- API 与前端：
  - FastAPI 服务（/api/*），静态前端控制台挂载 /web。
  - /api/debug/env 返回脱敏后的配置与当前 Chat Provider（provider_chat）。
  - 前端标题下方显示“Chat Provider”调试条，并显示最近一次运行的 provider_chat。
- 示例脚本：examples/wechat_demo.py 会在 out/story.html 生成图文页面。
- 测试：tests/test_split.py 覆盖了基础文本拆分用例。

## 目录结构（关键项）
- apps/api: FastAPI 服务与路由
- apps/web: 前端控制台（静态）
- core/providers: 模型适配层（SiliconFlow、Ollama、Mock）
- core/agents/router.py: 路由器，统一获取 chat/image/vision provider
- core/workflows/wechat_story.py: 两步法主流程
- config/models.yaml: 默认模型与参数（可被 models.local.yaml 覆盖）
- config/routing.yaml: 任务到模型的路由配置（轻量）
- examples/wechat_demo.py: CLI 示例脚本

## 快速开始
1) 安装依赖
- Python 3.10+
- pip install -r requirements.txt

2) 配置私钥（强烈建议使用本地覆盖文件，已加入 .gitignore）
在 config/models.local.yaml 中写入你的密钥与可选参数（仅需要覆盖的键）：

```
defaults:
  siliconflow_api_key: "sk-your-key"
  siliconflow_base_url: "https://api.siliconflow.cn/v1"  # 如需自定义
  siliconflow_chat_model: "Qwen/Qwen3-14B"               # 文本拆分用
  siliconflow_image_model: "Kwai-Kolors/Kolors"         # 文生图用
```

3) 启动 API 与前端
- uvicorn apps.api.main:app --host 0.0.0.0 --port 8020 --reload
- 浏览器访问 http://localhost:8020/web/
- 页面顶部“Chat Provider”显示当前 Router.chat 的提供方；点击“生成图文”后会显示“最近一次”的 provider_chat（来自工作流响应）。
- 调试端点：GET /api/debug/env（对含 key/secret/token 的字段做布尔化脱敏）。

4) 运行示例脚本
- python examples/wechat_demo.py
- 打开 out/story.html 查看生成结果。

## API 约定
- POST /api/workflows/wechat_story
  - 请求体：{ text: str, style?: str, max_beats?: int }
  - 返回：{
      beats: string[],
      images: string[],  // data URL（SVG 或远端图转为 base64）
      article_html: string,
      meta: { style, max_beats, provider, provider_chat }
    }
- GET /api/debug/env
  - 返回脱敏的 models 默认配置与路由器状态：has_image/has_vision/chat_type/provider_chat

## 配置与合并
- config/models.yaml 提供默认值；config/models.local.yaml 为私有覆盖文件，仅写入需要覆盖的键。
- 深度合并逻辑：字典递归合并；标量与列表以 local 为准；local 为 null 时回退默认值。
- 已将 config/models.local.yaml 加入 .gitignore，避免密钥泄露。

## 切换模型与网关
- 文本拆分模型：defaults.siliconflow_chat_model（如 Qwen/Qwen3-14B）
- 文生图模型：defaults.siliconflow_image_model（如 Kwai-Kolors/Kolors）
- 网关地址：defaults.siliconflow_base_url
- 私钥：defaults.siliconflow_api_key
修改后刷新前端或重新运行脚本即可。

## 注意事项
- 不在日志与页面中直接输出密钥；/api/debug/env 对敏感字段仅返回布尔存在性。
- 若未配置硅基流动，文本拆分会回退到本地启发式；图片会回退到本地 SVG 占位图。

## Roadmap（简版）
- 增强路由打分与缓存；接入更多提供商与多模态功能；完善监控与指标。

## 进阶配置

- 本地覆盖与深度合并
  - 默认配置位于 config/models.yaml，本地私有覆盖位于 config/models.local.yaml（已加入 .gitignore）。
  - 深度合并策略：字典递归合并；列表/标量以 local 为准；local 为 null 时回退默认值。
  - 示例：

```yaml
# config/models.local.yaml（仅覆盖需要的键）
defaults:
  siliconflow_api_key: "sk-***"
  siliconflow_base_url: "https://api.siliconflow.cn/v1"
  siliconflow_chat_model: "Qwen/Qwen3-14B"
  siliconflow_image_model: "Kwai-Kolors/Kolors"
  # 文本拆分覆盖项（新增）
  split_system_prompt: "你是中文写作助理，只输出以 - 开头的要点列表"
  split_temperature: 0.7
```

- 模型切换与路由优先级
  - Chat（文本拆分/对话）：优先 SiliconFlow Qwen；若未配置，回退本地 Ollama；最后回退 Mock（确保开箱可用）。
  - Image（文生图）：优先 SiliconFlow Kolors；失败则生成本地 SVG 占位图。
  - Vision/Video：预留扩展位，按需接入。

- 使用大模型的文本拆分（统一入口：split_summary_auto）
  - 工作流 wechat_story 已改为调用 split_summary_auto：
    - 当传入 Router 时优先使用大模型（Router.chat），失败回退到本地启发式 split_summary。
    - 拆分结果会在 Router 上记录 _last_split_meta：{ provider_chat, used_llm }，供前端调试条展示。
  - 在代码中手动调用示例：

```python
from core.tools.text_split import split_summary_auto
from core.agents.router import Router
from core.config import load_all_configs
from pathlib import Path

cfg = load_all_configs(Path("config"))
router = Router(config=cfg)
beats = split_summary_auto("你的长文本……", max_beats=6, router=router)
print(router._last_split_meta)  # { 'provider_chat': 'SiliconFlowChatProvider', 'used_llm': True }
```

- 拆分可配置项（新增）
  - defaults.split_system_prompt：覆盖系统提示词
  - defaults.split_temperature：生成风格温度（通过系统提示影响，不直接透传给 Provider）

## 开发者指南

- 关键文件（更新）
  - core/tools/text_split.py：
    - split_summary：本地启发式
    - split_summary_llm：通过 Router.chat 使用大模型拆分，支持 split_system_prompt/split_temperature，失败回退
    - split_summary_auto：统一入口（有 Router 用 LLM，无 Router 用启发式）
  - core/workflows/wechat_story.py：拆分步骤已统一为 split_summary_auto

- 测试（更新）
  - 基础：tests/test_split.py
  - LLM 拆分（可选、稳定）：tests/test_split_llm.py 使用 DummyProvider/ErrorProvider 打桩，不依赖真实外部 API，验证：
    - 基本模型拆分路径
    - 覆盖项 split_system_prompt / split_temperature 注入
    - 失败回退到启发式与 meta 标记

  - 若未提供 router 或模型不可用，将自动回退到启发式 split_summary。
  - 工作流 wechat_story 也会通过 Router.chat 使用 Qwen 进行拆分，并在失败时回退。

- 常见问题
  - 硅基 API Key 未配置：/api/debug/env 中 provider_chat 可能为 Mock 或 Ollama，页面顶栏会显示当前 Provider。
  - 前端样式/脚本 404：确保访问路径为 /web/ 前缀，例如 /web/styles.css、/web/app.js。

## 开发者指南（架构概览）
- providers：对接不同平台并统一成 ChatProvider/ImageProvider/VisionProvider 接口。
- agents/router：根据配置与可用性选择具体 Provider（简易优先级策略，可扩展）。
- tools：通用能力（文本拆分、文生图等），可调用 Router 或本地算法。
- workflows：组合工具形成端到端流程（如 wechat_story 两步法）。
- apps/api 与 apps/web：FastAPI + 静态前端调试台。

- 关键文件
  - core/tools/text_split.py：提供 split_summary（启发式）、split_summary_llm、split_summary_auto（优先走大模型，失败回退）。
  - core/agents/router.py：选择 chat/image/vision 的 Provider（优先 SiliconFlow，回退 Ollama/Mock）。
  - core/providers/*：各平台 Provider 实现（SiliconFlow、Ollama、Mock）。
  - core/workflows/wechat_story.py：两步法（文本拆分 → 文生图），返回 article_html、beats、images 与 meta。
  - apps/api/main.py：API 路由与静态站点挂载；/api/debug/env 提供脱敏调试信息。
  - apps/web/*：前端控制台，顶栏显示当前 Chat Provider 与最近一次运行的 provider_chat。

- 本地运行与调试
  - 安装依赖：pip install -r requirements.txt
  - 启动服务：uvicorn apps.api.main:app --host 0.0.0.0 --port 8020 --reload
  - 访问前端：http://localhost:8020/web/
  - 运行示例：python examples/wechat_demo.py（查看 out/story.html）
  - 调试端点：GET /api/debug/env（对含 key/secret/token 的字段做布尔化脱敏）

- 测试
  - 运行：python -m pytest -q 或直接执行 tests/test_split.py
  - 目标：确保 split_summary 的启发式行为稳定；如需为 LLM 引入测试，可对 split_summary_llm 进行打桩/Mock。

- 扩展指南
  - 新增 Provider：在 core/providers 下实现相应接口（参考 base.py），并在 Router 中注入构造逻辑与优先级。
  - 扩展路由策略：可引入打分、能力标签与 routing.yaml 的细化解析。
  - 新增工具/工作流：在 core/tools 与 core/workflows 中按现有模式组织代码，并复用 Router。

- 安全与合规
  - 不在日志、页面或 API 返回中泄露密钥；/api/debug/env 仅返回布尔存在性。
  - 本地私钥配置放入 config/models.local.yaml，已加入 .gitignore。

---

## 将项目上传到 GitHub（操作指南）

前置：确保 .gitignore 已忽略敏感/冗余文件（如 .venv/、__pycache__/、config/models.local.yaml 等）。

1) 在 GitHub 创建远程仓库
- 登录 https://github.com 新建仓库（Public 或 Private）。
- 记下仓库地址（HTTPS 如 https://github.com/<yourname>/<repo>.git，或 SSH 如 git@github.com:<yourname>/<repo>.git）。

2) 本地初始化并首次提交（在项目根目录执行）
```bash
# 初始化 Git 仓库并设置主分支为 main（如已有可跳过）
git init
git branch -m main

# 配置提交身份（仅首次需要）
git config user.name "你的名字"
git config user.email "你的邮箱"

# 查看忽略是否生效（可选）
git status -s

# 首次提交
git add .
git commit -m "Initial commit"
```

3) 绑定远程并推送
```bash
# 使用 HTTPS 示例（也可换成 SSH 地址）
git remote add origin https://github.com/<yourname>/<repo>.git

# 首次推送并建立跟踪关系
git push -u origin main
```

4) 常见问题
- 远程仓库已存在初始 README 等，推送被拒绝：
```bash
git pull origin main --allow-unrelated-histories
# 解决冲突后再提交并推送
git add . && git commit -m "merge remote main"
git push
```
- 使用 SSH 推送失败：
  - 先在 GitHub 账户设置里添加本机 SSH 公钥（~/.ssh/id_rsa.pub）。
  - 测试连接：ssh -T git@github.com。
- 不要上传密钥：
  - 确保 config/models.local.yaml 已被 .gitignore 忽略；如已误传请立刻撤销并重置密钥。

5) 后续协作
- 新分支开发：git checkout -b feature/x && 开发完成后 push 并发起 Pull Request。
- 打标签发布：git tag v0.1.0 && git push origin v0.1.0。
- 保持 main 干净：通过 PR 合并，开启保护分支规则（可选）。