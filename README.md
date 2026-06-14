# AgentVest

> AI 多智能体投资研究系统
> 驼灵智能体大赛 · 智投未来金融投资赛道

## 简介

AgentVest 是一个基于多智能体协作的 A 股投资研究系统。系统包含 7 个专职 Agent，通过 LangGraph 编排实现每日自动化的市场分析、新闻解读、公告分析、资金流追踪、风险评估、集体决策和自动复盘。

## 核心特性

- **多智能体协作**: 7 个 Agent 各司其职，协同完成投资决策
- **投资委员会投票**: 4 位虚拟专家独立投票，完全可解释
- **Self-Reflection Loop**: 每日自动复盘，从历史决策中学习
- **多数据源融合**: Tushare + AkShare + 东方财富 + 新浪财经
- **多 LLM 支持**: OpenAI / Claude / DeepSeek / Qwen 统一适配
- **可解释推理**: 每个决策附带完整推理链
- **专业 UI**: 自研 CSS 设计系统，数据密度合理，状态色彩编码

## 架构

```
Market Agent → News Agent ─┐
            → Announcement Agent ─┤
            → Capital Flow Agent ─┘
                                    → Risk Agent → Committee Agent → Reflection Agent
```

## 快速开始

### 方式一：一键启动（推荐）

```bash
# 双击 启动AgentVest.bat 或执行：
python run.py
```

脚本自动完成：依赖检查 → 环境配置 → 数据库初始化 → 启动服务 → 打开浏览器。

### 方式二：手动启动

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
# 编辑 .env 文件，填入至少一个 LLM 的 API Key

# 3. 启动服务
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

访问 http://localhost:8000 即可使用。

## 配置 API Key

系统需要至少一个 LLM 的 API Key 才能运行 Agent 分析。

**方式一：网页配置（推荐）**

访问 http://localhost:8000/settings → API Key 配置，直接在页面上填写。

**方式二：编辑 .env 文件**

```bash
# 推荐 DeepSeek（便宜）
DEEPSEEK_API_KEY=你的key

# 或者其他 LLM
OPENAI_API_KEY=你的key
QWEN_API_KEY=你的key
ANTHROPIC_API_KEY=你的key
```

各 LLM 获取地址：
- DeepSeek: https://platform.deepseek.com （推荐，便宜）
- OpenAI: https://platform.openai.com
- 通义千问: https://dashscope.aliyun.com
- Claude: https://console.anthropic.com

## 数据源

| 数据源 | 用途 | 优先级 |
|--------|------|--------|
| Tushare | 行情 / 资金流 / 新闻 | 主（需 Token） |
| AkShare | 行情 / 板块 | 备用 |
| 东方财富 | 实时行情 / 北向 / 龙虎榜 / 日线 | 补充 |
| 新浪财经 | 日线行情 / 实时行情 | 兜底（无需配置） |

无需配置任何数据源即可使用——系统会自动降级到新浪财经作为兜底。

## 项目结构

```
AgentVest/
├── backend/                    # FastAPI 后端 + 前端
│   ├── main.py                 # 入口（API + 页面路由）
│   ├── templates/              # HTML 模板
│   │   ├── base.html           # 基础布局（侧边栏）
│   │   ├── index.html          # 首页
│   │   ├── dashboard.html      # 概览
│   │   ├── analysis.html       # 股票分析
│   │   ├── review.html         # 复盘中心
│   │   └── settings.html       # 系统设置
│   ├── static/
│   │   ├── style.css           # CSS 主题
│   │   └── app.js              # 前端逻辑
│   ├── api/routes/             # API 路由
│   └── core/config.py          # 配置管理
│
├── agents/                     # 7 个 Agent
│   ├── market_agent.py         # 市场数据
│   ├── news_agent.py           # 新闻分析
│   ├── announcement_agent.py   # 公告分析
│   ├── capital_flow_agent.py   # 资金流
│   ├── risk_agent.py           # 风险控制
│   ├── committee_agent.py      # 投资委员会
│   ├── reflection_agent.py     # 复盘
│   └── orchestrator.py         # LangGraph 编排
│
├── data/                       # 数据层
│   ├── providers/              # 数据源适配器
│   │   ├── tushare_provider.py
│   │   ├── akshare_provider.py
│   │   ├── eastmoney_provider.py
│   │   └── sina_provider.py    # 新浪财经（兜底）
│   └── processors/             # 股票筛选、技术指标
│
├── database/                   # SQLite
│   ├── models.py               # SQLAlchemy 模型
│   ├── crud.py                 # CRUD 操作
│   └── init_db.py              # 初始化
│
├── llm/                        # LLM 适配层
│   ├── openai_adapter.py
│   ├── claude_adapter.py
│   ├── deepseek_adapter.py
│   ├── qwen_adapter.py
│   └── fallback.py             # 降级策略
│
├── tests/                      # 测试
├── docker/                     # Docker 部署
├── docs/                       # 文档
│
├── run.py                      # 一键启动脚本
├── 启动AgentVest.bat           # Windows 双击启动
├── requirements.txt
├── .env                        # 环境变量（需填入 API Key）
├── .env.example                # 环境变量模板
├── PRODUCT.md                  # 产品战略文档
├── DESIGN.md                   # 视觉设计规范
└── README.md
```

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | HTML/CSS/JS + Jinja2 模板 |
| 后端 | FastAPI |
| Agent | LangGraph + LangChain |
| 数据库 | SQLite |
| 数据源 | Tushare / AkShare / 东方财富 / 新浪财经 |
| LLM | OpenAI / Claude / DeepSeek / Qwen |

## 页面说明

### 首页
- 品牌介绍
- 快速导航（概览、股票分析、复盘中心、系统设置）
- 系统状态（LLM、版本、初始资金）

### 概览 (/dashboard)
- 4 个核心指标卡片：总资产、今日盈亏、累计收益、胜率
- Agent 管线执行状态
- 今日推荐列表（股票、评分、仓位、理由）
- 当前持仓明细

### 股票分析 (/analysis)
- 输入股票代码获取全方位分析
- 技术指标面板：MACD / KDJ / RSI / 布林带
- 资金流向：主力净流入、综合评分
- 新闻分析：情感分类、影响评分
- 风险评估：风险因子条形图
- 投资委员会：4 位专家投票卡片 + 最终决策

### 复盘中心 (/review)
- 统计概览：推荐数、胜率、平均收益、超额收益
- 历史推荐表格
- AI 复盘分析：经验教训、权重调整、次日策略

### 系统设置 (/settings)
- 系统状态面板
- API Key 配置（页面直接填写）
- Agent 管线可视化
- 权重配置（滑块调整）
- 数据源一览
- 环境变量说明

## 常见问题

**Q: 启动后页面空白？**
A: 检查是否填入了 API Key。访问 /settings 配置。

**Q: 股票分析超时？**
A: 首次分析需要调用 LLM，约需 30-60 秒。请耐心等待。

**Q: 数据源不可用？**
A: 系统会自动降级。无需配置即可使用新浪财经作为兜底数据源。

**Q: 如何更换 LLM？**
A: 访问 /settings → API Key 配置 → 默认 LLM，选择即可。

## 许可证

MIT License
