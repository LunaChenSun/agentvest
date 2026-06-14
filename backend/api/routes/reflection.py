"""复盘 API"""

from fastapi import APIRouter

from database.crud import get_db

router = APIRouter()


@router.get("/reflection/today")
async def get_today_reflection():
    """获取今日复盘"""
    db = get_db()
    reflections = db.get_reflections(days=1)
    data = reflections[0] if reflections else None
    return {"code": 200, "data": data}


@router.get("/reflection/history")
async def get_reflection_history(days: int = 30):
    """获取历史复盘"""
    db = get_db()
    reflections = db.get_reflections(days)
    return {"code": 200, "data": reflections}


@router.post("/reflection/run")
async def run_reflection():
    """手动触发复盘"""
    from agents.reflection_agent import ReflectionAgent
    agent = ReflectionAgent()
    result = await agent.execute({})
    return {
        "code": 200,
        "message": "复盘完成",
        "data": result.data if result.success else {"error": result.error},
    }
