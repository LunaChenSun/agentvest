"""
AgentVest 配置管理

所有配置通过环境变量加载，支持 .env 文件。
"""

import os
from pathlib import Path
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """AgentVest 全局配置"""

    # ── 系统 ──
    APP_NAME: str = "AgentVest"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # ── 数据库 ──
    # Railway 使用 /tmp 目录（临时存储）
    DB_PATH: str = os.getenv("DB_PATH", str(BASE_DIR / "database" / "agentvest.db"))
    CHROMA_PATH: str = os.getenv("CHROMA_PATH", str(BASE_DIR / "database" / "chroma"))

    # ── 数据源 ──
    TUSHARE_TOKEN: str = ""
    DATA_SOURCE_PRIORITY: str = "tushare,akshare,eastmoney,sina"  # 逗号分隔

    # ── LLM ──
    DEFAULT_LLM: str = "deepseek"  # openai / claude / deepseek / qwen
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    ANTHROPIC_API_KEY: str = ""
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    QWEN_API_KEY: str = ""
    QWEN_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"

    # ── LLM 模型名 ──
    OPENAI_MODEL: str = "gpt-4o"
    CLAUDE_MODEL: str = "claude-sonnet-4-20250514"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    QWEN_MODEL: str = "qwen-max"

    # ── Agent ──
    MAX_RETRIES: int = 2
    REQUEST_TIMEOUT: int = 60
    MAX_CONCURRENT_AGENTS: int = 4

    # ── 投资参数 ──
    INITIAL_CAPITAL: float = 500000.0
    MAX_SINGLE_POSITION: float = 0.25      # 单票最大仓位 25%
    MAX_TOTAL_POSITION: float = 0.80       # 最大总仓位 80%
    STOP_LOSS_PCT: float = 0.05            # 默认止损 5%
    TAKE_PROFIT_PCT: float = 0.10          # 默认止盈 10%

    # ── 股票筛选 ──
    MIN_DAILY_AMOUNT: float = 5000.0       # 最小日均成交额(万)
    MIN_LISTING_DAYS: int = 60             # 最少上市天数
    CANDIDATE_POOL_SIZE: int = 50          # 候选池大小

    # ── 定时任务 ──
    DAILY_RUN_HOUR: int = 8
    DAILY_RUN_MINUTE: int = 30

    model_config = {
        "env_file": str(BASE_DIR / ".env"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def data_sources(self) -> list[str]:
        """返回数据源优先级列表"""
        return [s.strip() for s in self.DATA_SOURCE_PRIORITY.split(",")]

    @property
    def db_url(self) -> str:
        return f"sqlite:///{self.DB_PATH}"

    @property
    def async_db_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.DB_PATH}"


@lru_cache()
def get_settings() -> Settings:
    """获取全局配置单例"""
    return Settings()
