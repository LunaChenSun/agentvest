"""持仓 API"""

from fastapi import APIRouter

from database.crud import get_db

router = APIRouter()


@router.get("/portfolio")
async def get_portfolio():
    """获取当前持仓"""
    db = get_db()
    latest = db.get_latest_portfolio()
    holdings = db.get_active_holdings()
    return {
        "code": 200,
        "data": {
            "account": latest,
            "holdings": holdings,
        },
    }


@router.get("/portfolio/history")
async def get_portfolio_history(days: int = 90):
    """获取资金曲线"""
    db = get_db()
    history = db.get_portfolio_history(days)
    return {"code": 200, "data": history}
