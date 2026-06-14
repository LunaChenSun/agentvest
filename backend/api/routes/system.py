"""系统 API"""

import os
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter

from backend.core.config import get_settings
from database.crud import get_db

router = APIRouter()

ENV_FILE = Path(__file__).resolve().parent.parent.parent.parent / ".env"


@router.get("/system/status")
async def get_system_status():
    """系统状态"""
    settings = get_settings()
    db = get_db()
    portfolio = db.get_latest_portfolio()
    weights = db.get_latest_weights()

    return {
        "code": 200,
        "data": {
            "app_name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "default_llm": settings.DEFAULT_LLM,
            "initial_capital": settings.INITIAL_CAPITAL,
            "current_assets": portfolio.get("total_assets") if portfolio else settings.INITIAL_CAPITAL,
            "current_weights": weights,
            "timestamp": datetime.now().isoformat(),
        },
    }


@router.get("/weights")
async def get_weights():
    """获取当前权重配置"""
    db = get_db()
    weights = db.get_latest_weights()
    return {"code": 200, "data": weights}


@router.post("/weights")
async def update_weights(weights: dict):
    """更新权重配置"""
    db = get_db()
    today = datetime.now().strftime("%Y-%m-%d")
    db.save_weights(today, weights)
    return {"code": 200, "message": "权重已更新"}


@router.get("/config/api-keys")
async def get_api_keys():
    """读取 API Key 配置（脱敏）"""
    settings = get_settings()

    def mask(val: str) -> str:
        if not val or len(val) < 8:
            return ""
        return val[:4] + "****" + val[-4:]

    return {
        "code": 200,
        "data": {
            "default_llm": settings.DEFAULT_LLM,
            "deepseek_key": mask(settings.DEEPSEEK_API_KEY),
            "openai_key": mask(settings.OPENAI_API_KEY),
            "qwen_key": mask(settings.QWEN_API_KEY),
            "claude_key": mask(settings.ANTHROPIC_API_KEY),
            "tushare_token": mask(settings.TUSHARE_TOKEN),
            "has_deepseek": bool(settings.DEEPSEEK_API_KEY and len(settings.DEEPSEEK_API_KEY) > 10),
            "has_openai": bool(settings.OPENAI_API_KEY and len(settings.OPENAI_API_KEY) > 10),
            "has_qwen": bool(settings.QWEN_API_KEY and len(settings.QWEN_API_KEY) > 10),
            "has_claude": bool(settings.ANTHROPIC_API_KEY and len(settings.ANTHROPIC_API_KEY) > 10),
        },
    }


@router.post("/config/api-keys")
async def update_api_keys(data: dict):
    """更新 API Key 配置"""
    # 读取现有 .env
    env_lines = []
    if ENV_FILE.exists():
        env_lines = ENV_FILE.read_text(encoding="utf-8").splitlines()

    # 要更新的字段
    field_map = {
        "default_llm": "DEFAULT_LLM",
        "deepseek_key": "DEEPSEEK_API_KEY",
        "openai_key": "OPENAI_API_KEY",
        "qwen_key": "QWEN_API_KEY",
        "claude_key": "ANTHROPIC_API_KEY",
        "tushare_token": "TUSHARE_TOKEN",
    }

    # 构建新的 env 内容
    updated_keys = set()
    new_lines = []
    for line in env_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            new_lines.append(line)
            continue

        key = stripped.split("=")[0].strip()
        for form_field, env_key in field_map.items():
            if key == env_key:
                value = data.get(form_field, "")
                # 跳过脱敏值（包含 ****）
                if "****" not in str(value):
                    new_lines.append(f"{env_key}={value}")
                    updated_keys.add(env_key)
                else:
                    new_lines.append(line)
                break
        else:
            new_lines.append(line)

    # 添加新增的字段
    for form_field, env_key in field_map.items():
        if env_key not in updated_keys:
            value = data.get(form_field, "")
            if value and "****" not in str(value):
                new_lines.append(f"{env_key}={value}")

    # 写入 .env
    ENV_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    # 重新加载环境变量到当前进程
    for form_field, env_key in field_map.items():
        value = data.get(form_field, "")
        if value and "****" not in str(value):
            os.environ[env_key] = str(value)

    return {"code": 200, "message": "配置已保存，重启服务后生效"}
