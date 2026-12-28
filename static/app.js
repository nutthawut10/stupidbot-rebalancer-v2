/* ==========================================================================
   StupidBot Studio v2.1.0 — Frontend Application
   Swiss-Modern Clean Light Fintech UI + Apache ECharts 5 (Full Data Labels)
   ========================================================================== */

const APP_VERSION = '2.1.0';
const FONT_FAMILY = 'Prompt, -apple-system, BlinkMacSystemFont, sans-serif';

const PALETTE = {
  ink: '#111827',
  secondary: '#6B7280',
  muted: '#9CA3AF',
  border: '#E5E7EB',
  grid: '#F1F5F9',
  cobalt: '#1E40AF',
  teal: '#0F766E',
  slate: '#94A3B8',
  bronze: '#B45309',
  pos: '#047857',
  neg: '#B91C1C',
  surface: '#FFFFFF',
};

const ASSET_COLORS = {
  BTC: '#B45309',
  ETH: '#1E40AF',
  SOL: '#0F766E',
  USDT: '#64748B',
};

const state = {
  activeTab: 'overview',
  overviewRegime: 'all',
  speedMultiplier: 10,
  exchangeMode: 'paper',
  status: null,
  analytics: null,
  backtestData: null,
  charts: {},
  ws: null,
  wsRetryTimer: null,
  closing: false,
  allocations: { BTC: 40, ETH: 25, SOL: 15, USDT: 20 },
};

// --- Formatting & Helpers ---
function fmtUSD(v, decimals = 2) {
  const n = Number(v || 0);
  const sign = n < 0 ? '-' : '';
  return sign + '$' + Math.abs(n).toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function fmtPct(v, showPlus = true) {
  const n = Number(v || 0);
  const sign = n > 0 && showPlus ? '+' : '';
  return `${sign}${n.toFixed(2)}%`;
}

function fmtCompactUSD(v) {
  const n = Number(v || 0);
  const sign = n < 0 ? '-' : '';
  const abs = Math.abs(n);
  if (abs >= 1000000) return `${sign}$${(abs / 1000000).toFixed(2)}M`;
  if (abs >= 10000) return `${sign}$${(abs / 1000).toFixed(1)}k`;
  if (abs >= 1000) return `${sign}$${(abs / 1000).toFixed(2)}k`;
  return `${sign}$${Math.round(abs).toLocaleString('en-US')}`;
}

function fmtShortPct(v, showPlus = true) {
  const n = Number(v || 0);
  const sign = n > 0 && showPlus ? '+' : '';
  return `${sign}${n.toFixed(1)}%`;
}

function fmtShortTime(iso) {
  if (!iso) return '--';
  return String(iso).replace('T', ' ').slice(0, 16);
}

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function parseNumOrDefault(raw, fallback) {
  const n = Number.parseFloat(String(raw ?? ''));
  return Number.isFinite(n) ? n : fallback;
}

function clamp(v, min, max) {
  return Math.min(max, Math.max(min, v));
}

function extractNumericValue(val) {
  if (Array.isArray(val)) return Number(val[val.length - 1] || 0);
  return Number(val || 0);
}

function barDataWithLabels(values, color) {
  return values.map((raw) => {
    const val = Number(raw || 0);
    return {
      value: val,
      itemStyle: {
        borderRadius: val >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3],
      },
      label: {
        position: val >= 0 ? 'top' : 'bottom',
        color,
      },
    };
  });
}

function paddedBarBounds(allValues, step = 20) {
  if (!allValues.length) return {};
  const maxVal = Math.max(0, ...allValues);
  const minVal = Math.min(0, ...allValues);
  const span = Math.max(step, maxVal - minVal);
  const pad = Math.max(step * 0.65, span * 0.24);
  const maxSnapped = maxVal > 0
    ? Math.ceil((maxVal + pad) / step) * step
    : step;
  const minSnapped = minVal < 0
    ? Math.floor((minVal - pad) / step) * step
    : 0;
  return {
    min: minSnapped,
    max: maxSnapped,
    interval: step,
  };
}

function getViewportBucket() {
  if (window.innerWidth <= 720) return 'mobile';
  if (window.innerWidth <= 1180) return 'tablet';
  return 'desktop';
}

function isNarrowViewport() {
  return window.innerWidth <= 720;
}

let _lastViewportBucket = getViewportBucket();
let _analyticsReqSeq = 0;
let _tradesReqSeq = 0;
let _tradesDebounceTimer = null;

function showToast(title, body, tone = 'neutral') {
  const stack = document.getElementById('toast-stack');
  if (!stack) return;
  const el = document.createElement('div');
  el.className = `toast ${tone}`;
  el.innerHTML = `<div class="toast-title">${escapeHtml(title)}</div><div class="toast-body">${escapeHtml(body)}</div>`;
  stack.appendChild(el);
  while (stack.children.length > 3) {
    stack.removeChild(stack.firstChild);
  }
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transition = 'opacity 0.2s ease';
    setTimeout(() => el.remove(), 220);
  }, 3600);
}

function getOrInitChart(id) {
  const dom = document.getElementById(id);
  if (!dom || typeof echarts === 'undefined') return null;
  if (!state.charts[id]) {
    const chart = echarts.init(dom, null, { renderer: 'canvas' });
    state.charts[id] = chart;
    if (typeof ResizeObserver !== 'undefined') {
      const ro = new ResizeObserver(() => {
        if (!chart.isDisposed() && dom.clientWidth >= 120 && dom.clientHeight >= 80 && window.innerWidth >= 120) {
          chart.resize();
        }
      });
      ro.observe(dom);
    }
  }
  return state.charts[id];
}

function resizeVisibleCharts() {
  if (window.innerWidth < 120 || window.innerHeight < 120) return;
  Object.entries(state.charts).forEach(([id, chart]) => {
    const dom = document.getElementById(id);
    if (chart && !chart.isDisposed() && dom && dom.clientWidth >= 120 && dom.clientHeight >= 80) {
      chart.resize();
    }
  });
}

let _resizeTimer = null;
window.addEventListener('resize', () => {
  if (window.innerWidth < 120 || window.innerHeight < 120) return;
  clearTimeout(_resizeTimer);
  _resizeTimer = setTimeout(() => {
    if (window.innerWidth < 120 || window.innerHeight < 120) return;
    const nowBucket = getViewportBucket();
    if (nowBucket !== _lastViewportBucket) {
      _lastViewportBucket = nowBucket;
      if (state.analytics) {
        renderChart1Equity(state.analytics);
        renderChart2Pie(buildLivePieRows());
        renderChart3Donut(state.analytics);
        renderChart4Heatmap(state.analytics);
        renderChart5Bar(state.analytics);
      }
      if (state.backtestData) {
        renderBacktestCharts(state.backtestData);
      }
      if (state.status && state.activeTab === 'bot') {
        renderLiveEquityChart(state.status.recent_equity || []);
      }
    }
    requestAnimationFrame(resizeVisibleCharts);
  }, 60);
});

// Close modal on Escape key
document.addEventListener('keydown', (ev) => {
  if (ev.key === 'Escape') {
    closeAboutModal();
  }
});

// --- Navigation Tabs ---
function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll('.nav-tab').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.tab === tabName);
  });
  document.querySelectorAll('.tab-panel').forEach((panel) => {
    panel.classList.toggle('active', panel.id === `tab-${tabName}`);
  });

  if (tabName === 'trades') {
    loadTrades();
  } else if (tabName === 'settings') {
    loadSettings();
  } else if (tabName === 'backtest') {
    updateBacktestWeightsLabel();
    if (!state.backtestData) {
      runBacktestLab();
    }
  } else if (tabName === 'bot' && state.status) {
    renderLiveEquityChart(state.status.recent_equity || []);
  } else if (tabName === 'overview' && state.status) {
    renderChart2Pie(buildLivePieRows());
  }

  setTimeout(resizeVisibleCharts, 50);
}

function openAboutModal() {
  document.getElementById('about-modal')?.classList.add('open');
}

function closeAboutModal() {
  document.getElementById('about-modal')?.classList.remove('open');
}

// --- API Wrapper with Clean FastAPI Error Formatting ---
async function apiFetch(url, options = {}) {
  const resp = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!resp.ok) {
    let msg = `HTTP ${resp.status}`;
    try {
      const errData = await resp.json();
      if (Array.isArray(errData.detail) && errData.detail.length) {
        const first = errData.detail[0];
        const field = Array.isArray(first.loc) ? first.loc.slice(1).join('.') : '';
        msg = field ? `${field}: ${first.msg}` : first.msg;
      } else if (typeof errData.detail === 'string') {
        msg = errData.detail;
      }
    } catch (_) {
      const txt = await resp.text().catch(() => '');
      if (txt) msg = txt.slice(0, 120);
    }
    throw new Error(msg);
  }
  return resp.json();
}

// --- Live Prices Ticker ---
async function loadLivePrices() {
  try {
    const data = await apiFetch('/api/prices/live');
    const assets = data.assets || {};
    ['BTC', 'ETH', 'SOL'].forEach((sym) => {
      const info = assets[sym];
      if (!info) return;
      const pEl = document.getElementById(`tick-${sym.toLowerCase()}`);
      const cEl = document.getElementById(`chg-${sym.toLowerCase()}`);
      if (pEl) pEl.textContent = fmtUSD(info.price_usd, sym === 'BTC' ? 0 : 2);
      if (cEl) {
        const chg = Number(info.change_24h_pct || 0);
        cEl.textContent = fmtPct(chg);
        cEl.className = `ticker-chg num ${chg >= 0 ? 'up' : 'down'}`;
      }
    });
  } catch (_) {
    // Keep existing prices cleanly on transient network error
  }
}

function buildLivePieRows() {
  if (state.status && Array.isArray(state.status.positions) && state.status.positions.length) {
    return state.status.positions.map((pos) => ({
      asset: pos.asset,
      current_pct: pos.current_weight_pct,
      target_pct: pos.effective_target_pct,
      value_usd: pos.value_usd,
    }));
  }
  if (state.analytics) {
    return state.analytics.live_allocation_pie || state.analytics.allocation_pie || [];
  }
  return [];
}

// --- Overview Analytics & 5 ECharts ---
async function setOverviewRegime(regime) {
  state.overviewRegime = regime;
  document.querySelectorAll('#overview-regime-seg .seg-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.regime === regime);
  });
  await loadAnalytics();
}

async function loadAnalytics() {
  const reqId = ++_analyticsReqSeq;
  try {
    const data = await apiFetch(`/api/analytics?regime=${encodeURIComponent(state.overviewRegime)}`);
    if (reqId !== _analyticsReqSeq) return;
    state.analytics = data;
    renderOverviewKPIs(data);
    renderChart1Equity(data);
    renderChart2Pie(buildLivePieRows());
    renderChart3Donut(data);
    renderChart4Heatmap(data);
    renderChart5Bar(data);
  } catch (err) {
    if (reqId !== _analyticsReqSeq) return;
    showToast('โหลดข้อมูลไม่สำเร็จ', err.message, 'neg');
  }
}

function renderOverviewKPIs(data) {
  const p = data.summary.primary;
  const bh = data.summary.buy_and_hold;

  const btRet = document.getElementById('kpi-bt-return');
  if (btRet) {
    btRet.textContent = fmtPct(p.total_return_pct);
    btRet.style.color = p.total_return_pct >= 0 ? PALETTE.pos : PALETTE.neg;
  }
  const btFinal = document.getElementById('kpi-bt-final');
  if (btFinal) btFinal.textContent = fmtUSD(p.final_equity, 0);

  const bhRet = document.getElementById('kpi-bh-return');
  if (bhRet) bhRet.textContent = fmtPct(bh.total_return_pct);

  const alphaEl = document.getElementById('kpi-alpha');
  if (alphaEl) {
    alphaEl.textContent = fmtPct(p.rebalance_alpha_pct);
    alphaEl.style.color = p.rebalance_alpha_pct >= 0 ? PALETTE.pos : PALETTE.neg;
  }

  const ddEl = document.getElementById('kpi-max-dd');
  if (ddEl) {
    ddEl.textContent = `${Number(p.max_drawdown_pct).toFixed(2)}%`;
    ddEl.style.color = PALETTE.ink;
  }

  const ddSaved = document.getElementById('kpi-dd-saved');
  if (ddSaved) {
    const saved = Number(p.drawdown_saved_pct || 0);
    ddSaved.textContent = saved >= 0 ? `ลดลง +${saved.toFixed(1)}%` : `ต่าง ${saved.toFixed(1)}%`;
    ddSaved.className = `delta-tag num ${saved >= 0 ? 'pos' : 'neg'}`;
  }

  const sharpeEl = document.getElementById('kpi-sharpe');
  if (sharpeEl) sharpeEl.textContent = Number(p.sharpe_ratio).toFixed(2);

  const rebalEl = document.getElementById('kpi-rebal-count');
  if (rebalEl) rebalEl.textContent = String(p.total_rebalances);

  const feesEl = document.getElementById('kpi-fees-paid');
  if (feesEl) feesEl.textContent = fmtUSD(p.total_fees_paid, 2);
}

// CHART 1: Equity Curve + Drawdown Overlay + Buy/Sell Markers + Data Labels
function renderChart1Equity(data) {
  const chart = getOrInitChart('chart-equity');
  if (!chart) return;
  const ec = data.equity_curve;
  const mob = isNarrowViewport();
  const initCap = Number(data.initial_capital || 10000);
  const emaSummary = data.summary?.stupidbot_ema200 || {};
  const v2Summary = data.summary?.stupidbot_v2 || {};
  const bhSummary = data.summary?.buy_and_hold || {};
  const dcaSummary = data.summary?.dca || {};

  const buyPoints = (ec.buy_markers || []).map((m) => ({
    value: m.coord,
    name: `BUY ${m.symbol} (${fmtUSD(m.quote_amount, 0)})`,
    reason: m.reason,
  }));
  const sellPoints = (ec.sell_markers || []).map((m) => ({
    value: m.coord,
    name: `SELL ${m.symbol} (${fmtUSD(m.quote_amount, 0)})`,
    reason: m.reason,
  }));

  const makeEndLabel = (color, retPct, bold = false) => ({
    show: true,
    distance: 4,
    fontFamily: FONT_FAMILY,
    fontSize: mob ? 9 : 10,
    fontWeight: bold ? 700 : 600,
    color,
    backgroundColor: 'rgba(255, 255, 255, 0.90)',
    borderRadius: 3,
    padding: [1, 3],
    formatter: (p) => {
      const val = extractNumericValue(p.value);
      return mob
        ? `${fmtCompactUSD(val)}`
        : `${fmtCompactUSD(val)} (${fmtShortPct(retPct)})`;
    },
  });

  chart.setOption({
    animationDuration: 450,
    backgroundColor: 'transparent',
    textStyle: { fontFamily: FONT_FAMILY },
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: PALETTE.border,
      borderWidth: 1,
      textStyle: { color: PALETTE.ink, fontFamily: FONT_FAMILY, fontSize: 12 },
      axisPointer: { type: 'line', lineStyle: { color: '#CBD5E1', type: 'dashed' } },
      formatter: (params) => {
        if (!Array.isArray(params) || !params.length) return '';
        const head = `<div style="font-weight:600;margin-bottom:4px;color:#111827;">${escapeHtml(params[0].axisValue)}</div>`;
        const rows = params
          .filter((p) => p.seriesType !== 'scatter')
          .map((p) => {
            const isDD = p.seriesName === 'Drawdown %';
            const valStr = isDD ? `${Number(p.value).toFixed(2)}%` : fmtUSD(p.value, 2);
            return `<div style="display:flex;justify-content:space-between;gap:14px;font-variant-numeric:tabular-nums;"><span>${p.marker}${escapeHtml(p.seriesName)}</span><strong>${valStr}</strong></div>`;
          });
        const trades = params
          .filter((p) => p.seriesType === 'scatter' && p.data && p.data.name)
          .map((p) => `<div style="margin-top:3px;font-size:11px;color:#6B7280;">${escapeHtml(p.data.name)}</div>`);
        return head + rows.join('') + trades.join('');
      },
    },
    legend: {
      top: 0,
      left: 0,
      itemWidth: mob ? 10 : 12,
      itemHeight: mob ? 5 : 6,
      itemGap: mob ? 8 : 14,
      textStyle: { color: PALETTE.secondary, fontSize: mob ? 10 : 11.5, fontFamily: FONT_FAMILY },
      data: ['V2 + EMA200', 'StupidBot V2', 'Buy & Hold', 'DCA', 'Drawdown %'],
    },
    grid: [
      { left: mob ? 48 : 66, right: mob ? 60 : 116, top: mob ? 62 : 44, height: mob ? '48%' : '53%' },
      { left: mob ? 48 : 66, right: mob ? 60 : 116, top: mob ? '73%' : '73%', height: mob ? '18%' : '18%' },
    ],
    xAxis: [
      {
        type: 'category',
        data: ec.timestamps,
        boundaryGap: false,
        axisLine: { lineStyle: { color: PALETTE.border } },
        axisTick: { show: false },
        axisLabel: { show: false },
        gridIndex: 0,
      },
      {
        type: 'category',
        data: ec.timestamps,
        boundaryGap: false,
        axisLine: { lineStyle: { color: PALETTE.border } },
        axisTick: { show: false },
        axisLabel: {
          color: PALETTE.secondary,
          fontSize: mob ? 9.5 : 10.5,
          formatter: (v) => v.slice(5, 10),
        },
        gridIndex: 1,
      },
    ],
    yAxis: [
      {
        type: 'value',
        name: 'Equity ($)',
        nameLocation: 'end',
        nameGap: 8,
        nameTextStyle: { color: PALETTE.secondary, fontSize: mob ? 9.5 : 10.5, fontWeight: 600, fontFamily: FONT_FAMILY },
        scale: true,
        gridIndex: 0,
        splitLine: { lineStyle: { color: PALETTE.grid } },
        axisLabel: {
          color: PALETTE.secondary,
          fontSize: mob ? 9.5 : 10.5,
          formatter: (v) => (mob && Math.abs(v) >= 1000 ? '$' + (v / 1000).toFixed(0) + 'k' : '$' + Math.round(v).toLocaleString()),
        },
      },
      {
        type: 'value',
        name: 'DD (%)',
        nameLocation: 'end',
        nameGap: 6,
        nameTextStyle: { color: PALETTE.neg, fontSize: mob ? 9 : 10, fontWeight: 600, fontFamily: FONT_FAMILY },
        gridIndex: 1,
        max: 0,
        splitNumber: 2,
        splitLine: { lineStyle: { color: PALETTE.grid } },
        axisLabel: {
          color: PALETTE.neg,
          fontSize: mob ? 9 : 10,
          formatter: (v) => `${v}%`,
        },
      },
    ],
    series: [
      {
        name: 'V2 + EMA200',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: ec.stupidbot_ema200,
        smooth: 0.2,
        showSymbol: false,
        lineStyle: { width: 2.3, color: PALETTE.cobalt },
        itemStyle: { color: PALETTE.cobalt },
        endLabel: makeEndLabel(PALETTE.cobalt, emaSummary.total_return_pct ?? 0, true),
        labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        markPoint: {
          symbol: 'circle',
          symbolSize: 7,
          itemStyle: { color: PALETTE.cobalt, borderColor: '#FFFFFF', borderWidth: 1.5 },
          label: {
            show: true,
            position: 'top',
            distance: 5,
            fontFamily: FONT_FAMILY,
            fontSize: mob ? 9 : 10,
            fontWeight: 600,
            color: PALETTE.cobalt,
            backgroundColor: 'rgba(239, 246, 255, 0.94)',
            borderColor: '#BFDBFE',
            borderWidth: 1,
            borderRadius: 4,
            padding: [2, 5],
            formatter: (p) => `Peak ${fmtCompactUSD(extractNumericValue(p.value))}`,
          },
          data: [{ type: 'max', name: 'Peak' }],
        },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: '#94A3B8', type: 'dashed', width: 1 },
          label: {
            show: true,
            position: 'insideStartBottom',
            distance: 4,
            fontFamily: FONT_FAMILY,
            fontSize: mob ? 9 : 10,
            fontWeight: 500,
            color: PALETTE.secondary,
            backgroundColor: 'rgba(255,255,255,0.88)',
            padding: [1, 4],
            formatter: `Initial ${fmtCompactUSD(initCap)}`,
          },
          data: [{ yAxis: initCap }],
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(30, 64, 175, 0.10)' },
            { offset: 1, color: 'rgba(30, 64, 175, 0.00)' },
          ]),
        },
        z: 4,
      },
      {
        name: 'StupidBot V2',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: ec.stupidbot_v2,
        smooth: 0.2,
        showSymbol: false,
        lineStyle: { width: 1.8, color: PALETTE.teal },
        itemStyle: { color: PALETTE.teal },
        endLabel: makeEndLabel(PALETTE.teal, v2Summary.total_return_pct ?? 0, false),
        labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        z: 3,
      },
      {
        name: 'Buy & Hold',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: ec.buy_and_hold,
        smooth: 0.2,
        showSymbol: false,
        lineStyle: { width: 1.5, color: PALETTE.slate, type: 'dashed' },
        itemStyle: { color: PALETTE.slate },
        endLabel: makeEndLabel('#64748B', bhSummary.total_return_pct ?? 0, false),
        labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        z: 2,
      },
      {
        name: 'DCA',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: ec.dca,
        smooth: 0.2,
        showSymbol: false,
        lineStyle: { width: 1.4, color: PALETTE.bronze, type: 'dotted' },
        itemStyle: { color: PALETTE.bronze },
        endLabel: makeEndLabel(PALETTE.bronze, dcaSummary.total_return_pct ?? 0, false),
        labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        z: 2,
      },
      {
        name: 'BUY',
        type: 'scatter',
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbolSize: 6.5,
        itemStyle: { color: PALETTE.pos, borderColor: '#FFFFFF', borderWidth: 1.2 },
        data: buyPoints,
        z: 6,
      },
      {
        name: 'SELL',
        type: 'scatter',
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbolSize: 6.5,
        itemStyle: { color: PALETTE.neg, borderColor: '#FFFFFF', borderWidth: 1.2 },
        data: sellPoints,
        z: 6,
      },
      {
        name: 'Drawdown %',
        type: 'line',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: ec.drawdown_primary,
        smooth: 0.15,
        showSymbol: false,
        lineStyle: { width: 1.3, color: PALETTE.neg },
        itemStyle: { color: PALETTE.neg },
        areaStyle: { color: 'rgba(185, 28, 28, 0.09)' },
        endLabel: {
          show: true,
          distance: 4,
          fontFamily: FONT_FAMILY,
          fontSize: mob ? 9 : 10,
          fontWeight: 600,
          color: PALETTE.neg,
          formatter: (p) => `${extractNumericValue(p.value).toFixed(1)}%`,
        },
        markPoint: {
          symbol: 'circle',
          symbolSize: 6,
          itemStyle: { color: PALETTE.neg, borderColor: '#FFFFFF', borderWidth: 1.2 },
          label: {
            show: true,
            position: 'top',
            distance: 4,
            fontFamily: FONT_FAMILY,
            fontSize: mob ? 8.5 : 9.5,
            fontWeight: 600,
            color: PALETTE.neg,
            backgroundColor: 'rgba(254, 242, 242, 0.94)',
            borderColor: '#FECACA',
            borderWidth: 1,
            borderRadius: 3,
            padding: [1, 4],
            formatter: () => `Max ${Number(data.summary?.primary?.max_drawdown_pct ?? 0).toFixed(1)}%`,
          },
          data: [{ type: 'min', name: 'Max DD' }],
        },
      },
    ],
  }, true);
}

// CHART 2: Nested Allocation Pie (Outer: Current + USD, Inner: Target)
function renderChart2Pie(rows) {
  const chart = getOrInitChart('chart-pie');
  if (!chart || !rows || !rows.length) return;
  const mob = isNarrowViewport();

  const innerTarget = rows.map((r) => ({
    name: r.asset,
    value: r.target_pct,
    itemStyle: { color: ASSET_COLORS[r.asset] || PALETTE.cobalt, opacity: 0.52 },
  }));
  const outerCurrent = rows.map((r) => ({
    name: r.asset,
    value: r.current_pct,
    value_usd: r.value_usd,
    itemStyle: { color: ASSET_COLORS[r.asset] || PALETTE.cobalt },
  }));

  chart.setOption({
    animationDuration: 450,
    textStyle: { fontFamily: FONT_FAMILY },
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: PALETTE.border,
      textStyle: { color: PALETTE.ink, fontFamily: FONT_FAMILY, fontSize: 12 },
      formatter: (p) => {
        const usdPart = p.data && Number.isFinite(Number(p.data.value_usd))
          ? ` (${fmtUSD(p.data.value_usd, 2)})`
          : '';
        return `<strong>${escapeHtml(p.seriesName)}</strong><br/>${escapeHtml(p.name)}: <b>${Number(p.value).toFixed(1)}%</b>${usdPart}`;
      },
    },
    legend: {
      bottom: 2,
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      itemGap: mob ? 10 : 14,
      textStyle: { color: PALETTE.secondary, fontSize: 11.5, fontFamily: FONT_FAMILY },
    },
    series: [
      {
        name: 'เป้าหมาย',
        type: 'pie',
        radius: mob ? ['0%', '28%'] : ['0%', '34%'],
        center: ['50%', '44%'],
        label: {
          show: true,
          position: 'inner',
          fontSize: mob ? 8.5 : 9.5,
          fontWeight: 600,
          fontFamily: FONT_FAMILY,
          color: '#FFFFFF',
          formatter: (p) => (Number(p.value) >= 8 ? `${p.name}\n${Number(p.value).toFixed(0)}%` : ''),
        },
        labelLayout: { hideOverlap: true },
        itemStyle: { borderColor: '#FFFFFF', borderWidth: 1.5 },
        data: innerTarget,
      },
      {
        name: 'พอร์ตจริง',
        type: 'pie',
        radius: mob ? ['38%', '55%'] : ['44%', '64%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: '#FFFFFF', borderWidth: 2, borderRadius: 4 },
        label: {
          show: true,
          color: PALETTE.ink,
          fontSize: mob ? 10 : 11,
          fontWeight: 600,
          lineHeight: 14,
          fontFamily: FONT_FAMILY,
          formatter: (p) => {
            const pct = Number(p.value || 0).toFixed(1);
            const hasUsd = p.data && Number.isFinite(Number(p.data.value_usd));
            if (mob) return `${p.name} ${pct}%`;
            return hasUsd ? `${p.name} ${pct}%\n${fmtCompactUSD(p.data.value_usd)}` : `${p.name} ${pct}%`;
          },
        },
        labelLayout: { hideOverlap: true },
        labelLine: { length: mob ? 6 : 12, length2: mob ? 6 : 10, smooth: 0.15, lineStyle: { color: '#CBD5E1' } },
        data: outerCurrent,
      },
    ],
  }, true);
}

// CHART 3: Profit & Cost Attribution Donut (Category + Exact USD + % Labels)
function renderChart3Donut(data) {
  const chart = getOrInitChart('chart-donut');
  if (!chart) return;
  const items = (data.profit_attribution_donut || []).filter((it) => Number(it.value) > 0);
  const netProfit = Number(data.summary.primary.net_profit_usd || 0);
  const mob = isNarrowViewport();
  const shortNames = {
    'Market Trend': 'Trend',
    'Rebalance Alpha': 'Alpha',
    'EMA200 Shield': 'EMA200',
    'Fees & Slippage': 'Fees',
  };

  const badge = document.getElementById('donut-net-badge');
  if (badge) {
    badge.textContent = `Net ${netProfit >= 0 ? '+' : ''}${fmtUSD(netProfit, 0)}`;
    badge.className = `delta-tag num ${netProfit >= 0 ? 'pos' : 'neg'}`;
  }

  chart.setOption({
    animationDuration: 450,
    textStyle: { fontFamily: FONT_FAMILY },
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: PALETTE.border,
      textStyle: { color: PALETTE.ink, fontFamily: FONT_FAMILY, fontSize: 12 },
      formatter: (p) => {
        const signed = Number(p.data.signed_usd || 0);
        const signStr = signed >= 0 ? `+${fmtUSD(signed)}` : fmtUSD(signed);
        return `<strong>${escapeHtml(p.name)}</strong><br/>ผลกระทบสุทธิ: <b>${signStr}</b> (${p.percent}%)`;
      },
    },
    legend: {
      bottom: 2,
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      itemGap: mob ? 8 : 12,
      textStyle: { color: PALETTE.secondary, fontSize: mob ? 10 : 11, fontFamily: FONT_FAMILY },
    },
    title: {
      text: `${netProfit >= 0 ? '+' : ''}${fmtUSD(netProfit, 0)}`,
      subtext: 'Net Profit',
      left: 'center',
      top: mob ? '37%' : '36%',
      itemGap: 2,
      textStyle: {
        fontSize: mob ? 15 : 18,
        fontWeight: 700,
        color: netProfit >= 0 ? PALETTE.pos : PALETTE.neg,
        fontFamily: FONT_FAMILY,
      },
      subtextStyle: {
        fontSize: 11,
        color: PALETTE.secondary,
        fontFamily: FONT_FAMILY,
      },
    },
    series: [
      {
        name: 'Profit Attribution',
        type: 'pie',
        radius: mob ? ['40%', '56%'] : ['45%', '63%'],
        center: ['50%', '43%'],
        avoidLabelOverlap: true,
        itemStyle: { borderRadius: 4, borderColor: '#FFFFFF', borderWidth: 2 },
        label: {
          show: true,
          fontSize: mob ? 9.5 : 10.5,
          fontWeight: 600,
          lineHeight: 13.5,
          color: PALETTE.ink,
          fontFamily: FONT_FAMILY,
          formatter: (p) => {
            const signed = Number(p.data.signed_usd || 0);
            const signUsd = `${signed >= 0 ? '+' : ''}${fmtCompactUSD(signed)}`;
            const pct = Number(p.percent || 0).toFixed(0);
            const lbl = mob ? (shortNames[p.name] || p.name) : p.name;
            return `${lbl}\n${signUsd} (${pct}%)`;
          },
        },
        labelLayout: { hideOverlap: true },
        labelLine: { length: mob ? 6 : 10, length2: mob ? 6 : 8, smooth: 0.15, lineStyle: { color: '#CBD5E1' } },
        data: items.map((it) => ({
          name: it.name,
          value: it.value,
          signed_usd: it.signed_usd,
          itemStyle: { color: it.color },
        })),
      },
    ],
  }, true);
}

// CHART 4: 7x24 Volatility & Activity Heatmap (Direct Numeric Cell Labels + Auto Contrast Ink)
function renderChart4Heatmap(data) {
  const chart = getOrInitChart('chart-heatmap');
  if (!chart) return;
  const hm = data.heatmap_7x24;
  if (!hm) return;
  const mob = isNarrowViewport();
  const tablet = getViewportBucket() === 'tablet';

  const goldenBadge = document.getElementById('heatmap-golden-badge');
  if (goldenBadge && hm.golden_hour) {
    goldenBadge.textContent = `สูงสุด: ${hm.golden_hour.day_th} ${hm.golden_hour.hour_th} (${hm.golden_hour.score})`;
  }

  let peakH = -1;
  let peakD = -1;
  let maxScore = -1;
  (hm.data || []).forEach(([hIdx, dIdx, score]) => {
    if (score > maxScore) {
      maxScore = score;
      peakH = hIdx;
      peakD = dIdx;
    }
  });

  const styledCells = (hm.data || []).map(([hIdx, dIdx, score]) => {
    const val = Number(score || 0);
    const isPeak = hIdx === peakH && dIdx === peakD;
    const isPeakNeighborOnMob = mob && dIdx === peakD && Math.abs(hIdx - peakH) === 1;
    const isDarkCell = val >= 58;
    const showText = !mob || isPeak || (!isPeakNeighborOnMob && hIdx % 2 === 0);
    return {
      value: [hIdx, dIdx, val],
      label: {
        show: showText,
        color: isDarkCell ? '#FFFFFF' : '#111827',
        fontWeight: isPeak ? 800 : 600,
      },
    };
  });

  chart.setOption({
    animationDuration: 450,
    textStyle: { fontFamily: FONT_FAMILY },
    tooltip: {
      position: 'top',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: PALETTE.border,
      textStyle: { color: PALETTE.ink, fontFamily: FONT_FAMILY, fontSize: 12 },
      formatter: (p) => {
        const [hIdx, dIdx, score] = p.value;
        const thHour = (hIdx + 7) % 24;
        return `<strong>${escapeHtml(hm.days_th[dIdx])} (${escapeHtml(hm.days[dIdx])})</strong><br/>${String(hIdx).padStart(2, '0')}:00 UTC (${String(thHour).padStart(2, '0')}:00 ICT)<br/>คะแนนความผันผวน: <b>${score}/100</b>`;
      },
    },
    grid: { left: mob ? 38 : 48, right: mob ? 8 : 12, top: 22, bottom: 58 },
    xAxis: {
      type: 'category',
      name: 'ชั่วโมง (UTC)',
      nameLocation: 'middle',
      nameGap: 20,
      nameTextStyle: { color: PALETTE.secondary, fontSize: 10, fontWeight: 600, fontFamily: FONT_FAMILY },
      data: hm.hours.map((h) => h.slice(0, 2)),
      axisLine: { lineStyle: { color: PALETTE.border } },
      axisTick: { show: false },
      axisLabel: { color: PALETTE.secondary, fontSize: mob ? 8.5 : 10, interval: mob ? 3 : 1 },
    },
    yAxis: {
      type: 'category',
      name: 'วัน',
      nameLocation: 'end',
      nameGap: 6,
      nameTextStyle: { color: PALETTE.secondary, fontSize: 10, fontWeight: 600, fontFamily: FONT_FAMILY },
      data: hm.days,
      axisLine: { lineStyle: { color: PALETTE.border } },
      axisTick: { show: false },
      axisLabel: { color: PALETTE.ink, fontSize: mob ? 9.5 : 10.5, fontWeight: 500 },
    },
    visualMap: {
      min: 0,
      max: 100,
      calculable: false,
      orient: 'horizontal',
      left: 'center',
      bottom: 2,
      itemWidth: 10,
      itemHeight: mob ? 100 : 150,
      text: ['สูง (100)', 'ต่ำ (0)'],
      textStyle: { color: PALETTE.secondary, fontSize: 10, fontFamily: FONT_FAMILY },
      inRange: {
        color: ['#F8FAFC', '#E2E8F0', '#BFDBFE', '#60A5FA', '#1E40AF'],
      },
    },
    series: [
      {
        name: 'Activity Score',
        type: 'heatmap',
        data: styledCells,
        label: {
          show: true,
          fontFamily: FONT_FAMILY,
          fontSize: mob ? 7.5 : (tablet ? 8.5 : 9),
          formatter: (p) => String(Math.round(Number(p.value[2] || 0))),
        },
        labelLayout: { hideOverlap: true },
        itemStyle: { borderColor: '#FFFFFF', borderWidth: mob ? 1 : 1.5, borderRadius: 2 },
        emphasis: {
          itemStyle: { borderColor: PALETTE.ink, borderWidth: 1.2 },
        },
      },
    ],
  }, true);
}

// CHART 5: 3-Regime Strategy Benchmark Bar Chart (Direct % Value Labels)
function renderChart5Bar(data) {
  const chart = getOrInitChart('chart-bar');
  if (!chart) return;
  const rows = data.regime_benchmarks || [];
  const mob = isNarrowViewport();
  const shortLabels = { bull: 'Bull', sideways: 'Sideways', bear: 'Bear' };
  const allVals = rows.flatMap((r) => [
    r.buy_and_hold_pct,
    r.dca_pct,
    r.stupidbot_v2_pct,
    r.stupidbot_ema200_pct,
  ]);
  const yBounds = paddedBarBounds(allVals, 30);

  const barLabelStyle = {
    show: true,
    distance: 4,
    fontFamily: FONT_FAMILY,
    fontSize: mob ? 7.5 : 8.5,
    fontWeight: 600,
    backgroundColor: 'rgba(255, 255, 255, 0.90)',
    borderRadius: 2,
    padding: [1, 2],
    formatter: (p) => fmtShortPct(p.value),
  };

  chart.setOption({
    animationDuration: 450,
    textStyle: { fontFamily: FONT_FAMILY },
    tooltip: {
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow' },
      backgroundColor: '#FFFFFF',
      borderColor: PALETTE.border,
      textStyle: { color: PALETTE.ink, fontFamily: FONT_FAMILY, fontSize: 12 },
      valueFormatter: (v) => fmtPct(v),
    },
    legend: {
      top: 0,
      icon: 'roundRect',
      itemWidth: 9,
      itemHeight: 9,
      itemGap: mob ? 7 : 10,
      textStyle: { color: PALETTE.secondary, fontSize: mob ? 10 : 11, fontFamily: FONT_FAMILY },
    },
    grid: { left: mob ? 42 : 48, right: 12, top: mob ? 56 : 46, bottom: 26 },
    xAxis: {
      type: 'category',
      data: rows.map((r) => shortLabels[r.regime] || r.label),
      axisLine: { lineStyle: { color: PALETTE.border } },
      axisTick: { show: false },
      axisLabel: { color: PALETTE.ink, fontSize: 11, fontWeight: 600, interval: 0 },
    },
    yAxis: {
      type: 'value',
      name: 'Return (%)',
      nameLocation: 'end',
      nameGap: 8,
      nameTextStyle: { color: PALETTE.secondary, fontSize: 10, fontWeight: 600, fontFamily: FONT_FAMILY },
      min: yBounds.min,
      max: yBounds.max,
      interval: yBounds.interval,
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: {
        color: PALETTE.secondary,
        fontSize: 10,
        formatter: (v) => `${v}%`,
      },
    },
    series: [
      {
        name: 'Buy & Hold',
        type: 'bar',
        barGap: '34%',
        barCategoryGap: '28%',
        barMaxWidth: mob ? 9 : 13,
        itemStyle: { color: '#CBD5E1', borderRadius: [3, 3, 0, 0] },
        label: barLabelStyle,
        labelLayout: { moveOverlap: 'shiftY' },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: '#CBD5E1', width: 1 },
          label: { show: false },
          data: [{ yAxis: 0 }],
        },
        data: barDataWithLabels(rows.map((r) => r.buy_and_hold_pct), '#475569'),
      },
      {
        name: 'DCA',
        type: 'bar',
        barMaxWidth: mob ? 9 : 13,
        itemStyle: { color: PALETTE.bronze, borderRadius: [3, 3, 0, 0] },
        label: barLabelStyle,
        labelLayout: { moveOverlap: 'shiftY' },
        data: barDataWithLabels(rows.map((r) => r.dca_pct), PALETTE.bronze),
      },
      {
        name: 'V2',
        type: 'bar',
        barMaxWidth: mob ? 9 : 13,
        itemStyle: { color: PALETTE.teal, borderRadius: [3, 3, 0, 0] },
        label: barLabelStyle,
        labelLayout: { moveOverlap: 'shiftY' },
        data: barDataWithLabels(rows.map((r) => r.stupidbot_v2_pct), PALETTE.teal),
      },
      {
        name: 'V2 + EMA200',
        type: 'bar',
        barMaxWidth: mob ? 9 : 13,
        itemStyle: { color: PALETTE.cobalt, borderRadius: [3, 3, 0, 0] },
        label: barLabelStyle,
        labelLayout: { moveOverlap: 'shiftY' },
        data: barDataWithLabels(rows.map((r) => r.stupidbot_ema200_pct), PALETTE.cobalt),
      },
    ],
  }, true);
}

// --- Live Status Rendering ---
function applyStatus(status) {
  if (!status || !status.portfolio) return;
  state.status = status;
  state.speedMultiplier = status.speed_multiplier || 10;

  // Header status chip
  const chip = document.getElementById('header-status-chip');
  const chipTxt = document.getElementById('header-status-text');
  const modeMap = {
    paper: 'Paper',
    bitkub_dry_run: 'Bitkub Dry-Run',
    binance_dry_run: 'Binance Dry-Run',
  };
  const modeLabel = modeMap[status.exchange_mode] || 'Paper';
  if (chip && chipTxt) {
    chip.className = `status-chip ${status.is_running ? '' : 'paused'}`;
    chipTxt.textContent = status.is_running
      ? `${modeLabel} · ${status.speed_multiplier}x`
      : `${modeLabel} · Paused`;
  }

  // Toggle Start / Stop buttons
  const btnStart = document.getElementById('btn-start-bot');
  const btnStop = document.getElementById('btn-stop-bot');
  if (btnStart && btnStop) {
    btnStart.style.display = status.is_running ? 'none' : 'inline-flex';
    btnStop.style.display = status.is_running ? 'inline-flex' : 'none';
  }
  document.querySelectorAll('#speed-seg .seg-btn').forEach((b) => {
    b.classList.toggle('active', Number(b.dataset.speed) === Number(status.speed_multiplier));
  });

  // Overview KPI 1 & KPI 6
  const pf = status.portfolio;
  const ema = status.ema200_status;
  const kpiLiveEq = document.getElementById('kpi-live-equity');
  if (kpiLiveEq) kpiLiveEq.textContent = fmtUSD(pf.equity_usd);

  const kpiLiveRet = document.getElementById('kpi-live-return');
  if (kpiLiveRet) {
    kpiLiveRet.textContent = fmtPct(pf.total_return_pct);
    kpiLiveRet.className = `delta-tag num ${pf.total_return_pct >= 0 ? 'pos' : 'neg'}`;
  }
  const kpiDrift = document.getElementById('kpi-live-drift');
  if (kpiDrift) kpiDrift.textContent = `Drift ${pf.max_drift_pct.toFixed(1)}%`;

  const kpiEma = document.getElementById('kpi-ema-status');
  if (kpiEma) {
    kpiEma.textContent = ema.defensive_mode ? 'ป้องกัน (USDT)' : (ema.enabled ? 'ปกติ (Bull)' : 'ปิดใช้งาน');
    kpiEma.style.color = ema.defensive_mode ? PALETTE.warn : (ema.enabled ? PALETTE.pos : PALETTE.secondary);
  }

  const pieBadge = document.getElementById('pie-shield-badge');
  if (pieBadge) {
    pieBadge.textContent = ema.defensive_mode ? 'EMA200 ป้องกัน' : 'สัดส่วนปกติ';
    pieBadge.className = `tag ${ema.defensive_mode ? 'tag-warn' : ''}`;
  }

  // Keep Overview Allocation Pie live on every status update
  if (state.activeTab === 'overview') {
    renderChart2Pie(buildLivePieRows());
  }

  // Seed ticker immediately from status prices if live feed hasn't arrived yet (zero "--" flash)
  if (Array.isArray(status.positions)) {
    status.positions.forEach((pos) => {
      if (!['BTC', 'ETH', 'SOL'].includes(pos.asset)) return;
      const pEl = document.getElementById(`tick-${pos.asset.toLowerCase()}`);
      const cEl = document.getElementById(`chg-${pos.asset.toLowerCase()}`);
      if (pEl && pEl.textContent === '--') {
        pEl.textContent = fmtUSD(pos.price, pos.asset === 'BTC' ? 0 : 2);
      }
      if (cEl && cEl.textContent === '--') {
        const chg = Number(pos.change_24h_pct || 0);
        cEl.textContent = fmtPct(chg);
        cEl.className = `ticker-chg num ${chg >= 0 ? 'up' : 'down'}`;
      }
    });
  }

  // Tab 2 Studio details
  const regBadge = document.getElementById('bot-regime-badge');
  if (regBadge) regBadge.textContent = String(status.regime || 'live').toUpperCase();

  const simTime = document.getElementById('live-sim-time');
  if (simTime) simTime.textContent = fmtShortTime(status.sim_timestamp);

  const emaInfo = document.getElementById('live-ema-info');
  if (emaInfo) {
    emaInfo.textContent = `BTC ${fmtUSD(ema.btc_price, 0)} / EMA200 ${fmtUSD(ema.btc_ema200, 0)} (${fmtPct(ema.distance_pct)})`;
  }

  const driftPill = document.getElementById('live-drift-pill');
  if (driftPill) {
    driftPill.textContent = `Drift ${pf.max_drift_pct.toFixed(1)}% / ${pf.rebalance_threshold_pct.toFixed(1)}%`;
    driftPill.className = `tag num ${pf.max_drift_pct >= pf.rebalance_threshold_pct ? 'tag-warn' : ''}`;
  }

  const eqPill = document.getElementById('live-eq-pill');
  if (eqPill) {
    eqPill.textContent = `${fmtUSD(pf.equity_usd)} (${fmtPct(pf.total_return_pct)})`;
    eqPill.className = `delta-tag num ${pf.total_return_pct >= 0 ? 'pos' : 'neg'}`;
  }

  const tcEl = document.getElementById('live-trade-count');
  if (tcEl) tcEl.textContent = `${pf.total_rebalances} รอบ`;

  renderPositionsTable(status.positions || []);
  renderActivityFeed(status.activities || []);

  if (state.activeTab === 'bot') {
    renderLiveEquityChart(status.recent_equity || []);
  }
}

function syncConfigInputs(cfg) {
  if (!cfg) return;
  const alloc = cfg.target_allocations || { BTC: 40, ETH: 25, SOL: 15, USDT: 20 };
  state.allocations = {
    BTC: Math.round(Number(alloc.BTC || 0)),
    ETH: Math.round(Number(alloc.ETH || 0)),
    SOL: Math.round(Number(alloc.SOL || 0)),
    USDT: Math.round(Number(alloc.USDT || 0)),
  };
  updateAllocSliderDOM();

  const slTh = document.getElementById('sl-threshold');
  if (slTh) {
    slTh.value = cfg.rebalance_threshold_pct;
    document.getElementById('val-threshold').textContent = Number(cfg.rebalance_threshold_pct).toFixed(1) + '%';
  }
  const inFee = document.getElementById('in-fee');
  if (inFee) inFee.value = cfg.trading_fee_pct;
  const inSlip = document.getElementById('in-slippage');
  if (inSlip) inSlip.value = cfg.slippage_pct;

  const tgEma = document.getElementById('tg-ema200');
  if (tgEma) tgEma.checked = Boolean(cfg.ema200_filter_enabled);
  const tgTs = document.getElementById('tg-trailing');
  if (tgTs) tgTs.checked = Boolean(cfg.trailing_stop_enabled);
  const tgTp = document.getElementById('tg-partial-tp');
  if (tgTp) tgTp.checked = Boolean(cfg.partial_tp_enabled);

  const defSpan = document.getElementById('val-def-usdt');
  if (defSpan) defSpan.textContent = `${Number(cfg.defensive_usdt_pct ?? 65).toFixed(0)}%`;
  const tsSpan = document.getElementById('lbl-ts-pct');
  if (tsSpan) tsSpan.textContent = `${Number(cfg.trailing_stop_pct ?? 8).toFixed(1)}%`;
  const tpSpan = document.getElementById('lbl-tp-pct');
  if (tpSpan) tpSpan.textContent = `+${Number(cfg.partial_tp_pct ?? 15).toFixed(1)}%`;

  // Mirror saved config into Backtest Lab defaults on first load
  const btCap = document.getElementById('bt-capital');
  if (btCap && Number.isFinite(Number(cfg.initial_capital))) btCap.value = cfg.initial_capital;
  const btTh = document.getElementById('bt-threshold');
  if (btTh) btTh.value = cfg.rebalance_threshold_pct;
  const btFee = document.getElementById('bt-fee');
  if (btFee) btFee.value = cfg.trading_fee_pct;
  const btEma = document.getElementById('bt-ema200');
  if (btEma) btEma.checked = Boolean(cfg.ema200_filter_enabled);
  const btTs = document.getElementById('bt-ts');
  if (btTs) btTs.checked = Boolean(cfg.trailing_stop_enabled);
  const btTp = document.getElementById('bt-tp');
  if (btTp) btTp.checked = Boolean(cfg.partial_tp_enabled);
  updateBacktestWeightsLabel();
}

function updateBacktestWeightsLabel() {
  const el = document.getElementById('bt-weights-label');
  if (!el) return;
  const a = state.allocations;
  el.textContent = `BTC ${a.BTC}% · ETH ${a.ETH}% · SOL ${a.SOL}% · USDT ${a.USDT}%`;
}

function updateAllocSliderDOM() {
  ['BTC', 'ETH', 'SOL', 'USDT'].forEach((a) => {
    const sl = document.getElementById(`sl-${a.toLowerCase()}`);
    const val = document.getElementById(`val-${a.toLowerCase()}`);
    if (sl) sl.value = state.allocations[a];
    if (val) val.textContent = `${state.allocations[a]}%`;
  });
  const total = state.allocations.BTC + state.allocations.ETH + state.allocations.SOL + state.allocations.USDT;
  const pill = document.getElementById('alloc-total-pill');
  if (pill) {
    pill.textContent = `รวม ${total}%`;
    pill.className = `tag num ${total === 100 ? '' : 'tag-warn'}`;
  }
  updateBacktestWeightsLabel();
}

function onAllocSlider(changedAsset, rawValue) {
  const newVal = clamp(Math.round(Number(rawValue)), 0, 100);
  state.allocations[changedAsset] = newVal;
  const others = ['BTC', 'ETH', 'SOL', 'USDT'].filter((a) => a !== changedAsset);
  const remaining = 100 - newVal;
  const currentOtherSum = others.reduce((acc, a) => acc + state.allocations[a], 0);

  if (remaining <= 0) {
    others.forEach((a) => {
      state.allocations[a] = 0;
    });
  } else if (currentOtherSum <= 0) {
    const share = Math.floor(remaining / others.length);
    const rem = remaining - share * others.length;
    others.forEach((a, idx) => {
      state.allocations[a] = share + (idx < rem ? 1 : 0);
    });
  } else {
    const exact = others.map((a) => {
      const val = (state.allocations[a] / currentOtherSum) * remaining;
      const fl = Math.floor(val);
      return { asset: a, floor: fl, frac: val - fl };
    });
    let leftover = remaining - exact.reduce((acc, item) => acc + item.floor, 0);
    exact.sort((a, b) => b.frac - a.frac);
    exact.forEach((item, idx) => {
      state.allocations[item.asset] = item.floor + (idx < leftover ? 1 : 0);
    });
  }
  updateAllocSliderDOM();
}

function applyPreset(btc, eth, sol, usdt) {
  state.allocations = { BTC: btc, ETH: eth, SOL: sol, USDT: usdt };
  updateAllocSliderDOM();
}

function renderPositionsTable(positions) {
  const tbody = document.getElementById('positions-tbody');
  if (!tbody) return;
  const thresholdPct = Number(state.status?.portfolio?.rebalance_threshold_pct ?? 3.0);
  tbody.innerHTML = positions
    .map((p) => {
      const driftWarn = Math.abs(p.drift_pct) >= thresholdPct;
      const driftSign = p.drift_pct > 0 ? '+' : '';
      const chgColor = p.asset === 'USDT' ? PALETTE.secondary : (p.change_24h_pct >= 0 ? PALETTE.pos : PALETTE.neg);
      return `
        <tr>
          <td>
            <strong>${escapeHtml(p.asset)}</strong>
            <span class="num" style="font-size:11px; color:${chgColor}; margin-left:5px;">
              ${p.asset === 'USDT' ? 'Stable' : fmtPct(p.change_24h_pct)}
            </span>
          </td>
          <td class="num-right num">${Number(p.balance).toFixed(p.asset === 'USDT' ? 2 : 5)}</td>
          <td class="num-right num">${fmtUSD(p.price, p.price >= 100 ? 2 : 3)}</td>
          <td class="num-right num" style="font-weight:600;">${fmtUSD(p.value_usd)}</td>
          <td class="num-right num">${p.current_weight_pct.toFixed(1)}% / <span class="muted">${p.effective_target_pct.toFixed(1)}%</span></td>
          <td class="num-right"><span class="tag num ${driftWarn ? 'tag-warn' : ''}">${driftSign}${p.drift_pct.toFixed(2)}%</span></td>
        </tr>`;
    })
    .join('');
}

function renderActivityFeed(activities) {
  const list = document.getElementById('activity-feed');
  if (!list) return;
  if (!activities.length) {
    list.innerHTML = '<div style="padding:12px; color:var(--ink-secondary); font-size:12px;">ยังไม่มีกิจกรรม — กด "เริ่มบอท" เพื่อดูการรีบาลานซ์</div>';
    return;
  }
  list.innerHTML = activities
    .map(
      (a) => `
      <div class="activity-item">
        <span class="activity-dot ${escapeHtml(a.level || 'info')}"></span>
        <div class="activity-content">
          <div class="activity-title">${escapeHtml(a.title)}</div>
          <div class="activity-detail">${escapeHtml(a.detail)}</div>
        </div>
        <span class="activity-time num">${fmtShortTime(a.timestamp).slice(11, 16)}</span>
      </div>`
    )
    .join('');
}

function renderLiveEquityChart(points) {
  const chart = getOrInitChart('chart-live-equity');
  if (!chart) return;
  const mob = isNarrowViewport();
  const xs = points.map((p) => fmtShortTime(p.timestamp).slice(5, 16));
  const eqs = points.map((p) => p.equity);
  const bhs = points.map((p) => p.bh_equity);
  const initCap = Number(state.status?.portfolio?.initial_capital_usd || 10000);
  const lastEq = eqs.length ? Number(eqs[eqs.length - 1]) : initCap;
  const lastBh = bhs.length ? Number(bhs[bhs.length - 1]) : initCap;
  const eqRet = initCap > 0 ? ((lastEq / initCap) - 1) * 100 : 0;
  const bhRet = initCap > 0 ? ((lastBh / initCap) - 1) * 100 : 0;
  const allLive = [...eqs, ...bhs, initCap].filter((v) => Number.isFinite(v));
  const liveSpan = Math.max(100, Math.max(...allLive) - Math.min(...allLive));
  const closeEnds = Math.abs(lastEq - lastBh) < liveSpan * 0.14;
  const eqHigher = lastEq >= lastBh;
  const maxIdx = eqs.length ? eqs.indexOf(Math.max(...eqs)) : 0;
  const maxNearRight = eqs.length > 3 && maxIdx >= eqs.length * 0.72;

  chart.setOption({
    animationDuration: 300,
    textStyle: { fontFamily: FONT_FAMILY },
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: PALETTE.border,
      textStyle: { color: PALETTE.ink, fontSize: 12, fontFamily: FONT_FAMILY },
      valueFormatter: (v) => fmtUSD(v, 2),
    },
    legend: {
      top: 0,
      left: 0,
      itemWidth: 12,
      itemHeight: 6,
      textStyle: { color: PALETTE.secondary, fontSize: 11, fontFamily: FONT_FAMILY },
      data: ['Live Paper', 'Buy & Hold'],
    },
    grid: { left: mob ? 48 : 64, right: mob ? 62 : 114, top: 44, bottom: 24 },
    xAxis: {
      type: 'category',
      data: xs,
      boundaryGap: false,
      axisLine: { lineStyle: { color: PALETTE.border } },
      axisTick: { show: false },
      axisLabel: { color: PALETTE.secondary, fontSize: 10 },
    },
    yAxis: {
      type: 'value',
      name: 'Equity ($)',
      nameLocation: 'end',
      nameGap: 8,
      nameTextStyle: { color: PALETTE.secondary, fontSize: 10, fontWeight: 600, fontFamily: FONT_FAMILY },
      scale: true,
      max: (v) => Math.ceil(v.max + Math.max(50, (v.max - v.min) * 0.14)),
      min: (v) => Math.floor(v.min - Math.max(50, (v.max - v.min) * 0.12)),
      splitLine: { lineStyle: { color: PALETTE.grid } },
      axisLabel: {
        color: PALETTE.secondary,
        fontSize: 10,
        formatter: (v) => (mob && Math.abs(v) >= 1000 ? '$' + (v / 1000).toFixed(1) + 'k' : '$' + Math.round(v).toLocaleString()),
      },
    },
    series: [
      {
        name: 'Live Paper',
        type: 'line',
        data: eqs,
        smooth: 0.2,
        showSymbol: false,
        lineStyle: { width: 2.2, color: PALETTE.cobalt },
        itemStyle: { color: PALETTE.cobalt },
        endLabel: {
          show: true,
          distance: 5,
          offset: closeEnds ? [0, eqHigher ? -8 : 8] : [0, 0],
          fontFamily: FONT_FAMILY,
          fontSize: mob ? 9 : 10,
          fontWeight: 700,
          color: PALETTE.cobalt,
          backgroundColor: 'rgba(255,255,255,0.94)',
          padding: [1, 3],
          formatter: () => (mob ? fmtCompactUSD(lastEq) : `${fmtCompactUSD(lastEq)} (${fmtShortPct(eqRet)})`),
        },
        labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        markPoint: eqs.length > 2 ? {
          symbol: 'circle',
          symbolSize: 6.5,
          itemStyle: { color: PALETTE.cobalt, borderColor: '#FFFFFF', borderWidth: 1.4 },
          label: {
            show: true,
            position: maxNearRight ? 'left' : 'top',
            distance: maxNearRight ? 8 : 5,
            fontFamily: FONT_FAMILY,
            fontSize: 9,
            fontWeight: 600,
            color: PALETTE.cobalt,
            backgroundColor: 'rgba(239, 246, 255, 0.96)',
            borderColor: '#BFDBFE',
            borderWidth: 1,
            borderRadius: 3,
            padding: [1, 4],
            formatter: (p) => `${p.name} ${fmtCompactUSD(extractNumericValue(p.value))}`,
          },
          data: [
            { type: 'max', name: 'High' },
            { type: 'min', name: 'Low', label: { position: 'bottom', distance: 5, color: PALETTE.secondary, backgroundColor: 'rgba(249,250,251,0.96)', borderColor: PALETTE.border } },
          ],
        } : undefined,
        markLine: {
          silent: true,
          symbol: 'none',
          z: 10,
          lineStyle: { color: '#94A3B8', type: 'dashed', width: 1 },
          label: {
            show: true,
            position: 'insideStartTop',
            distance: 5,
            fontFamily: FONT_FAMILY,
            fontSize: 9.5,
            fontWeight: 500,
            color: PALETTE.ink,
            backgroundColor: 'rgba(255, 255, 255, 0.94)',
            borderColor: '#E5E7EB',
            borderWidth: 1,
            borderRadius: 3,
            padding: [1, 4],
            formatter: `Init ${fmtCompactUSD(initCap)}`,
          },
          data: [{ yAxis: initCap }],
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(30, 64, 175, 0.10)' },
            { offset: 1, color: 'rgba(30, 64, 175, 0.00)' },
          ]),
        },
      },
      {
        name: 'Buy & Hold',
        type: 'line',
        data: bhs,
        smooth: 0.2,
        showSymbol: false,
        lineStyle: { width: 1.5, color: PALETTE.slate, type: 'dashed' },
        itemStyle: { color: PALETTE.slate },
        endLabel: {
          show: true,
          distance: 5,
          offset: closeEnds ? [0, eqHigher ? 8 : -8] : [0, 0],
          fontFamily: FONT_FAMILY,
          fontSize: mob ? 9 : 10,
          fontWeight: 600,
          color: '#64748B',
          backgroundColor: 'rgba(255,255,255,0.94)',
          padding: [1, 3],
          formatter: () => (mob ? fmtCompactUSD(lastBh) : `${fmtCompactUSD(lastBh)} (${fmtShortPct(bhRet)})`),
        },
        labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
      },
    ],
  }, true);
}

// --- Bot Controls ---
async function setSpeed(mult) {
  state.speedMultiplier = mult;
  document.querySelectorAll('#speed-seg .seg-btn').forEach((b) => {
    b.classList.toggle('active', Number(b.dataset.speed) === mult);
  });
  try {
    const res = await apiFetch('/api/bot/speed', {
      method: 'POST',
      body: JSON.stringify({ speed_multiplier: mult }),
    });
    if (res.status) applyStatus(res.status);
  } catch (err) {
    showToast('เปลี่ยนความเร็วไม่สำเร็จ', err.message, 'neg');
  }
}

async function startBot() {
  try {
    const res = await apiFetch('/api/bot/start', {
      method: 'POST',
      body: JSON.stringify({ speed_multiplier: state.speedMultiplier }),
    });
    applyStatus(res.status);
    showToast('เริ่มบอทแล้ว', `Paper Mode (${state.speedMultiplier}x)`, 'pos');
  } catch (err) {
    showToast('เริ่มบอทไม่สำเร็จ', err.message, 'neg');
  }
}

async function stopBot() {
  try {
    const res = await apiFetch('/api/bot/stop', { method: 'POST' });
    applyStatus(res.status);
    showToast('หยุดบอทชั่วคราว', 'บันทึกสถานะลง SQLite แล้ว', 'neutral');
  } catch (err) {
    showToast('หยุดบอทไม่สำเร็จ', err.message, 'neg');
  }
}

async function stepBot(steps = 12) {
  try {
    const res = await apiFetch('/api/bot/tick', {
      method: 'POST',
      body: JSON.stringify({ steps }),
    });
    applyStatus(res.status);
    const nTrades = (res.new_trades || []).length;
    showToast(
      `ข้าม +${steps} ชม.`,
      nTrades > 0 ? `รีบาลานซ์ ${nTrades} คำสั่ง` : 'พอร์ตยังอยู่ในระยะสมดุล',
      nTrades > 0 ? 'pos' : 'neutral'
    );
  } catch (err) {
    showToast('ข้ามเวลาไม่สำเร็จ', err.message, 'neg');
  }
}

async function resetBot() {
  try {
    const res = await apiFetch('/api/bot/reset', {
      method: 'POST',
      body: JSON.stringify({}),
    });
    applyStatus(res.status);
    showToast('รีเซ็ตพอร์ตแล้ว', 'เริ่มต้นใหม่ที่ทุนตั้งต้น', 'neutral');
  } catch (err) {
    showToast('รีเซ็ตไม่สำเร็จ', err.message, 'neg');
  }
}

async function saveBotConfig() {
  try {
    const curCfg = state.status?.config || {};
    const feeVal = clamp(parseNumOrDefault(document.getElementById('in-fee').value, 0.1), 0, 2);
    const slipVal = clamp(parseNumOrDefault(document.getElementById('in-slippage').value, 0.05), 0, 2);
    const thVal = clamp(parseNumOrDefault(document.getElementById('sl-threshold').value, 3.0), 0.5, 25);

    document.getElementById('in-fee').value = feeVal;
    document.getElementById('in-slippage').value = slipVal;

    const payload = {
      initial_capital: curCfg.initial_capital ?? 10000,
      target_allocations: { ...state.allocations },
      rebalance_threshold_pct: thVal,
      check_interval_hours: curCfg.check_interval_hours ?? 1,
      trading_fee_pct: feeVal,
      slippage_pct: slipVal,
      min_trade_usd: curCfg.min_trade_usd ?? 15.0,
      ema200_filter_enabled: document.getElementById('tg-ema200').checked,
      defensive_usdt_pct: curCfg.defensive_usdt_pct ?? 65.0,
      trailing_stop_enabled: document.getElementById('tg-trailing').checked,
      trailing_stop_pct: curCfg.trailing_stop_pct ?? 8.0,
      partial_tp_enabled: document.getElementById('tg-partial-tp').checked,
      partial_tp_pct: curCfg.partial_tp_pct ?? 15.0,
    };
    const res = await apiFetch('/api/config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
    applyStatus(res.status);
    loadAnalytics();
    showToast('บันทึกกลยุทธ์แล้ว', 'อัปเดตสัดส่วนและเงื่อนไขเรียบร้อย', 'pos');
  } catch (err) {
    showToast('บันทึกไม่สำเร็จ', err.message, 'neg');
  }
}

// --- Tab 3: Backtest Lab ---
async function runBacktestLab() {
  const btn = document.getElementById('btn-run-bt');
  if (btn) {
    btn.disabled = true;
    btn.textContent = 'กำลังคำนวณ...';
  }
  try {
    const curCfg = state.status?.config || {};
    const capVal = clamp(parseNumOrDefault(document.getElementById('bt-capital').value, 10000), 100, 10000000);
    const thVal = clamp(parseNumOrDefault(document.getElementById('bt-threshold').value, 3.0), 0.5, 25);
    const feeVal = clamp(parseNumOrDefault(document.getElementById('bt-fee').value, 0.1), 0, 2);

    document.getElementById('bt-capital').value = capVal;
    document.getElementById('bt-threshold').value = thVal;
    document.getElementById('bt-fee').value = feeVal;

    const payload = {
      regime: document.getElementById('bt-regime').value,
      initial_capital: capVal,
      target_allocations: { ...state.allocations },
      rebalance_threshold_pct: thVal,
      check_interval_hours: curCfg.check_interval_hours ?? 1,
      trading_fee_pct: feeVal,
      slippage_pct: curCfg.slippage_pct ?? 0.05,
      ema200_filter_enabled: document.getElementById('bt-ema200').checked,
      defensive_usdt_pct: curCfg.defensive_usdt_pct ?? 65.0,
      trailing_stop_enabled: document.getElementById('bt-ts').checked,
      trailing_stop_pct: curCfg.trailing_stop_pct ?? 8.0,
      partial_tp_enabled: document.getElementById('bt-tp').checked,
      partial_tp_pct: curCfg.partial_tp_pct ?? 15.0,
    };

    const data = await apiFetch('/api/backtest', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    state.backtestData = data;

    const srcBadge = document.getElementById('bt-source-badge');
    if (srcBadge) {
      const srcLabel = data.data_source === 'binance_live_500h_klines' ? 'Binance Live' : 'Dataset 180D';
      srcBadge.textContent = `${srcLabel} · ${data.days} วัน (${data.total_bars} แท่ง)`;
    }

    renderBacktestCompareCards(data);
    renderBacktestCharts(data);
    showToast('Backtest สำเร็จ', `${data.total_bars} แท่งเทียน`, 'pos');
  } catch (err) {
    showToast('รัน Backtest ไม่สำเร็จ', err.message, 'neg');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = 'รัน Backtest';
    }
  }
}

function renderBacktestCompareCards(data) {
  const grid = document.getElementById('bt-compare-grid');
  if (!grid) return;
  const s = data.summary;
  const items = [
    { key: 'buy_and_hold', title: 'Buy & Hold', tag: 'ถือเฉยๆ', m: s.buy_and_hold },
    { key: 'dca', title: 'Periodic DCA', tag: 'รายสัปดาห์', m: s.dca },
    { key: 'stupidbot_v2', title: 'StupidBot V2', tag: 'Rebalance', m: s.stupidbot_v2 },
    { key: 'stupidbot_ema200', title: 'V2 + EMA200', tag: 'EMA200', m: s.stupidbot_ema200 },
  ];

  // Single winner by Sharpe ratio, tie-broken by total return (no winner badge if all flat at 0)
  const ranked = [...items].sort((a, b) => {
    const dSharpe = Number(b.m.sharpe_ratio || 0) - Number(a.m.sharpe_ratio || 0);
    if (Math.abs(dSharpe) > 1e-6) return dSharpe;
    return Number(b.m.total_return_pct || 0) - Number(a.m.total_return_pct || 0);
  });
  const topKey =
    Number(ranked[0].m.sharpe_ratio || 0) !== Number(ranked[ranked.length - 1].m.sharpe_ratio || 0) ||
    Number(ranked[0].m.total_return_pct || 0) !== Number(ranked[ranked.length - 1].m.total_return_pct || 0)
      ? ranked[0].key
      : null;

  grid.innerHTML = items
    .map((it) => {
      const isWinner = it.key === topKey;
      const retColor = it.m.total_return_pct >= 0 ? PALETTE.pos : PALETTE.neg;
      return `
        <div class="compare-card ${isWinner ? 'winner' : ''}">
          <h3>
            <span>${escapeHtml(it.title)}</span>
            <span class="tag ${isWinner ? 'tag-accent' : ''}">${isWinner ? 'Best Sharpe' : escapeHtml(it.tag)}</span>
          </h3>
          <div class="compare-stat-row"><span>มูลค่าสุดท้าย</span><strong class="num">${fmtUSD(it.m.final_equity)}</strong></div>
          <div class="compare-stat-row"><span>ผลตอบแทนรวม</span><strong class="num" style="color:${retColor};">${fmtPct(it.m.total_return_pct)}</strong></div>
          <div class="compare-stat-row"><span>Max Drawdown</span><strong class="num" style="color:${PALETTE.neg};">${Number(it.m.max_drawdown_pct).toFixed(2)}%</strong></div>
          <div class="compare-stat-row"><span>Sharpe Ratio</span><strong class="num">${Number(it.m.sharpe_ratio).toFixed(2)}</strong></div>
          <div class="compare-stat-row"><span>รีบาลานซ์ / ค่าฟี</span><span class="num">${it.m.total_rebalances ?? 0} / ${fmtUSD(it.m.total_fees_paid ?? 0, 2)}</span></div>
        </div>`;
    })
    .join('');
}

function renderBacktestCharts(data) {
  const mob = isNarrowViewport();
  const eqChart = getOrInitChart('chart-bt-equity');
  if (eqChart) {
    const ec = data.equity_curve;
    const initCap = Number(data.initial_capital || 10000);
    const s = data.summary || {};

    const mkEnd = (color, retPct, bold = false) => ({
      show: true,
      distance: 4,
      fontFamily: FONT_FAMILY,
      fontSize: mob ? 9 : 10,
      fontWeight: bold ? 700 : 600,
      color,
      backgroundColor: 'rgba(255,255,255,0.92)',
      padding: [1, 3],
      formatter: (p) => (mob ? fmtCompactUSD(extractNumericValue(p.value)) : `${fmtCompactUSD(extractNumericValue(p.value))} (${fmtShortPct(retPct)})`),
    });

    eqChart.setOption({
      animationDuration: 450,
      textStyle: { fontFamily: FONT_FAMILY },
      tooltip: {
        trigger: 'axis',
        confine: true,
        backgroundColor: '#FFFFFF',
        borderColor: PALETTE.border,
        textStyle: { color: PALETTE.ink, fontFamily: FONT_FAMILY, fontSize: 12 },
        valueFormatter: (v) => fmtUSD(v, 2),
      },
      legend: {
        top: 0,
        left: 0,
        itemWidth: 12,
        itemHeight: 6,
        itemGap: mob ? 8 : 12,
        textStyle: { color: PALETTE.secondary, fontSize: 11, fontFamily: FONT_FAMILY },
      },
      grid: { left: mob ? 48 : 66, right: mob ? 62 : 118, top: mob ? 56 : 44, bottom: 26 },
      xAxis: {
        type: 'category',
        data: ec.timestamps.map((t) => t.slice(5, 10)),
        boundaryGap: false,
        axisLine: { lineStyle: { color: PALETTE.border } },
        axisTick: { show: false },
        axisLabel: { color: PALETTE.secondary, fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        name: 'Equity ($)',
        nameLocation: 'end',
        nameGap: 8,
        nameTextStyle: { color: PALETTE.secondary, fontSize: 10, fontWeight: 600, fontFamily: FONT_FAMILY },
        scale: true,
        splitLine: { lineStyle: { color: PALETTE.grid } },
        axisLabel: {
          color: PALETTE.secondary,
          fontSize: 10,
          formatter: (v) => (mob && Math.abs(v) >= 1000 ? '$' + (v / 1000).toFixed(0) + 'k' : '$' + Math.round(v).toLocaleString()),
        },
      },
      series: [
        {
          name: 'V2 + EMA200',
          type: 'line',
          data: ec.stupidbot_ema200,
          showSymbol: false,
          smooth: 0.2,
          lineStyle: { width: 2.3, color: PALETTE.cobalt },
          itemStyle: { color: PALETTE.cobalt },
          endLabel: mkEnd(PALETTE.cobalt, s.stupidbot_ema200?.total_return_pct ?? 0, true),
          labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
          markPoint: {
            symbol: 'circle',
            symbolSize: 6.5,
            itemStyle: { color: PALETTE.cobalt, borderColor: '#FFFFFF', borderWidth: 1.4 },
            label: {
              show: true,
              position: 'top',
              distance: 4,
              fontFamily: FONT_FAMILY,
              fontSize: 9.5,
              fontWeight: 600,
              color: PALETTE.cobalt,
              backgroundColor: 'rgba(239, 246, 255, 0.94)',
              borderColor: '#BFDBFE',
              borderWidth: 1,
              borderRadius: 3,
              padding: [1, 4],
              formatter: (p) => `Peak ${fmtCompactUSD(extractNumericValue(p.value))}`,
            },
            data: [{ type: 'max', name: 'Peak' }],
          },
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { color: '#94A3B8', type: 'dashed', width: 1 },
            label: {
              show: true,
              position: 'insideStartBottom',
              distance: 4,
              fontFamily: FONT_FAMILY,
              fontSize: 9.5,
              color: PALETTE.secondary,
              backgroundColor: 'rgba(255,255,255,0.88)',
              padding: [1, 4],
              formatter: `Init ${fmtCompactUSD(initCap)}`,
            },
            data: [{ yAxis: initCap }],
          },
        },
        {
          name: 'StupidBot V2',
          type: 'line',
          data: ec.stupidbot_v2,
          showSymbol: false,
          smooth: 0.2,
          lineStyle: { width: 1.8, color: PALETTE.teal },
          itemStyle: { color: PALETTE.teal },
          endLabel: mkEnd(PALETTE.teal, s.stupidbot_v2?.total_return_pct ?? 0, false),
          labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        },
        {
          name: 'Buy & Hold',
          type: 'line',
          data: ec.buy_and_hold,
          showSymbol: false,
          smooth: 0.2,
          lineStyle: { width: 1.5, color: PALETTE.slate, type: 'dashed' },
          itemStyle: { color: PALETTE.slate },
          endLabel: mkEnd('#64748B', s.buy_and_hold?.total_return_pct ?? 0, false),
          labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        },
        {
          name: 'DCA',
          type: 'line',
          data: ec.dca,
          showSymbol: false,
          smooth: 0.2,
          lineStyle: { width: 1.4, color: PALETTE.bronze, type: 'dotted' },
          itemStyle: { color: PALETTE.bronze },
          endLabel: mkEnd(PALETTE.bronze, s.dca?.total_return_pct ?? 0, false),
          labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
        },
      ],
    }, true);
  }

  const primaryLabel = data.ema200_active ? 'V2 + EMA200' : 'StupidBot V2';
  const mSub = document.getElementById('bt-monthly-sub');
  if (mSub) mSub.textContent = `${primaryLabel} vs. B&H`;

  const mChart = getOrInitChart('chart-bt-monthly');
  if (mChart) {
    const rows = data.monthly_returns || [];
    const mVals = rows.flatMap((r) => [r.bot_return_pct, r.buy_and_hold_pct]);
    const mBounds = paddedBarBounds(mVals, 20);
    const makeMonthlyLabel = (offsetX) => ({
      show: true,
      distance: 4,
      offset: [offsetX, 0],
      fontFamily: FONT_FAMILY,
      fontSize: mob ? 8 : 9,
      fontWeight: 600,
      backgroundColor: 'rgba(255, 255, 255, 0.92)',
      borderRadius: 2,
      padding: [1, 2],
      formatter: (p) => fmtShortPct(p.value),
    });

    const botData = rows.map((r) => {
      const val = Number(r.bot_return_pct || 0);
      const bhVal = Number(r.buy_and_hold_pct || 0);
      const closeSameSign = val * bhVal > 0 && Math.abs(val - bhVal) < 10;
      const liftBot = closeSameSign && Math.abs(val) >= Math.abs(bhVal);
      return {
        value: val,
        itemStyle: { borderRadius: val >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3] },
        label: {
          position: val >= 0 ? 'top' : 'bottom',
          distance: liftBot ? 15 : 4,
          color: PALETTE.cobalt,
        },
      };
    });
    const bhData = rows.map((r) => {
      const botVal = Number(r.bot_return_pct || 0);
      const val = Number(r.buy_and_hold_pct || 0);
      const closeSameSign = botVal * val > 0 && Math.abs(botVal - val) < 10;
      const liftBh = closeSameSign && Math.abs(val) > Math.abs(botVal);
      return {
        value: val,
        itemStyle: { borderRadius: val >= 0 ? [3, 3, 0, 0] : [0, 0, 3, 3] },
        label: {
          position: val >= 0 ? 'top' : 'bottom',
          distance: liftBh ? 15 : 4,
          color: '#475569',
        },
      };
    });

    mChart.setOption({
      animationDuration: 450,
      textStyle: { fontFamily: FONT_FAMILY },
      tooltip: {
        trigger: 'axis',
        confine: true,
        axisPointer: { type: 'shadow' },
        backgroundColor: '#FFFFFF',
        borderColor: PALETTE.border,
        textStyle: { color: PALETTE.ink, fontFamily: FONT_FAMILY, fontSize: 12 },
        valueFormatter: (v) => fmtPct(v),
      },
      legend: { top: 0, itemWidth: 9, itemHeight: 9, textStyle: { color: PALETTE.secondary, fontSize: 11, fontFamily: FONT_FAMILY } },
      grid: { left: 46, right: 16, top: 46, bottom: 26 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.month.slice(2)),
        axisLine: { lineStyle: { color: PALETTE.border } },
        axisTick: { show: false },
        axisLabel: { color: PALETTE.secondary, fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        name: 'Return (%)',
        nameLocation: 'end',
        nameGap: 8,
        nameTextStyle: { color: PALETTE.secondary, fontSize: 10, fontWeight: 600, fontFamily: FONT_FAMILY },
        min: mBounds.min,
        max: mBounds.max,
        interval: mBounds.interval,
        splitLine: { lineStyle: { color: PALETTE.grid } },
        axisLabel: { color: PALETTE.secondary, fontSize: 10, formatter: (v) => `${v}%` },
      },
      series: [
        {
          name: primaryLabel,
          type: 'bar',
          barGap: '36%',
          barCategoryGap: '26%',
          barMaxWidth: mob ? 11 : 13,
          itemStyle: { color: PALETTE.cobalt, borderRadius: [3, 3, 0, 0] },
          label: makeMonthlyLabel(-3),
          labelLayout: { moveOverlap: 'shiftY' },
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { color: '#CBD5E1', width: 1 },
            label: { show: false },
            data: [{ yAxis: 0 }],
          },
          data: botData,
        },
        {
          name: 'Buy & Hold',
          type: 'bar',
          barMaxWidth: mob ? 11 : 13,
          itemStyle: { color: '#CBD5E1', borderRadius: [3, 3, 0, 0] },
          label: makeMonthlyLabel(4),
          labelLayout: { moveOverlap: 'shiftY' },
          data: bhData,
        },
      ],
    }, true);
  }
}

// --- Tab 4: Trade Audit & CSV Export ---
function debouncedLoadTrades() {
  clearTimeout(_tradesDebounceTimer);
  _tradesDebounceTimer = setTimeout(loadTrades, 180);
}

async function loadTrades() {
  const reqId = ++_tradesReqSeq;
  const search = document.getElementById('filter-search')?.value || '';
  const symbol = document.getElementById('filter-symbol')?.value || 'ALL';
  const side = document.getElementById('filter-side')?.value || 'ALL';

  const qs = new URLSearchParams();
  if (search) qs.set('search', search);
  if (symbol !== 'ALL') qs.set('symbol', symbol);
  if (side !== 'ALL') qs.set('side', side);
  const qsStr = qs.toString();

  const exportBtn = document.getElementById('btn-export-csv');
  if (exportBtn) exportBtn.href = qsStr ? `/api/trades/export.csv?${qsStr}` : '/api/trades/export.csv';

  try {
    const data = await apiFetch(qsStr ? `/api/trades?${qsStr}` : '/api/trades');
    if (reqId !== _tradesReqSeq) return;
    document.getElementById('audit-count-pill').textContent = `${data.count} รายการ`;
    document.getElementById('audit-vol-pill').textContent = `Volume ${fmtUSD(data.summary.total_volume_usd, 0)}`;
    document.getElementById('audit-fee-pill').textContent = `Fee ${fmtUSD(data.summary.total_fees_usd, 2)}`;

    const tbody = document.getElementById('trades-tbody');
    if (!tbody) return;
    if (!data.trades.length) {
      tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; padding:24px; color:var(--ink-secondary);">ไม่พบรายการที่ตรงกับเงื่อนไข</td></tr>';
      return;
    }

    tbody.innerHTML = data.trades
      .map(
        (t) => `
        <tr>
          <td class="num" style="white-space:nowrap; color:var(--ink-secondary);">${fmtShortTime(t.timestamp)}</td>
          <td><strong>${escapeHtml(t.symbol)}</strong></td>
          <td><span class="delta-tag ${t.side === 'BUY' ? 'pos' : 'neg'}">${escapeHtml(t.side)}</span></td>
          <td class="num-right num">${Number(t.quantity).toFixed(5)}</td>
          <td class="num-right num">${fmtUSD(t.price)}</td>
          <td class="num-right num" style="font-weight:600;">${fmtUSD(t.quote_amount)}</td>
          <td class="num-right num muted">${fmtUSD(t.fee, 3)}</td>
          <td style="font-size:12px; max-width:260px;">${escapeHtml(t.reason)}</td>
          <td class="num-right num" style="font-weight:600;">${fmtUSD(t.portfolio_value_after)}</td>
        </tr>`
      )
      .join('');
  } catch (err) {
    if (reqId !== _tradesReqSeq) return;
    showToast('โหลดประวัติเทรดไม่สำเร็จ', err.message, 'neg');
  }
}

// --- Tab 5: Settings & Alerts ---
function selectExchangeMode(mode) {
  state.exchangeMode = mode;
  ['paper', 'bitkub_dry_run', 'binance_dry_run'].forEach((m) => {
    document.getElementById(`mode-${m}`)?.classList.toggle('selected', m === mode);
  });
}

async function loadSettings() {
  try {
    const res = await apiFetch('/api/settings');
    const s = res.settings;
    selectExchangeMode(s.exchange_mode || 'paper');
    const isLocked = Boolean(s.dry_run_lock);
    document.getElementById('set-dry-run').checked = isLocked;
    const lockPill = document.getElementById('settings-lock-pill');
    if (lockPill) {
      lockPill.textContent = isLocked ? 'Dry-Run Lock เปิดอยู่' : 'Dry-Run Lock ปิดอยู่';
      lockPill.className = `tag ${isLocked ? '' : 'tag-warn'}`;
    }

    document.getElementById('set-tg-en').checked = Boolean(s.telegram_enabled);
    document.getElementById('set-dc-en').checked = Boolean(s.discord_enabled);
    document.getElementById('set-wh-en').checked = Boolean(s.webhook_enabled);

    const sec = s.secrets_status || {};
    document.getElementById('set-tg-chat').value = sec.telegram_chat_id || '';

    const setStatusBadge = (id, isSet, masked) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = isSet ? (masked ? `ตั้งแล้ว (${masked})` : 'ตั้งค่าแล้ว') : 'ยังไม่ตั้งค่า';
      el.className = `tag ${isSet ? 'tag-accent' : ''}`;
    };

    setStatusBadge('status-bk-key', sec.bitkub_api_key_set, sec.bitkub_api_key_masked);
    setStatusBadge('status-bn-key', sec.binance_api_key_set, sec.binance_api_key_masked);
    setStatusBadge('status-tg-token', sec.telegram_bot_token_set, sec.telegram_bot_token_masked);
    setStatusBadge('status-dc-url', sec.discord_webhook_set, '');
    setStatusBadge('status-wh-url', sec.generic_webhook_set, '');
  } catch (err) {
    showToast('โหลดการตั้งค่าไม่สำเร็จ', err.message, 'neg');
  }
}

async function saveSettings() {
  try {
    const payload = {
      exchange_mode: state.exchangeMode,
      dry_run_lock: document.getElementById('set-dry-run').checked,
      bitkub_api_key: document.getElementById('set-bk-key').value || null,
      bitkub_api_secret: document.getElementById('set-bk-secret').value || null,
      binance_api_key: document.getElementById('set-bn-key').value || null,
      binance_api_secret: document.getElementById('set-bn-secret').value || null,
      telegram_enabled: document.getElementById('set-tg-en').checked,
      telegram_bot_token: document.getElementById('set-tg-token').value || null,
      telegram_chat_id: document.getElementById('set-tg-chat').value.trim(),
      discord_enabled: document.getElementById('set-dc-en').checked,
      discord_webhook_url: document.getElementById('set-dc-url').value || null,
      webhook_enabled: document.getElementById('set-wh-en').checked,
      generic_webhook_url: document.getElementById('set-wh-url').value || null,
      notify_on_trade: true,
    };
    await apiFetch('/api/settings', { method: 'PUT', body: JSON.stringify(payload) });
    ['set-bk-key', 'set-bk-secret', 'set-bn-key', 'set-bn-secret', 'set-tg-token', 'set-dc-url', 'set-wh-url'].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.value = '';
    });
    const [, status] = await Promise.all([loadSettings(), apiFetch('/api/status')]);
    applyStatus(status);
    showToast('บันทึกการตั้งค่าแล้ว', 'จัดเก็บคีย์ลงไฟล์ .env ในเครื่องเรียบร้อย', 'pos');
  } catch (err) {
    showToast('บันทึกไม่สำเร็จ', err.message, 'neg');
  }
}

async function testNotify(dryRun) {
  try {
    const res = await apiFetch('/api/notify/test', {
      method: 'POST',
      body: JSON.stringify({ dry_run: dryRun }),
    });
    const box = document.getElementById('notify-preview-box');
    if (box) {
      box.style.display = 'block';
      box.textContent = JSON.stringify(res, null, 2);
    }
    if (!dryRun && (!res.results || res.results.length === 0)) {
      showToast(
        'ยังไม่ได้เปิดช่องทางแจ้งเตือน',
        'กรุณาเปิดสวิตช์อย่างน้อย 1 ช่องทางและกด "บันทึกการตั้งค่า" ก่อนทดสอบส่งจริง',
        'warn'
      );
      return;
    }
    showToast(
      dryRun ? 'พรีวิวแจ้งเตือน (Dry-Run)' : 'ส่งแจ้งเตือนทดสอบแล้ว',
      `ผลลัพธ์ ${res.results.length} ช่องทาง`,
      'pos'
    );
  } catch (err) {
    showToast('ทดสอบแจ้งเตือนไม่สำเร็จ', err.message, 'neg');
  }
}

// --- Real-Time WebSocket Stream ---
function connectWebSocket() {
  if (state.closing) return;
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${proto}//${location.host}/ws/live`;
  try {
    const ws = new WebSocket(wsUrl);
    state.ws = ws;
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.status) {
          applyStatus(msg.status);
        }
        if (msg.type === 'tick' && Array.isArray(msg.new_trades) && msg.new_trades.length > 0) {
          const first = msg.new_trades[0];
          showToast(
            `${first.side} ${first.symbol} (${fmtUSD(first.quote_amount)})`,
            first.reason,
            first.side === 'BUY' ? 'pos' : 'warn'
          );
          if (state.activeTab === 'trades') {
            loadTrades();
          }
        }
      } catch (_) {}
    };
    ws.onclose = () => {
      if (state.closing) return;
      clearTimeout(state.wsRetryTimer);
      state.wsRetryTimer = setTimeout(connectWebSocket, 3500);
    };
    ws.onerror = () => {
      ws.close();
    };
  } catch (_) {}
}

window.addEventListener('beforeunload', () => {
  state.closing = true;
  clearTimeout(state.wsRetryTimer);
  if (state.ws) state.ws.close();
});

// --- Boot Application ---
async function initApp() {
  try {
    const status = await apiFetch('/api/status');
    applyStatus(status);
    syncConfigInputs(status.config);
  } catch (err) {
    showToast('เชื่อมต่อ Backend ไม่สำเร็จ', err.message, 'neg');
  }

  await Promise.all([loadAnalytics(), loadLivePrices()]);
  connectWebSocket();
  setInterval(loadLivePrices, 30000);
}

document.addEventListener('DOMContentLoaded', initApp);
