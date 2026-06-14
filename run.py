"""
AgentVest 一键启动脚本

双击 run.py 或执行 python run.py 即可启动。
自动完成：依赖检查 → 环境配置 → 数据库初始化 → 启动服务
"""

import os
import sys
import time
import socket
import shutil
import logging
import subprocess
import urllib.request
from pathlib import Path
from datetime import datetime

# ── 路径配置 ──
BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
ENV_EXAMPLE = BASE_DIR / ".env.example"
DB_DIR = BASE_DIR / "database"
LOG_DIR = BASE_DIR / "logs"

PORT = 8000

# ── 日志配置 ──
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / f"launcher-{datetime.now():%Y%m%d_%H%M%S}.log"

logger = logging.getLogger("agentvest-launcher")
logger.setLevel(logging.DEBUG)

_fmt = logging.Formatter("%(asctime)s %(levelname)-5s %(message)s", datefmt="%H:%M:%S")
_fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
_fh.setLevel(logging.DEBUG)
_fh.setFormatter(_fmt)
logger.addHandler(_fh)


def _print(msg: str):
    print(msg)
    logger.info(msg.strip())


def _warn(msg: str):
    print(msg)
    logger.warning(msg.strip())


def _error(msg: str):
    print(msg)
    logger.error(msg.strip())


def print_banner():
    print()
    print("=" * 60)
    print("   AgentVest - AI 多智能体投资研究系统")
    print("=" * 60)
    print()


def safe_input(prompt: str = "按回车键继续..."):
    if not sys.stdin.isatty():
        logger.info("非交互环境，跳过 input()")
        return
    try:
        input(prompt)
    except EOFError:
        logger.info("stdin EOF，跳过 input()")


def check_python():
    if sys.version_info < (3, 10):
        _error(f"[错误] 需要 Python 3.10+，当前版本 {sys.version}")
        _error("请升级 Python: https://www.python.org/downloads/")
        safe_input("按回车键退出...")
        sys.exit(1)
    _print(f"[OK] Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")


def check_port(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("", port))
            return True
        except OSError:
            _error(f"[错误] 端口 {port} 已被占用")
            _error(f"请关闭占用端口的进程后重试")
            _error(f"  Windows: netstat -ano | findstr :{port}")
            return False


def install_dependencies():
    req_file = BASE_DIR / "requirements.txt"
    if not req_file.exists():
        _warn("[警告] 未找到 requirements.txt，跳过依赖安装")
        return

    _print("[检查] 验证依赖完整性...")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "check"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            _print("[OK] 所有依赖已满足")
            return
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    _print("[安装] 正在安装/修复依赖...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "-r", str(req_file), "-q"],
            cwd=str(BASE_DIR), timeout=300,
        )
        _print("[OK] 依赖安装完成")
    except subprocess.CalledProcessError as e:
        _error(f"[错误] 依赖安装失败 (exit code {e.returncode})")
        _error("请手动运行: pip install -r requirements.txt")
        logger.exception("pip install 失败")
        safe_input("按回车键退出...")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        _error("[错误] 依赖安装超时（5分钟）")
        safe_input("按回车键退出...")
        sys.exit(1)


def setup_env():
    if ENV_FILE.exists():
        _print("[OK] .env 文件已存在")
        if not validate_env_keys():
            _warn("  提示: 请编辑 .env 填入有效的 API Key")
        return

    if ENV_EXAMPLE.exists():
        shutil.copy(ENV_EXAMPLE, ENV_FILE)
        _print("[OK] 已从 .env.example 创建 .env 文件")
        print()
        print("  !! 重要 !!")
        print("  请编辑 .env 文件，填入你的 API Key:")
        print(f"  文件位置: {ENV_FILE}")
        print()
        print("  必填项（至少配置一个 LLM）:")
        print("    - DEEPSEEK_API_KEY  (推荐，便宜)")
        print("    - OPENAI_API_KEY")
        print("    - ANTHROPIC_API_KEY")
        print("    - QWEN_API_KEY")
        print()
        safe_input("  编辑完成后按回车键继续...")

        if not validate_env_keys():
            _warn("[警告] 未检测到有效的 API Key，服务可能无法正常调用 LLM")
        print()
    else:
        with open(ENV_FILE, "w", encoding="utf-8") as f:
            f.write("# AgentVest 环境配置\n")
            f.write("# 请填入你的 API Key\n\n")
            f.write("# DEEPSEEK_API_KEY=你的key\n")
            f.write("# OPENAI_API_KEY=你的key\n")
            f.write("# ANTHROPIC_API_KEY=你的key\n")
            f.write("# QWEN_API_KEY=你的key\n")
        _print(f"[OK] 已创建 .env 模板: {ENV_FILE}")
        _warn("  !! 请编辑 .env 填入至少一个 API Key !!")
        safe_input("  编辑完成后按回车键继续...")


def validate_env_keys() -> bool:
    try:
        from dotenv import load_dotenv
        load_dotenv(ENV_FILE, override=True)
    except ImportError:
        logger.warning("python-dotenv 未安装，手动解析 .env")
        if ENV_FILE.exists():
            for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, _, value = line.partition("=")
                    os.environ[key.strip()] = value.strip()

    keys = {
        "DEEPSEEK_API_KEY": os.getenv("DEEPSEEK_API_KEY", ""),
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
        "ANTHROPIC_API_KEY": os.getenv("ANTHROPIC_API_KEY", ""),
        "QWEN_API_KEY": os.getenv("QWEN_API_KEY", ""),
    }

    placeholders = {"sk-xxx", "sk-ant-xxx", "your_tushare_token_here", "your_", ""}

    valid = []
    for name, value in keys.items():
        if not value:
            continue
        if value.lower() in placeholders or value.startswith("your_"):
            continue
        if len(value) > 10:
            valid.append(name)

    if valid:
        _print(f"[OK] 检测到 API Key: {', '.join(valid)}")
        logger.info(f"有效 API Key: {valid}")
        return True

    logger.warning("未检测到有效的 API Key")
    return False


def init_database():
    db_file = DB_DIR / "agentvest.db"
    if db_file.exists():
        _print("[OK] 数据库已存在")
        return

    _print("[初始化] 正在创建数据库...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "database.init_db"],
            cwd=str(BASE_DIR), timeout=30,
        )
        _print("[OK] 数据库初始化完成")
    except subprocess.CalledProcessError as e:
        _warn(f"[警告] 数据库初始化失败 (exit code {e.returncode})")
        logger.exception("数据库初始化失败")
    except subprocess.TimeoutExpired:
        _warn("[警告] 数据库初始化超时")


def wait_for_backend(timeout: int = 20) -> bool:
    url = f"http://localhost:{PORT}/"
    deadline = time.monotonic() + timeout
    attempt = 0

    while time.monotonic() < deadline:
        attempt += 1
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=2) as resp:
                if resp.status == 200:
                    logger.info(f"服务就绪 (第 {attempt} 次检查)")
                    return True
        except (urllib.error.URLError, OSError, socket.timeout) as e:
            logger.debug(f"健康检查 #{attempt}: {e}")
        time.sleep(0.5)

    logger.error(f"服务在 {timeout}s 内未就绪 (尝试 {attempt} 次)")
    return False


def _kill_process_tree(proc: subprocess.Popen):
    if proc.poll() is not None:
        return

    pid = proc.pid
    if sys.platform == "win32":
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, timeout=5)
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            try:
                proc.terminate()
            except OSError:
                pass
    else:
        import signal
        try:
            proc.send_signal(signal.SIGTERM)
            proc.wait(timeout=3)
        except (subprocess.TimeoutExpired, OSError):
            try:
                proc.kill()
            except OSError:
                pass


def main():
    print_banner()
    logger.info("=" * 40)
    logger.info("AgentVest 启动脚本开始")
    logger.info(f"项目目录: {BASE_DIR}")
    logger.info(f"日志文件: {LOG_FILE}")
    logger.info("=" * 40)

    # 1. 检查 Python
    check_python()

    # 2. 安装依赖
    install_dependencies()

    # 3. 配置环境
    setup_env()

    # 4. 初始化数据库
    init_database()

    # 5. 检查端口
    if not check_port(PORT):
        safe_input("按回车键退出...")
        sys.exit(1)

    print()
    print("-" * 60)
    print("  正在启动服务...")
    print("-" * 60)
    print()

    # 6. 启动服务
    _print(f"[启动] http://localhost:{PORT}")

    service_log = LOG_DIR / "service.log"
    log_fh = open(service_log, "w", encoding="utf-8")

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", str(PORT)],
        cwd=str(BASE_DIR),
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )

    # 等待就绪
    if not wait_for_backend(timeout=20):
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            _kill_process_tree(proc)

        log_fh.close()
        if service_log.exists():
            content = service_log.read_text(encoding="utf-8", errors="replace")
            if content.strip():
                _error("[错误] 启动失败，日志如下:")
                for line in content.strip().splitlines()[-30:]:
                    _error(f"  | {line}")
            else:
                _error("[错误] 启动失败，无日志输出")
        else:
            _error("[错误] 启动失败")

        safe_input("按回车键退出...")
        sys.exit(1)

    print()
    print("=" * 60)
    print("  AgentVest 启动成功!")
    print()
    print(f"  浏览器访问: http://localhost:{PORT}")
    print(f"  运行日志: {LOG_DIR}")
    print("=" * 60)
    print()
    print("  浏览器将自动打开")
    print("  按 Ctrl+C 停止服务")
    print()

    logger.info("服务启动成功，进入主循环")

    # 打开浏览器
    try:
        import webbrowser
        webbrowser.open(f"http://localhost:{PORT}")
    except Exception as e:
        logger.warning(f"打开浏览器失败: {e}")

    # 等待退出
    try:
        while True:
            if proc.poll() is not None:
                exit_code = proc.returncode
                _error(f"[错误] 服务已退出 (exit code {exit_code})")
                logger.error(f"服务退出: code={exit_code}")
                # 读取日志
                log_fh.flush()
                if service_log.exists():
                    content = service_log.read_text(encoding="utf-8", errors="replace")
                    if content.strip():
                        lines = content.strip().splitlines()
                        error_lines = [l for l in lines if any(kw in l.lower() for kw in ["error", "traceback", "exception", "failed"])]
                        if error_lines:
                            _error("  日志中的错误:")
                            for line in error_lines[-10:]:
                                _error(f"    | {line}")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        _print("[停止] 正在关闭服务...")
        logger.info("用户 Ctrl+C 停止")
    finally:
        if proc and proc.poll() is None:
            _print(f"  停止服务 (PID={proc.pid})...")
            _kill_process_tree(proc)

        try:
            log_fh.close()
        except Exception:
            pass

        time.sleep(0.5)
        _print("[OK] AgentVest 已停止")
        logger.info("AgentVest 已停止")


if __name__ == "__main__":
    main()
