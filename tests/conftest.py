"""
Pytest 全局配置

提供共享 fixture。
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# 将项目根目录加入 sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def tmp_db(tmp_path):
    """创建临时数据库，测试结束后自动清理"""
    db_path = str(tmp_path / "test_agentvest.db")
    os.environ["DB_PATH"] = db_path
    # 重置全局数据库实例
    import database.crud as crud_module
    crud_module._db = None
    yield db_path
    crud_module._db = None


@pytest.fixture
def db(tmp_db):
    """已初始化的数据库实例"""
    from database.crud import get_db
    database = get_db()
    database.create_all()
    return database


@pytest.fixture
def settings():
    """测试用配置"""
    os.environ["DEFAULT_LLM"] = "deepseek"
    os.environ["DEEPSEEK_API_KEY"] = "test-key"
    os.environ["TUSHARE_TOKEN"] = "test-token"
    from backend.core.config import Settings
    return Settings()
