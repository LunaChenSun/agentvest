"""
数据库初始化脚本

运行方式: python -m database.init_db
"""

import json
from datetime import datetime

from database.models import Base
from database.crud import get_db


DEFAULT_WEIGHTS = {
    "technical": 0.25,
    "fundamental": 0.30,
    "sentiment": 0.25,
    "risk": 0.20,
    "sub_weights": {
        "main_capital_flow": 0.40,
        "north_bound": 0.30,
        "dragon_tiger": 0.20,
        "margin_trading": 0.10,
    },
}


def init_database():
    """初始化数据库: 创建表 + 插入默认数据"""
    db = get_db()
    db.create_all()

    # 插入默认权重
    today = datetime.now().strftime("%Y-%m-%d")
    existing = db.get_latest_weights()
    if existing is None:
        db.save_weights(today, DEFAULT_WEIGHTS, version=1)
        print(f"[OK] 默认权重配置已写入 (date={today})")

    # 初始化账户 (如果不存在)
    latest = db.get_latest_portfolio()
    if latest is None:
        from backend.core.config import get_settings
        settings = get_settings()
        db.save_portfolio(today, {
            "total_assets": settings.INITIAL_CAPITAL,
            "cash": settings.INITIAL_CAPITAL,
            "market_value": 0,
            "daily_pnl": 0,
            "total_pnl": 0,
            "total_return": 0,
            "positions": [],
        })
        print(f"[OK] 初始账户已创建 (资金={settings.INITIAL_CAPITAL:,.0f})")

    print("[OK] 数据库初始化完成")


if __name__ == "__main__":
    init_database()
