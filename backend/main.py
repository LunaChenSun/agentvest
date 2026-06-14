"""
AgentVest FastAPI 后端 + 前端入口
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from loguru import logger

from backend.core.config import get_settings
from backend.api.routes import decisions, portfolio, reflection, stock, system

# 路径配置
BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "backend" / "templates"
STATIC_DIR = BASE_DIR / "backend" / "static"

# Jinja2 模板
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期"""
    logger.info("AgentVest 启动中...")
    from database.init_db import init_database
    init_database()
    logger.info("AgentVest 启动完成")
    yield
    logger.info("AgentVest 关闭")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AI Multi-Agent Investment Research System",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 静态文件
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # API 路由
    app.include_router(decisions.router, prefix="/api", tags=["decisions"])
    app.include_router(portfolio.router, prefix="/api", tags=["portfolio"])
    app.include_router(reflection.router, prefix="/api", tags=["reflection"])
    app.include_router(stock.router, prefix="/api", tags=["stock"])
    app.include_router(system.router, prefix="/api", tags=["system"])

    # 页面路由
    @app.get("/")
    async def index(request: Request):
        return templates.TemplateResponse(request, "index.html")

    @app.get("/dashboard")
    async def dashboard(request: Request):
        return templates.TemplateResponse(request, "dashboard.html")

    @app.get("/analysis")
    async def analysis(request: Request):
        return templates.TemplateResponse(request, "analysis.html")

    @app.get("/review")
    async def review(request: Request):
        return templates.TemplateResponse(request, "review.html")

    @app.get("/settings")
    async def settings_page(request: Request):
        return templates.TemplateResponse(request, "settings.html")

    return app


app = create_app()
