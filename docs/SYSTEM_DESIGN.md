# AgentVest 系统设计文档

> AI Multi-Agent Investment Research System
> 驼灵智能体大赛 · 智投未来金融投资赛道

---

## 1. 项目概述

### 1.1 项目定位

AgentVest 是一个面向 A 股市场的多智能体投资研究系统。系统通过 7 个协作 Agent，每日自动完成市场数据采集、新闻分析、公告解读、资金流追踪、风险评估、集体决策和自动复盘，输出可解释的投资建议。

### 1.2 核心目标

| 目标 | 说明 |
|------|------|
| 多智能体协作 | 7 个专职 Agent，各司其职，协同决策 |
| AI 推理能力 | LLM 驱动的新闻/公告/复盘分析 |
| 多数据源融合 | 行情 + 新闻 + 公告 + 资金流四维数据 |
| 自动决策 | 投资委员会投票机制，每日自动输出 |
| 可解释性 | 每个决策附带完整推理链 |
| 自我进化 | Self-Reflection Loop 自动学习历史错误 |

### 1.3 禁止事项

- ❌ 纯聊天机器人
- ❌ 纯规则系统（无 LLM 推理）
- ❌ 单一问答系统

---

## 2. 系统架构

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        Streamlit Frontend                        │
│  ┌──────────┐  ┌──────────────┐  ┌──────────┐  ┌─────────────┐ │
│  │  首页概览  │  │  股票分析页   │  │  复盘页   │  │  系统设置页  │ │
│  └──────────┘  └──────────────┘  └──────────┘  └─────────────┘ │
└────────────────────────┬────────────────────────────────────────┘
                         │ REST API
┌────────────────────────▼────────────────────────────────────────┐
│                     FastAPI Backend (Orchestrator)                │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                  Workflow Engine (LangGraph)              │    │
│  │                                                          │    │
│  │  ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌─────┐ ┌────┐│    │
│  │  │ Mkt │→│News │→│Ann  │→│Flow │→│Risk │→│Vote │→│Refl││    │
│  │  │Agent│ │Agent│ │Agent│ │Agent│ │Agent│ │Agent│ │Agt ││    │
│  │  └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └─────┘ └────┘│    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────────┐   │
│  │ LLM Adpt │  │Data Layer│  │ DB Layer │  │ Vector Store  │   │
│  │ OpenAI   │  │ Tushare  │  │ SQLite   │  │   ChromaDB    │   │
│  │ Claude   │  │ AkShare  │  │          │  │               │   │
│  │ DeepSeek │  │ EastMney │  │          │  │               │   │
│  │ Qwen     │  │          │  │          │  │               │   │
│  └──────────┘  └──────────┘  └──────────┘  └───────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 数据流

```
每日定时触发 (08:30)
       │
       ▼
┌──────────────┐     ┌───────────────┐
│ Market Agent │────▶│ MarketReport  │
└──────┬───────┘     └───────────────┘
       │
       ├─── 并行 ───┐
       ▼            ▼
┌──────────────┐ ┌───────────────┐
│ News Agent   │ │ Announcement  │
│              │ │    Agent      │
└──────┬───────┘ └──────┬────────┘
       │                │
       ▼                ▼
  SentimentReport  AnnouncementReport
       │                │
       ├─── 汇聚 ───────┤
       ▼                ▼
┌──────────────┐
│ Capital Flow │
│    Agent     │
└──────┬───────┘
       │
       ▼
  CapitalFlowScore
       │
       ▼
┌──────────────┐
│ Risk Control │
│    Agent     │
└──────┬───────┘
       │
       ▼
   RiskAssessment
       │
       ▼
┌──────────────┐
│ Investment   │
│ Committee    │ ◄── 4 位专家投票
└──────┬───────┘
       │
       ▼
  FinalDecision (BUY/SELL/HOLD)
       │
       ▼
┌──────────────┐
│  Reflection  │ ◄── 对比昨日推荐 vs 今日结果
│    Agent     │
└──────┬───────┘
       │
       ▼
  ReflectionReport → 调整权重 → 存入向量库
```

### 2.3 Agent 执行顺序

| 阶段 | Agent | 依赖 | 并行 |
|------|-------|------|------|
| 1 | Market Agent | 无 | — |
| 2 | News Agent | Market Report | ✅ 与 Announcement 并行 |
| 2 | Announcement Agent | Market Report | ✅ 与 News 并行 |
| 2 | Capital Flow Agent | Market Report | ✅ 与 News/Ann 并行 |
| 3 | Risk Control Agent | 阶段 2 全部结果 | — |
| 4 | Investment Committee | Risk + 阶段 2 全部 | — |
| 5 | Reflection Agent | 昨日决策 + 今日结果 | — |

---

## 3. Agent 详细设计

### 3.1 Market Data Agent

**职责**：采集 A 股市场行情数据

**数据源**：
- Tushare: `daily`, `daily_basic`, `index_daily`
- 备用 AkShare: `stock_zh_a_hist`, `stock_board_concept_name_em`

**输出结构**：

```python
class MarketReport(BaseModel):
    timestamp: datetime
    market_overview: MarketOverview        # 大盘概况
    hot_sectors: list[SectorInfo]          # 热门板块
    top_gainers: list[StockQuote]          # 涨幅榜
    top_losers: list[StockQuote]           # 跌幅榜
    volume_leaders: list[StockQuote]       # 成交量排行
    recommended_pool: list[str]            # 初筛股票池 (代码列表)

class MarketOverview(BaseModel):
    sh_index: float           # 上证指数
    sh_change_pct: float      # 上证涨跌幅
    sz_index: float           # 深证指数
    sz_change_pct: float
    cyb_index: float          # 创业板指
    cyb_change_pct: float
    total_volume: float       # 两市总成交额(亿)
    up_count: int             # 上涨家数
    down_count: int           # 下跌家数
    limit_up_count: int       # 涨停家数
    limit_down_count: int     # 跌停家数
```

**筛选逻辑**：
1. 排除 ST 股票
2. 排除上市不足 60 天
3. 排除日均成交额 < 5000 万
4. 按量价齐升 + 板块热度综合排序
5. 输出 Top 50 进入候选池

---

### 3.2 News Analysis Agent

**职责**：分析财经新闻，输出情感倾向和影响评分

**数据源**：
- Tushare: `news` 接口
- 备用: 东方财富新闻爬虫

**LLM Prompt 设计**：

```
你是一名专业的 A 股财经新闻分析师。

请分析以下新闻对相关股票的影响：

标题：{title}
正文：{content}
涉及股票：{stock_list}

请输出 JSON：
{
  "sentiment": "positive|neutral|negative",
  "impact_score": 0-100,
  "affected_stocks": ["600519", ...],
  "reason": "一句话解释",
  "key_factors": ["因素1", "因素2"]
}
```

**输出结构**：

```python
class NewsSentiment(BaseModel):
    news_id: str
    title: str
    sentiment: Literal["positive", "neutral", "negative"]
    impact_score: int  # 0-100
    affected_stocks: list[str]
    reason: str
    key_factors: list[str]

class NewsReport(BaseModel):
    timestamp: datetime
    overall_sentiment: float  # -1 到 1
    news_items: list[NewsSentiment]
    top_positive: list[NewsSentiment]
    top_negative: list[NewsSentiment]
```

---

### 3.3 Announcement Analysis Agent

**职责**：分析上市公司公告，提取关键财务指标变化

**支持格式**：PDF / TXT / HTML

**LLM Prompt 设计**：

```
你是一名专业的上市公司公告分析师。

请分析以下公告内容：

公司：{company_name}
股票代码：{stock_code}
公告标题：{title}
公告内容：{content}

请提取并输出 JSON：
{
  "announcement_type": "业绩预告|业绩快报|分红|增减持|定增|其他",
  "revenue_change": "增长/下降/持平/未知",
  "revenue_change_pct": "具体百分比或null",
  "net_profit_change": "增长/下降/持平/未知",
  "net_profit_change_pct": "具体百分比或null",
  "cash_flow_status": "positive|negative|neutral|unknown",
  "risk_items": ["风险1", "风险2"],
  "positive_items": ["利好1", "利好2"],
  "overall_assessment": "positive|neutral|negative",
  "confidence": 0.0-1.0,
  "reason": "一句话总结"
}
```

**输出结构**：

```python
class AnnouncementAnalysis(BaseModel):
    stock_code: str
    stock_name: str
    announcement_type: str
    revenue_change: str
    revenue_change_pct: Optional[float]
    net_profit_change: str
    net_profit_change_pct: Optional[float]
    cash_flow_status: str
    risk_items: list[str]
    positive_items: list[str]
    overall_assessment: str
    confidence: float
    reason: str

class AnnouncementReport(BaseModel):
    timestamp: datetime
    announcements: list[AnnouncementAnalysis]
    positive_stocks: list[str]
    negative_stocks: list[str]
```

---

### 3.4 Capital Flow Agent

**职责**：分析资金流向，识别主力动向

**数据源**：
- Tushare: `moneyflow`, `hsgt_top10` (北向), `top_list` (龙虎榜)
- 备用 AkShare: `stock_individual_fund_flow`

**分析维度**：

| 维度 | 指标 | 权重 |
|------|------|------|
| 主力资金 | 大单/超大单净流入 | 40% |
| 北向资金 | 沪深港通净买入 | 30% |
| 龙虎榜 | 机构席位净买入 | 20% |
| 融资融券 | 融资余额变化 | 10% |

**输出结构**：

```python
class StockFlowScore(BaseModel):
    stock_code: str
    stock_name: str
    main_net_inflow: float       # 主力净流入(万)
    north_net_buy: float         # 北向净买入(万)
    dragon_tiger_net: float      # 龙虎榜净买入(万)
    margin_balance_change: float # 融资余额变化(万)
    composite_score: float       # 综合评分 0-100
    signal: str                  # "strong_inflow|inflow|neutral|outflow|strong_outflow"

class CapitalFlowReport(BaseModel):
    timestamp: datetime
    market_flow_summary: str     # 市场整体资金面描述
    north_bound_total: float     # 北向资金合计净买入
    top_inflow: list[StockFlowScore]
    top_outflow: list[StockFlowScore]
```

---

### 3.5 Risk Control Agent

**职责**：综合评估投资风险，输出仓位建议

**评估维度**：

```python
class RiskFactor(BaseModel):
    name: str           # 风险因子名称
    score: float        # 0-100, 越高越危险
    weight: float       # 权重
    description: str    # 说明

class RiskAssessment(BaseModel):
    stock_code: str
    stock_name: str
    risk_level: Literal["low", "medium", "high", "extreme"]
    risk_score: float   # 0-100 综合风险分
    factors: list[RiskFactor]
    suggested_position: float  # 0-100% 建议仓位
    max_loss_pct: float        # 建议止损线
    reason: str
```

**风险因子清单**：

| 因子 | 计算方式 | 权重 |
|------|----------|------|
| 波动率风险 | 20日波动率 | 20% |
| 流动性风险 | 日均换手率 | 15% |
| 集中度风险 | 单票仓位上限 | 15% |
| 追涨风险 | 近5日涨幅 | 15% |
| 情绪风险 | 新闻情感极端值 | 15% |
| 资金流风险 | 资金流出强度 | 10% |
| 基本面风险 | 公告负面因素 | 10% |

---

### 3.6 Investment Committee Agent

**职责**：模拟投资委员会投票，做出最终决策

**委员会成员**：

| 成员 | 角色 | 关注重点 | 权重 |
|------|------|----------|------|
| 价值投资专家 | 基本面 | PE/PB/ROE/现金流 | 30% |
| 技术分析专家 | 技术面 | K线/均线/MACD/RSI | 25% |
| 新闻分析专家 | 消息面 | 新闻情感/公告影响 | 25% |
| 风险控制专家 | 风控 | 风险评分/仓位合理性 | 20% |

**投票机制**：

```python
class ExpertVote(BaseModel):
    expert_name: str
    vote: Literal["BUY", "SELL", "HOLD"]
    confidence: float  # 0-1
    reasoning: str     # 推理过程
    key_factors: list[str]

class CommitteeDecision(BaseModel):
    stock_code: str
    stock_name: str
    votes: list[ExpertVote]
    vote_summary: dict  # {"BUY": 2, "SELL": 1, "HOLD": 1}
    final_action: Literal["BUY", "SELL", "HOLD"]
    weighted_score: float  # 加权得分
    position_pct: float    # 建议仓位
    holding_days: str      # 建议持有天数
    entry_price: float     # 建议入场价
    stop_loss: float       # 止损价
    take_profit: float     # 止盈价
    reasons: list[str]     # 综合理由
    risks: list[str]       # 风险提示
```

**决策逻辑**：

```
1. 每位专家独立分析，输出投票 + 推理
2. 加权计票：票数 × 专家权重
3. 多数票决：票数 > 50% 的选项胜出
4. 平票处理：风险控制专家有否决权
5. 输出最终决策 + 完整推理链
```

---

### 3.7 Reflection Agent (Self-Reflection Loop)

**职责**：每日复盘，从历史决策中学习

**复盘流程**：

```
1. 获取昨日推荐列表
2. 获取今日实际行情
3. 计算每只推荐股票的实际收益
4. 对比预测 vs 实际，分析偏差原因
5. 调整各 Agent 权重
6. 将经验存入向量数据库
```

**输出结构**：

```python
class StockReview(BaseModel):
    stock_code: str
    stock_name: str
    yesterday_action: str        # 昨日推荐动作
    yesterday_price: float       # 昨日推荐时价格
    today_price: float           # 今日价格
    actual_return: float         # 实际收益率
    result: Literal["success", "partial", "fail"]
    accuracy_score: float        # 预测准确度 0-1
    deviation_reasons: list[str] # 偏差原因
    improvement: list[str]       # 改进建议

class DailyReflection(BaseModel):
    date: str
    total_recommended: int
    success_count: int
    fail_count: int
    win_rate: float
    avg_return: float
    max_gain: float
    max_loss: float
    portfolio_return: float      # 组合收益率
    benchmark_return: float      # 基准收益率 (沪深300)
    alpha: float                 # 超额收益
    stock_reviews: list[StockReview]
    weight_adjustments: dict     # 权重调整记录
    lessons_learned: list[str]   # 经验教训
    next_day_bias: str           # 次日策略倾向
```

**权重调整算法**：

```python
def adjust_weights(reflection: DailyReflection, current_weights: dict) -> dict:
    """
    基于复盘结果调整各维度权重
    - 成功的决策维度 → 权重上调
    - 失败的决策维度 → 权重下调
    - 调整幅度: ±5%，上下限 [10%, 50%]
    """
    new_weights = current_weights.copy()
    for review in reflection.stock_reviews:
        if review.result == "success":
            # 找出该决策中贡献最大的维度，上调权重
            boost_dimension(review.deviation_reasons, new_weights, +0.05)
        elif review.result == "fail":
            # 找出导致失败的维度，下调权重
            reduce_dimension(review.deviation_reasons, new_weights, -0.05)
    return normalize_weights(new_weights)
```

---

## 4. 数据库设计

### 4.1 SQLite 表结构

```sql
-- 每日决策记录
CREATE TABLE daily_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    stock_code TEXT NOT NULL,
    stock_name TEXT,
    action TEXT NOT NULL,          -- BUY/SELL/HOLD
    position_pct REAL,
    entry_price REAL,
    stop_loss REAL,
    take_profit REAL,
    holding_days TEXT,
    score REAL,
    reasons TEXT,                  -- JSON array
    risks TEXT,                    -- JSON array
    votes TEXT,                    -- JSON: 每位专家投票
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 市场数据缓存
CREATE TABLE market_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    stock_code TEXT NOT NULL,
    open REAL, high REAL, low REAL, close REAL,
    volume REAL, amount REAL,
    turnover_rate REAL,
    pe REAL, pb REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, stock_code)
);

-- 新闻分析记录
CREATE TABLE news_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    news_id TEXT,
    title TEXT,
    sentiment TEXT,
    impact_score INTEGER,
    affected_stocks TEXT,         -- JSON array
    reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 公告分析记录
CREATE TABLE announcement_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    stock_code TEXT,
    stock_name TEXT,
    announcement_type TEXT,
    overall_assessment TEXT,
    details TEXT,                  -- JSON: 完整分析
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 资金流记录
CREATE TABLE capital_flow (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    stock_code TEXT NOT NULL,
    main_net_inflow REAL,
    north_net_buy REAL,
    composite_score REAL,
    signal TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 复盘记录
CREATE TABLE daily_reflection (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    total_recommended INTEGER,
    success_count INTEGER,
    fail_count INTEGER,
    win_rate REAL,
    avg_return REAL,
    portfolio_return REAL,
    benchmark_return REAL,
    alpha REAL,
    details TEXT,                  -- JSON: 完整复盘
    lessons TEXT,                  -- JSON: 经验教训
    weight_adjustments TEXT,       -- JSON: 权重调整
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 资金账户
CREATE TABLE portfolio_account (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    total_assets REAL,            -- 总资产
    cash REAL,                    -- 现金
    market_value REAL,            -- 持仓市值
    daily_pnl REAL,              -- 当日盈亏
    total_pnl REAL,              -- 累计盈亏
    total_return REAL,           -- 累计收益率
    positions TEXT,               -- JSON: 持仓明细
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 权重配置
CREATE TABLE agent_weights (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    weights TEXT NOT NULL,         -- JSON: 各维度权重
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 持仓记录
CREATE TABLE holdings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    stock_code TEXT NOT NULL,
    stock_name TEXT,
    shares INTEGER,
    avg_cost REAL,
    current_price REAL,
    market_value REAL,
    pnl REAL,
    pnl_pct REAL,
    buy_date TEXT,
    status TEXT DEFAULT 'holding', -- holding/sold
    sell_date TEXT,
    sell_price REAL,
    sell_pnl REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_decisions_date ON daily_decisions(date);
CREATE INDEX idx_market_date_code ON market_data(date, stock_code);
CREATE INDEX idx_holdings_status ON holdings(status);
CREATE INDEX idx_reflection_date ON daily_reflection(date);
```

### 4.2 ChromaDB 向量存储

**Collection: `investment_memory`**

```python
# 存储内容
{
    "documents": [
        "2026-05-15 推荐买入600519贵州茅台，理由：北向资金连续3日净流入+Q1业绩超预期。实际结果：+2.3%，判断正确。关键因素：资金面信号准确。"
    ],
    "metadatas": [{
        "date": "2026-05-15",
        "stock_code": "600519",
        "action": "BUY",
        "result": "success",
        "return_pct": 2.3,
        "key_factors": "north_bound,earnings"
    }],
    "ids": ["reflection_20260515_600519"]
}
```

**用途**：
- Reflection Agent 查询相似历史场景
- 投资委员会参考历史相似决策
- 支持 RAG 增强推理

---

## 5. LLM Adapter 设计

### 5.1 统一接口

```python
class LLMAdapter(ABC):
    """统一 LLM 调用接口"""

    @abstractmethod
    async def chat(self, messages: list[dict], **kwargs) -> str:
        """基础对话"""

    @abstractmethod
    async def chat_json(self, messages: list[dict], schema: dict) -> dict:
        """结构化输出 (强制 JSON)"""

    @abstractmethod
    def get_model_name(self) -> str:
        """返回当前模型名"""
```

### 5.2 支持的模型

| Provider | 模型 | 用途 |
|----------|------|------|
| OpenAI | gpt-4o | 通用推理 |
| Anthropic | claude-sonnet-4-20250514 | 长文本分析 |
| DeepSeek | deepseek-chat | 性价比推理 |
| Aliyun | qwen-max | 中文优化 |

### 5.3 降级策略

```
首选模型调用失败
    → 重试 2 次 (指数退避)
    → 切换备用模型
    → 最终兜底: 返回规则引擎结果
```

---

## 6. API 设计

### 6.1 后端 API 端点

```
POST   /api/run/daily              # 触发每日分析流程
GET    /api/decisions/today         # 获取今日决策
GET    /api/decisions/{date}        # 获取指定日期决策
GET    /api/stock/{code}            # 获取个股分析详情
GET    /api/stock/{code}/history    # 获取个股历史决策
GET    /api/portfolio               # 获取当前持仓
GET    /api/portfolio/history       # 获取资金曲线
GET    /api/reflection/today        # 获取今日复盘
GET    /api/reflection/history      # 获取历史复盘
GET    /api/weights                 # 获取当前权重配置
POST   /api/weights                 # 更新权重配置
GET    /api/system/status           # 系统状态
POST   /api/stock/analyze           # 手动分析指定股票
```

### 6.2 响应格式

```json
{
    "code": 200,
    "message": "success",
    "data": { ... },
    "timestamp": "2026-06-02T10:30:00"
}
```

---

## 7. 前端设计系统

### 7.1 设计原则

- **稳健 · 透明 · 进化**：品牌个性三词
- 数据优先，装饰其次
- 密度合理，不堆砌
- 状态即语言（颜色+形状双编码）
- 渐进式披露（概览一眼可见，细节按需展开）
- 一致即信任（跨页面统一视觉语言）

### 7.2 色板 (OKLCH)

| 角色 | 色值 | 用途 |
|------|------|------|
| 主色 | `#2563EB` (蓝) | 信任、稳定，按钮/链接/选中态 |
| 辅色 | `#0D9488` (青) | 进化、成长，状态指示 |
| 涨 | `#16A34A` (绿) | 正收益、买入信号 |
| 跌 | `#DC2626` (红) | 负收益、卖出信号 |
| 表面 | `#F8F9FB` | 卡片/面板背景 |
| 文字 | `#1A1F2E` | 主文字，近黑带微蓝 |

色盲可辨识：涨跌色同时使用形状/图标编码（▲/▼），不仅依赖红绿。

### 7.3 字体

- **主字体**: Inter + Noto Sans CJK SC（系统字体栈兜底）
- **等宽字体**: JetBrains Mono（股票代码、价格、技术指标）
- **字号阶梯**: 12px / 13px / 14px / 16px / 20px / 24px（固定 rem，1.2 倍比）

### 7.4 组件

| 组件 | 用途 | 特点 |
|------|------|------|
| Badge | BUY/SELL/HOLD 标签 | 颜色+图标双编码，圆角 4px |
| Risk Indicator | 风险等级 | 点阵式（绿/黄/红圆点+文字） |
| Vote Card | 专家投票 | 灰底卡片，等宽推理文字 |
| News Item | 新闻条目 | 左侧 6px 情感色条 |
| Agent Pipeline | 管线节点 | 横向标签链，active 状态高亮 |
| Metric Card | 数据指标 | 大号等宽数字+小号标签 |

### 7.5 页面布局

**概览 (Dashboard)**
- 顶部 4 列指标卡片
- Agent 管线状态
- 左右分栏：今日推荐(2/3) + 当前持仓(1/3)
- 底部资金曲线（Plotly 折线图，蓝色填充）

**股票分析**
- 搜索输入 + 分析按钮
- 价格头部（代码+价格+趋势）
- 双栏：技术指标(左) + 资金流向(右)
- 新闻列表（情感色条）
- 风险评估（因子条形图）
- 投资委员会（投票卡片网格 + 最终决策面板）

**复盘中心**
- 4 列统计指标
- 资金曲线图表
- 历史推荐表格
- AI 复盘分析（可折叠面板：经验教训+权重调整+次日策略）

**系统设置**
- 系统状态面板
- Agent 管线可视化
- 权重配置表单
- 数据源表格
- 环境变量表格

### 7.6 动效

- 状态转换: 150-200ms ease-out
- 数字加载: 300ms count-up
- Agent 管线: active 节点 opacity 脉冲
- 无纯装饰动画
- 支持 `prefers-reduced-motion`

---

## 8. 项目目录结构

```
AgentVest/
├── frontend/                   # Streamlit 前端
│   ├── app.py                  # 主入口 + 侧边栏导航
│   ├── theme.css               # 设计系统 CSS 主题
│   ├── .streamlit/
│   │   └── config.toml         # Streamlit 主题配置
│   ├── pages/
│   │   ├── 1_Dashboard.py      # 概览：指标、推荐、持仓、资金曲线
│   │   ├── 2_Stock_Analysis.py # 股票分析：技术面、资金流、新闻、投票
│   │   ├── 3_Review.py         # 复盘：统计、历史、AI 分析
│   │   └── 4_Settings.py       # 设置：系统状态、权重、数据源
│   ├── components/
│   │   └── ui.py               # 共享 UI 组件（Badge/VoteCard/NewsItem 等）
│   └── utils/
│       └── api_client.py       # API 调用封装
│
├── backend/                    # FastAPI 后端
│   ├── main.py                 # FastAPI 入口
│   ├── api/
│   │   ├── routes/
│   │   │   ├── decisions.py    # 决策 API
│   │   │   ├── portfolio.py    # 持仓 API
│   │   │   ├── reflection.py   # 复盘 API
│   │   │   ├── stock.py        # 个股 API
│   │   │   └── system.py       # 系统 API
│   │   └── deps.py             # 依赖注入
│   ├── core/
│   │   ├── config.py           # 配置管理
│   │   ├── scheduler.py        # 定时任务
│   │   └── events.py           # 事件管理
│   └── services/
│       ├── decision_service.py # 决策服务
│       ├── portfolio_service.py# 持仓服务
│       └── reflection_service.py# 复盘服务
│
├── agents/                     # Agent 定义
│   ├── base.py                 # 基础 Agent 类
│   ├── market_agent.py         # 市场数据 Agent
│   ├── news_agent.py           # 新闻分析 Agent
│   ├── announcement_agent.py   # 公告分析 Agent
│   ├── capital_flow_agent.py   # 资金流 Agent
│   ├── risk_agent.py           # 风险控制 Agent
│   ├── committee_agent.py      # 投资委员会 Agent
│   ├── reflection_agent.py     # 复盘 Agent
│   └── orchestrator.py         # 编排器 (LangGraph)
│
├── data/                       # 数据层
│   ├── providers/
│   │   ├── base.py             # 数据源基类
│   │   ├── tushare_provider.py # Tushare 实现
│   │   ├── akshare_provider.py # AkShare 实现
│   │   └── eastmoney_provider.py # 东方财富实现
│   ├── cache.py                # 数据缓存
│   └── processors/
│       ├── stock_filter.py     # 股票筛选
│       └── indicator.py        # 技术指标计算
│
├── database/                   # 数据库
│   ├── models.py               # SQLAlchemy 模型
│   ├── crud.py                 # CRUD 操作
│   ├── init_db.py              # 初始化脚本
│   └── migrations/             # 迁移脚本
│
├── llm/                        # LLM 适配层
│   ├── adapter.py              # 统一接口
│   ├── openai_adapter.py       # OpenAI
│   ├── claude_adapter.py       # Claude
│   ├── deepseek_adapter.py     # DeepSeek
│   ├── qwen_adapter.py         # Qwen
│   └── fallback.py             # 降级策略
│
├── tests/                      # 测试
│   ├── test_agents/
│   ├── test_data/
│   ├── test_api/
│   └── conftest.py
│
├── docker/                     # Docker 部署
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── .env.example
│
├── docs/                       # 文档
│   ├── SYSTEM_DESIGN.md        # 本文档
│   ├── API.md                  # API 文档
│   └── DEPLOYMENT.md           # 部署文档
│
├── PRODUCT.md                  # 产品战略文档
├── DESIGN.md                   # 视觉设计规范
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 9. 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| 前端 | Streamlit + Plotly + 自研 CSS 设计系统 | 1.35+ |
| 后端 | FastAPI | 0.111+ |
| Agent | LangGraph | 0.2+ |
| LLM | LangChain | 0.2+ |
| 数据库 | SQLAlchemy + SQLite | 2.0+ |
| 向量库 | ChromaDB | 0.5+ |
| 数据源 | Tushare / AkShare / 东方财富 | 最新 |
| 定时 | APScheduler | 3.10+ |
| 测试 | Pytest | 8.0+ |

---

## 10. 部署方案

### 10.1 Docker Compose

```yaml
services:
  agentvest:
    build: .
    ports:
      - "8501:8501"   # Streamlit
      - "8000:8000"   # FastAPI
    volumes:
      - ./data:/app/data
      - ./database:/app/database
    env_file:
      - .env
```

### 10.2 环境变量

```env
# LLM
OPENAI_API_KEY=sk-xxx
DEEPSEEK_API_KEY=sk-xxx
QWEN_API_KEY=sk-xxx

# 数据源
TUSHARE_TOKEN=xxx

# 系统
DEFAULT_LLM=deepseek
LOG_LEVEL=INFO
DB_PATH=./database/agentvest.db
```

---

## 11. 开发计划

| 阶段 | 内容 | 优先级 |
|------|------|--------|
| P0 | 项目骨架 + 配置 + DB | ★★★ |
| P1 | 数据层 (Tushare/AkShare) | ★★★ |
| P2 | LLM Adapter | ★★★ |
| P3 | Market Agent | ★★★ |
| P4 | News Agent | ★★★ |
| P5 | Announcement Agent | ★★☆ |
| P6 | Capital Flow Agent | ★★☆ |
| P7 | Risk Agent | ★★★ |
| P8 | Committee Agent | ★★★ |
| P9 | Orchestrator (LangGraph) | ★★★ |
| P10 | Reflection Agent | ★★☆ |
| P11 | Backend API | ★★★ |
| P12 | Frontend Dashboard | ★★★ |
| P13 | Frontend 其他页面 | ★★☆ |
| P14 | Portfolio 服务 | ★★☆ |
| P15 | Docker + 文档 | ★☆☆ |

---

## 12. 设计决策说明

### Q: 为什么用 LangGraph 而不是纯 LangChain?
LangGraph 支持有状态的工作流编排，天然适合多 Agent 顺序/并行执行场景。状态机模型比 Chain 更灵活。

### Q: 为什么投资委员会用投票而不是加权平均?
投票机制更接近真实投资委员会运作方式，且每个专家的推理过程完全透明，符合"可解释性"要求。

### Q: 为什么用 ChromaDB 而不是 Milvus/Weaviate?
ChromaDB 零依赖、嵌入式，适合比赛场景的单机部署，且 API 简洁。

### Q: Reflection Agent 的权重调整会不会过拟合?
设置了 ±5% 单次调整上限和 [10%, 50%] 的边界约束，防止极端调整。

---

*文档版本: v1.1*
*最后更新: 2026-06-03*
