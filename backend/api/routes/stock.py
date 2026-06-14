"""个股分析 API"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/stock/{code}")
async def get_stock_analysis(code: str):
    """获取个股分析详情"""
    from agents.orchestrator import DailyOrchestrator
    orchestrator = DailyOrchestrator()
    result = await orchestrator.analyze_single_stock(code)
    return {"code": 200, "data": result}


@router.get("/stock/{code}/history")
async def get_stock_history(code: str, days: int = 60):
    """获取个股历史数据"""
    from data.data_manager import get_data_manager
    dm = get_data_manager()
    df = dm.get_daily(code, days=days)
    if df.empty:
        return {"code": 200, "data": []}
    records = df.to_dict(orient="records")
    return {"code": 200, "data": records}


@router.post("/stock/analyze")
async def analyze_stock(stock_code: str):
    """手动分析指定股票"""
    from agents.orchestrator import DailyOrchestrator
    orchestrator = DailyOrchestrator()
    result = await orchestrator.analyze_single_stock(stock_code)
    return {"code": 200, "data": result}
