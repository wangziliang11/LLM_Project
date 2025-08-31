import os
from pathlib import Path
import yaml
from typing import Dict, Any


def load_yaml(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _deep_merge(base: Any, override: Any) -> Any:
    """深度合并：override 覆盖 base；字典递归合并，其他类型直接替换。"""
    if isinstance(base, dict) and isinstance(override, dict):
        merged = dict(base)
        for k, v in override.items():
            if k in merged:
                merged[k] = _deep_merge(merged[k], v)
            else:
                merged[k] = v
        return merged
    # 列表/标量：以 override 为准（如果 override 为 None，则回退 base）
    return base if override is None else override


def _load_with_local(config_dir: Path, filename: str) -> Dict[str, Any]:
    base = load_yaml(config_dir / filename)
    local_name = filename.replace(".yaml", ".local.yaml")
    local = load_yaml(config_dir / local_name)
    return _deep_merge(base, local)


def load_all_configs(config_dir: Path) -> Dict[str, Any]:
    # 支持 config/*.local.yaml 对应的本地覆盖文件，local 的键值优先生效
    models = _load_with_local(config_dir, "models.yaml")
    routing = _load_with_local(config_dir, "routing.yaml")
    return {
        "models": models,
        "routing": routing,
        # 不从环境变量读取密钥；全部由 YAML 提供（可通过 *.local.yaml 私有覆盖）
        "env": {},
    }