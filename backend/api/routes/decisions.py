"""决策 API"""

from datetime import datetime

from fastapi import APIRouter, HTTPException

from database.crud import get_db

router = APIRouter()


@router.post("/run/daily")
async def run_daily_analysis():
    """触发每日分析流程"""
    from agents.orchestrator import DailyOrchestrator
    orchestrator = DailyOrchestrator()
    state = await orchestrator.run_daily_analysis(include_reflection=True)
    return {
        "code": 200,
        "message": "分析完成",
        "data": {
            "date": state.date,
            "decisions_count": len(state.committee_decisions.get("decisions", [])),
            "errors": state.errors,
        },
    }


@router.get("/decisions/today")
async def get_today_decisions():
    """获取今日决策"""
    db = get_db()
    decisions = db.get_today_decisions()
    return {"code": 200, "data": decisions}


@router.get("/decisions/history")
async def get_decisions_history(days: int = 30):
    """获取历史决策"""
    db = get_db()
    decisions = db.get_recent_decisions(days)
    return {"code": 200, "data": decisions}


@router.get("/decisions/{date}")
async def get_decisions_by_date(date: str):
    """获取指定日期决策"""
    db = get_db()
    decisions = db.get_decisions_by_date(date)
    return {"code": 200, "data": decisions}
