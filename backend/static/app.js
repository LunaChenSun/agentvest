/* AgentVest 前端 JS */

const API = '/api';

// API 请求
async function fetchApi(endpoint, timeout = 30000) {
    try {
        const resp = await fetch(`${API}${endpoint}`, { signal: AbortSignal.timeout(timeout) });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        return data.data || data;
    } catch (e) {
        console.error(`API 错误: ${endpoint}`, e);
        return null;
    }
}

async function postApi(endpoint, body = null, timeout = 60000) {
    try {
        const resp = await fetch(`${API}${endpoint}`, {
            method: 'POST',
            headers: body ? { 'Content-Type': 'application/json' } : {},
            body: body ? JSON.stringify(body) : null,
            signal: AbortSignal.timeout(timeout),
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        return data.data || data;
    } catch (e) {
        console.error(`API 错误: ${endpoint}`, e);
        return null;
    }
}

// 格式化
function formatCurrency(value) {
    if (Math.abs(value) >= 1e8) return `¥${(value / 1e8).toFixed(2)}亿`;
    if (Math.abs(value) >= 1e4) return `¥${(value / 1e4).toFixed(1)}万`;
    return `¥${value.toLocaleString()}`;
}

function formatPct(value) {
    const sign = value > 0 ? '+' : '';
    return `${sign}${value.toFixed(2)}%`;
}

function pnlColor(value) {
    if (value > 0) return 'var(--gain)';
    if (value < 0) return 'var(--loss)';
    return 'var(--hold)';
}

function actionBadge(action) {
    const cls = { BUY: 'badge--buy', SELL: 'badge--sell', HOLD: 'badge--hold' }[action] || 'badge--hold';
    const label = { BUY: '买入', SELL: '卖出', HOLD: '观望' }[action] || action;
    const emoji = { BUY: '▲', SELL: '▼', HOLD: '●' }[action] || '●';
    return `<span class="badge ${cls}">${emoji} ${label}</span>`;
}

function riskIndicator(level, score) {
    const label = { low: '低风险', medium: '中风险', high: '高风险', extreme: '极高风险' }[level] || level;
    return `<span class="risk risk--${level}"><span class="risk__dot"></span>${label} (${score.toFixed(0)})</span>`;
}

// 加载指标
async function loadMetrics(containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const [portfolio, reflections] = await Promise.all([
        fetchApi('/portfolio'),
        fetchApi('/reflection/history'),
    ]);

    const account = portfolio?.account || {};
    const total = account.total_assets || 500000;
    const pnl = account.daily_pnl || 0;
    const ret = account.total_return || 0;
    const winRate = reflections?.[0]?.win_rate || 0;

    container.innerHTML = `
        <div class="metric-card">
            <div class="metric-card__label">总资产</div>
            <div class="metric-card__value">${formatCurrency(total)}</div>
        </div>
        <div class="metric-card">
            <div class="metric-card__label">今日盈亏</div>
            <div class="metric-card__value">${formatCurrency(pnl)}</div>
            <div class="metric-card__delta metric-card__delta--${pnl >= 0 ? 'up' : 'down'}">${total > 0 ? ((pnl/total)*100).toFixed(2) : 0}%</div>
        </div>
        <div class="metric-card">
            <div class="metric-card__label">累计收益</div>
            <div class="metric-card__value">${formatPct(ret)}</div>
        </div>
        <div class="metric-card">
            <div class="metric-card__label">胜率</div>
            <div class="metric-card__value">${(winRate * 100).toFixed(0)}%</div>
        </div>
    `;
}

// 加载推荐
async function loadDecisions(containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const decisions = await fetchApi('/decisions/today');

    if (!decisions || decisions.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-state__icon">📊</div>
                <div class="empty-state__title">暂无推荐</div>
                <div class="empty-state__desc">今日分析尚未运行</div>
                <button class="btn btn--primary" onclick="runDailyAnalysis(this)" style="margin-top:1rem">🚀 运行每日分析</button>
            </div>
        `;
        return;
    }

    // 分组：买入/卖出优先显示，观望放后面
    const buySell = decisions.filter(d => d.action === 'BUY' || d.action === 'SELL');
    const hold = decisions.filter(d => d.action === 'HOLD');

    const renderDecision = (d) => {
        const reasons = d.reasons || [];
        const reason = Array.isArray(reasons) && reasons.length > 0 ? reasons[0] : '';
        return `
            <div class="recommendation">
                <div>${actionBadge(d.action || 'HOLD')}</div>
                <div class="recommendation__info">
                    <div class="recommendation__name">${d.stock_name || d.stock_code}</div>
                    <div class="recommendation__code">${d.stock_code || ''}</div>
                    ${reason ? `<div class="recommendation__reason">${reason}</div>` : ''}
                </div>
                <div class="recommendation__score">
                    <div class="recommendation__score-value">${d.score || 0}</div>
                    <div class="recommendation__score-label">仓位 ${d.position_pct || 0}%</div>
                </div>
            </div>
        `;
    };

    let html = '';
    if (buySell.length > 0) {
        html += buySell.map(renderDecision).join('');
    }
    if (hold.length > 0) {
        if (buySell.length > 0) html += '<div style="font-size:0.75rem;color:var(--faint);margin:12px 0 8px;text-transform:uppercase;letter-spacing:0.04em;">观望</div>';
        html += hold.slice(0, 10).map(renderDecision).join('');
        if (hold.length > 10) {
            html += `<div style="font-size:0.75rem;color:var(--faint);text-align:center;padding:8px 0;">还有 ${hold.length - 10} 只观望股票</div>`;
        }
    }
    html += '<button class="btn" onclick="runDailyAnalysis(this)" style="margin-top:1rem">🔄 重新分析</button>';

    container.innerHTML = html;
}

// 加载持仓
async function loadHoldings(containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const portfolio = await fetchApi('/portfolio');
    const holdings = portfolio?.holdings || [];

    if (holdings.length === 0) {
        container.innerHTML = '<div style="text-align:center;padding:2rem 0;color:var(--faint);font-size:0.8125rem;">暂无持仓</div>';
        return;
    }

    container.innerHTML = holdings.map(h => {
        const color = pnlColor(h.pnl || 0);
        return `
            <div class="holding">
                <div class="holding__header">
                    <div>
                        <span class="holding__name">${h.stock_name || ''}</span>
                        <span class="holding__code">${h.stock_code || ''}</span>
                    </div>
                    <span class="holding__pnl" style="color:${color}">${formatPct(h.pnl_pct || 0)}</span>
                </div>
                <div class="holding__detail">${h.shares || 0}股 · 成本 ¥${(h.avg_cost || 0).toFixed(2)} · 盈亏 <span style="color:${color}">${formatCurrency(h.pnl || 0)}</span></div>
            </div>
        `;
    }).join('');
}

// 运行每日分析
async function runDailyAnalysis(btn) {
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> 分析中...';

    const result = await postApi('/run/daily', null, 300000);

    if (result) {
        btn.outerHTML = `<div class="success">分析完成，共 ${result.decisions_count || 0} 条决策</div>`;
        setTimeout(() => location.reload(), 1000);
    } else {
        btn.disabled = false;
        btn.innerHTML = '🚀 运行每日分析';
        alert('分析失败，请检查后端日志');
    }
}

// 股票分析
async function analyzeStock() {
    const input = document.getElementById('stock-code');
    const resultDiv = document.getElementById('analysis-result');
    const code = input.value.trim();

    if (!code) return;

    resultDiv.innerHTML = '<div class="loading"><span class="spinner"></span> 正在分析...</div>';

    const result = await fetchApi(`/stock/${code}`, 60000);

    if (!result || result.error) {
        resultDiv.innerHTML = `<div class="error">${result?.error || '分析失败'}</div>`;
        return;
    }

    const tech = result.technical || {};
    const flow = result.capital_flow || {};
    const news = result.news || {};
    const risk = result.risk || {};
    const committee = result.committee_decision || {};

    // 趋势颜色
    const trendColor = { up: 'var(--gain)', down: 'var(--loss)', 上涨: 'var(--gain)', 下跌: 'var(--loss)' }[tech.trend] || 'var(--hold)';

    // 资金流向
    const scores = flow.stock_scores || [];
    const s = scores[0] || {};
    const signalLabel = { strong_inflow: '强势流入', inflow: '流入', strong_outflow: '强势流出', outflow: '流出', neutral: '中性' }[s.signal] || s.signal || '';
    const signalColor = { strong_inflow: 'var(--gain)', inflow: 'var(--gain)', strong_outflow: 'var(--loss)', outflow: 'var(--loss)' }[s.signal] || 'var(--hold)';

    // 新闻
    const newsItems = news.news_items || [];

    // 风险
    const assessments = risk.risk_assessments || [];
    const r = assessments[0] || {};
    const factors = r.factors || [];

    // 委员会
    const decisions = committee.decisions || [];
    const decision = decisions[0] || {};
    const votes = decision.votes || [];

    resultDiv.innerHTML = `
        <!-- 价格标题 -->
        <div style="display:flex;align-items:baseline;gap:12px;margin-bottom:1.5rem;">
            <span style="font-size:1.5rem;font-weight:700;font-family:var(--font-mono);">${code}</span>
            <span style="font-size:1.25rem;font-weight:600;">¥${(tech.price || 0).toFixed(2)}</span>
            <span style="font-size:0.875rem;font-weight:500;color:${trendColor};">${tech.trend || '未知'}</span>
        </div>

        <!-- 关键指标 -->
        <div class="metrics">
            <div class="metric-card"><div class="metric-card__label">价格</div><div class="metric-card__value">¥${(tech.price || 0).toFixed(2)}</div></div>
            <div class="metric-card"><div class="metric-card__label">MA5</div><div class="metric-card__value">${(tech.ma5 || 0).toFixed(2)}</div></div>
            <div class="metric-card"><div class="metric-card__label">MA20</div><div class="metric-card__value">${(tech.ma20 || 0).toFixed(2)}</div></div>
            <div class="metric-card"><div class="metric-card__label">RSI14</div><div class="metric-card__value">${(tech.rsi14 || 0).toFixed(0)}</div></div>
            <div class="metric-card"><div class="metric-card__label">趋势</div><div class="metric-card__value">${tech.trend || '未知'}</div></div>
        </div>

        <hr class="divider">

        <!-- 技术指标 + 资金流向 -->
        <div class="cols cols--2">
            <div>
                <div class="section-label">技术指标</div>
                <div class="tech-card">
                    <div class="tech-card__label">MACD</div>
                    <div class="tech-card__values">
                        <span>DIF: ${(tech.macd_dif || 0).toFixed(4)}</span>
                        <span>DEA: ${(tech.macd_dea || 0).toFixed(4)}</span>
                        <span class="tech-card__signal">${tech.macd_signal || ''}</span>
                    </div>
                </div>
                <div class="tech-card">
                    <div class="tech-card__label">KDJ</div>
                    <div class="tech-card__values">
                        <span>K: ${(tech.kdj_k || 0).toFixed(1)}</span>
                        <span>D: ${(tech.kdj_d || 0).toFixed(1)}</span>
                        <span>J: ${(tech.kdj_j || 0).toFixed(1)}</span>
                        <span class="tech-card__signal">${tech.kdj_signal || ''}</span>
                    </div>
                </div>
                <div class="tech-card">
                    <div class="tech-card__label">RSI</div>
                    <div class="tech-card__values">
                        <span>RSI6: ${(tech.rsi6 || 0).toFixed(1)}</span>
                        <span>RSI14: ${(tech.rsi14 || 0).toFixed(1)}</span>
                        <span class="tech-card__signal">${tech.rsi_signal || ''}</span>
                    </div>
                </div>
                <div class="tech-card">
                    <div class="tech-card__label">布林带</div>
                    <div class="tech-card__values">
                        <span>上轨: ${(tech.boll_upper || 0).toFixed(2)}</span>
                        <span>中轨: ${(tech.boll_mid || 0).toFixed(2)}</span>
                        <span>下轨: ${(tech.boll_lower || 0).toFixed(2)}</span>
                        <span class="tech-card__signal">${tech.boll_signal || ''}</span>
                    </div>
                </div>
            </div>
            <div>
                <div class="section-label">资金流向</div>
                <div class="card">
                    <div style="display:flex;justify-content:space-between;margin-bottom:12px;">
                        <div>
                            <div style="font-size:0.6875rem;color:var(--muted);margin-bottom:4px;">主力净流入</div>
                            <div style="font-family:var(--font-mono);font-size:1.125rem;font-weight:600;color:${pnlColor(s.main_net_inflow || 0)};">${formatCurrency((s.main_net_inflow || 0) * 10000)}</div>
                        </div>
                        <div style="text-align:right;">
                            <div style="font-size:0.6875rem;color:var(--muted);margin-bottom:4px;">综合评分</div>
                            <div style="font-family:var(--font-mono);font-size:1.125rem;font-weight:600;">${(s.composite_score || 0).toFixed(0)}</div>
                        </div>
                    </div>
                    <div style="text-align:center;">
                        <span style="font-size:0.8125rem;font-weight:600;color:${signalColor};">${signalLabel}</span>
                    </div>
                </div>
            </div>
        </div>

        <hr class="divider">

        <!-- 新闻分析 -->
        <div class="section-label">新闻分析</div>
        <div class="card" style="margin-bottom:1.5rem;">
            ${newsItems.length > 0 ? newsItems.slice(0, 5).map(item => {
                const sentCls = { positive: 'positive', negative: 'negative', neutral: 'neutral' }[item.sentiment] || 'neutral';
                const sentLabel = { positive: '正面', negative: '负面', neutral: '中性' }[item.sentiment] || item.sentiment;
                return `
                    <div class="news-item">
                        <div class="news-item__bar news-item__bar--${sentCls}"></div>
                        <div>
                            <div class="news-item__title">${item.title || ''}</div>
                            <div class="news-item__meta">${sentLabel} · 影响 ${item.impact_score || 0}/100${item.reason ? ' · ' + item.reason : ''}</div>
                        </div>
                    </div>
                `;
            }).join('') : '<div style="color:var(--muted);font-size:0.8125rem;">暂无新闻数据</div>'}
        </div>

        <hr class="divider">

        <!-- 风险评估 -->
        <div class="section-label">风险评估</div>
        <div class="card" style="margin-bottom:1.5rem;">
            ${r.risk_level ? `
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                    ${riskIndicator(r.risk_level, r.risk_score || 0)}
                    <span style="font-size:0.8125rem;color:var(--muted);">建议仓位: <strong style="color:var(--ink);">${r.suggested_position || 0}%</strong></span>
                </div>
                ${r.reason ? `<div style="font-size:0.8125rem;color:var(--muted);line-height:1.5;margin-bottom:12px;">${r.reason}</div>` : ''}
                ${factors.map(f => {
                    const score = f.score || 0;
                    const cls = score < 40 ? 'low' : score < 70 ? 'medium' : 'high';
                    return `
                        <div class="risk-bar">
                            <div class="risk-bar__name">${f.name || ''}</div>
                            <div class="risk-bar__track"><div class="risk-bar__fill risk-bar__fill--${cls}" style="width:${Math.min(score, 100)}%"></div></div>
                            <div class="risk-bar__value">${score.toFixed(0)}</div>
                        </div>
                    `;
                }).join('')}
            ` : '<div style="color:var(--muted);font-size:0.8125rem;">暂无风险数据</div>'}
        </div>

        <hr class="divider">

        <!-- 投资委员会投票 -->
        <div class="section-label">投资委员会投票</div>
        ${votes.length > 0 ? `
            <div class="cols cols--${votes.length}" style="margin-bottom:1rem;">
                ${votes.map(v => `
                    <div class="vote-card">
                        <div class="vote-card__expert">${v.expert || ''}</div>
                        <div class="vote-card__vote" style="color:${{ BUY: 'var(--gain)', SELL: 'var(--loss)', HOLD: 'var(--hold)' }[v.vote] || 'var(--hold)'}">
                            ${{ BUY: '✅', SELL: '❌', HOLD: '⚠️' }[v.vote] || '●'} ${{ BUY: '买入', SELL: '卖出', HOLD: '观望' }[v.vote] || v.vote}
                        </div>
                        <div class="vote-card__reasoning">${v.reasoning || ''}</div>
                        ${v.key_factors ? `<div style="margin-top:6px;font-size:0.6875rem;color:var(--faint)">关键因素: ${v.key_factors.join(', ')}</div>` : ''}
                    </div>
                `).join('')}
            </div>
        ` : ''}

        ${decision.final_action ? `
            <div class="decision-card">
                <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px;">
                    <span style="font-size:0.8125rem;color:var(--muted);">最终决策</span>
                    ${actionBadge(decision.final_action)}
                </div>
                <div class="decision-card__row">
                    <div><span class="decision-card__item">仓位</span> <strong>${decision.position_pct || 0}%</strong></div>
                    <div><span class="decision-card__item">入场</span> <strong>¥${(decision.entry_price || 0).toFixed(2)}</strong></div>
                    <div><span class="decision-card__item">止损</span> <strong style="color:var(--loss)">¥${(decision.stop_loss || 0).toFixed(2)}</strong></div>
                    <div><span class="decision-card__item">止盈</span> <strong style="color:var(--gain)">¥${(decision.take_profit || 0).toFixed(2)}</strong></div>
                </div>
                ${(decision.reasons || []).map(r => `<div style="font-size:0.8125rem;color:var(--ink);line-height:1.6;">• ${r}</div>`).join('')}
                ${(decision.risks || []).map(r => `<div style="font-size:0.75rem;color:var(--warning);margin-top:4px;">⚠ ${r}</div>`).join('')}
            </div>
        ` : ''}
    `;
}

// 页面加载
document.addEventListener('DOMContentLoaded', () => {
    // 自动加载页面数据
    const page = document.body.dataset.page;

    if (page === 'dashboard') {
        loadMetrics('metrics');
        loadDecisions('decisions');
        loadHoldings('holdings');
    }

    if (page === 'analysis') {
        const input = document.getElementById('stock-code');
        const btn = document.getElementById('analyze-btn');
        if (input && btn) {
            btn.addEventListener('click', analyzeStock);
            input.addEventListener('keydown', e => { if (e.key === 'Enter') analyzeStock(); });
        }
    }
});
