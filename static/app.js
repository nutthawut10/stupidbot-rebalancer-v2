/* ==========================================================================
   StupidBot Studio — Smart Rebalancing Bot V2 (Frontend App)
   Clean & Bright Light-Mode SaaS UI + 5 Animated Apache ECharts 5 Charts
   ========================================================================== */

const PRIMARY_FONT = 'Prompt, IBM Plex Sans Thai, Inter, sans-serif';
const MONO_FONT = 'JetBrains Mono, Prompt, monospace';

const COLORS = {
  navy: '#0B3954',
  blue: '#2563EB',
  emerald: '#10B981',
  amber: '#F59E0B',
  coral: '#EF4444',
  sky: '#38BDF8',
  slate: '#64748B',
  grid: '#E2E8F0',
  surface: '#FFFFFF',
};

const ASSET_COLORS = {
  BTC: '#F59E0B',
  ETH: '#2563EB',
  SOL: '#10B981',
  USDT: '#38BDF8',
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
  allocations: { BTC: 40, ETH: 25, SOL: 15, USDT: 20 },
};

// --- Helpers ---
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

function fmtShortTime(iso) {
  if (!iso) return '--';
  return String(iso).replace('T', ' ').slice(0, 16);
}

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function parseNumOrDefault(raw, fallback) {
  const n = Number.parseFloat(String(raw ?? ''));
  return Number.isFinite(n) ? n : fallback;
}

function isNarrowViewport() {
  return window.innerWidth <= 680;
}

let _lastNarrowState = isNarrowViewport();

function showToast(title, body, tone = 'blue') {
  const stack = document.getElementById('toast-stack');
  if (!stack) return;
  const el = document.createElement('div');
  el.className = `toast ${tone}`;
  el.innerHTML = `<div class="toast-title">${escapeHtml(title)}</div><div class="toast-body">${escapeHtml(body)}</div>`;
  stack.appendChild(el);
  while (stack.children.length > 4) {
    stack.removeChild(stack.firstChild);
  }
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transform = 'translateY(6px)';
    el.style.transition = 'all 0.25s ease';
    setTimeout(() => el.remove(), 260);
  }, 4200);
}

function getOrInitChart(id) {
  const dom = document.getElementById(id);
  if (!dom || typeof echarts === 'undefined') return null;
  if (!state.charts[id]) {
    state.charts[id] = echarts.init(dom, null, { renderer: 'canvas' });
  }
  return state.charts[id];
}

function resizeVisibleCharts() {
  Object.entries(state.charts).forEach(([, chart]) => {
    if (chart && !chart.isDisposed()) {
      chart.resize();
    }
  });
}

window.addEventListener('resize', () => {
  const nowNarrow = isNarrowViewport();
  if (nowNarrow !== _lastNarrowState) {
    _lastNarrowState = nowNarrow;
    if (state.analytics) {
      renderChart1Equity(state.analytics);
      renderChart2Pie(state.analytics);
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
  } else if (tabName === 'backtest' && !state.backtestData) {
    runBacktestLab();
  } else if (tabName === 'bot' && state.status) {
    renderLiveEquityChart(state.status.recent_equity || []);
  }

  setTimeout(resizeVisibleCharts, 60);
}

function openAboutModal() {
  document.getElementById('about-modal')?.classList.add('open');
}

function closeAboutModal() {
  document.getElementById('about-modal')?.classList.remove('open');
}

// --- API Wrapper ---
async function apiFetch(url, options = {}) {
  const resp = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!resp.ok) {
    const txt = await resp.text();
    throw new Error(`HTTP ${resp.status}: ${txt.slice(0, 140)}`);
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
        cEl.className = `ticker-chg mono ${chg >= 0 ? 'up' : 'down'}`;
      }
    });
  } catch (_) {
    // Silent fallback — ticker will stay cleanly populated on next refresh
  }
}

// --- Overview Analytics & ALL 5 ECHARTS ---
async function setOverviewRegime(regime) {
  state.overviewRegime = regime;
  document.querySelectorAll('#overview-regime-seg .seg-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.regime === regime);
  });
  await loadAnalytics();
}

async function loadAnalytics() {
  try {
    const data = await apiFetch(`/api/analytics?regime=${encodeURIComponent(state.overviewRegime)}`);
    state.analytics = data;
    renderOverviewKPIs(data);
    renderChart1Equity(data);
    renderChart2Pie(data);
    renderChart3Donut(data);
    renderChart4Heatmap(data);
    renderChart5Bar(data);
  } catch (err) {
    showToast('โหลดข้อมูลวิเคราะห์ไม่สำเร็จ', err.message, 'coral');
  }
}

function renderOverviewKPIs(data) {
  const p = data.summary.primary;
  const bh = data.summary.buy_and_hold;

  const btRet = document.getElementById('kpi-bt-return');
  if (btRet) {
    btRet.textContent = fmtPct(p.total_return_pct);
    btRet.style.color = p.total_return_pct >= 0 ? '#059669' : '#DC2626';
  }
  const btFinal = document.getElementById('kpi-bt-final');
  if (btFinal) btFinal.textContent = fmtUSD(p.final_equity, 0);

  const bhRet = document.getElementById('kpi-bh-return');
  if (bhRet) bhRet.textContent = fmtPct(bh.total_return_pct);

  const alphaEl = document.getElementById('kpi-alpha');
  if (alphaEl) {
    alphaEl.textContent = fmtPct(p.rebalance_alpha_pct);
    alphaEl.style.color = p.rebalance_alpha_pct >= 0 ? COLORS.blue : COLORS.coral;
  }

  const ddEl = document.getElementById('kpi-max-dd');
  if (ddEl) {
    ddEl.textContent = `${Number(p.max_drawdown_pct).toFixed(2)}%`;
    ddEl.style.color = COLORS.navy;
  }

  const ddSaved = document.getElementById('kpi-dd-saved');
  if (ddSaved) {
    const saved = Number(p.drawdown_saved_pct || 0);
    ddSaved.textContent = saved >= 0 ? `ลดเจ็บ +${saved.toFixed(1)}%` : `ต่าง ${saved.toFixed(1)}%`;
    ddSaved.className = `pill mono ${saved >= 0 ? 'pill-emerald' : 'pill-amber'}`;
  }

  const sharpeEl = document.getElementById('kpi-sharpe');
  if (sharpeEl) sharpeEl.textContent = Number(p.sharpe_ratio).toFixed(2);

  const rebalEl = document.getElementById('kpi-rebal-count');
  if (rebalEl) rebalEl.textContent = String(p.total_rebalances);

  const feesEl = document.getElementById('kpi-fees-paid');
  if (feesEl) feesEl.textContent = fmtUSD(p.total_fees_paid, 2);
}

// CHART 1: Line / Area Chart — Equity Curve + Drawdown Overlay + Buy/Sell Rebalance Dots
function renderChart1Equity(data) {
  const chart = getOrInitChart('chart-equity');
  if (!chart) return;
  const ec = data.equity_curve;
  const mob = isNarrowViewport();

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

  chart.setOption({
    animationDuration: 750,
    backgroundColor: 'transparent',
    textStyle: { fontFamily: PRIMARY_FONT },
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: COLORS.grid,
      borderWidth: 1,
      textStyle: { color: COLORS.navy, fontFamily: PRIMARY_FONT, fontSize: 12 },
      axisPointer: { type: 'cross', lineStyle: { color: '#94A3B8', type: 'dashed' } },
    },
    legend: {
      top: 0,
      left: 0,
      itemWidth: mob ? 10 : 14,
      itemHeight: mob ? 6 : 8,
      itemGap: mob ? 7 : 12,
      textStyle: { color: COLORS.slate, fontSize: mob ? 10.5 : 12.5, fontFamily: PRIMARY_FONT },
      data: ['StupidBot V2 + EMA200', 'StupidBot V2', 'Buy & Hold', 'Periodic DCA', 'Drawdown %'],
    },
    grid: [
      { left: mob ? 48 : 64, right: mob ? 12 : 24, top: mob ? 68 : 44, height: mob ? '48%' : '56%' },
      { left: mob ? 48 : 64, right: mob ? 12 : 24, top: mob ? '74%' : '74%', height: mob ? '17%' : '16%' },
    ],
    xAxis: [
      {
        type: 'category',
        data: ec.timestamps,
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.grid } },
        axisLabel: { show: false },
        gridIndex: 0,
      },
      {
        type: 'category',
        data: ec.timestamps,
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.grid } },
        axisLabel: {
          color: COLORS.slate,
          fontSize: mob ? 9.5 : 11,
          fontFamily: 'JetBrains Mono, monospace',
          formatter: (v) => v.slice(5, 10),
        },
        gridIndex: 1,
      },
    ],
    yAxis: [
      {
        type: 'value',
        scale: true,
        gridIndex: 0,
        splitLine: { lineStyle: { color: '#F1F5F9' } },
        axisLabel: {
          color: COLORS.slate,
          fontSize: mob ? 10 : 11,
          fontFamily: 'JetBrains Mono, monospace',
          formatter: (v) => (mob && Math.abs(v) >= 1000 ? '$' + (v / 1000).toFixed(0) + 'k' : '$' + Math.round(v).toLocaleString()),
        },
      },
      {
        type: 'value',
        gridIndex: 1,
        max: 0,
        splitNumber: 2,
        splitLine: { lineStyle: { color: '#F1F5F9' } },
        axisLabel: {
          color: COLORS.coral,
          fontSize: mob ? 9.5 : 10.5,
          fontFamily: 'JetBrains Mono, monospace',
          formatter: (v) => `${v}%`,
        },
      },
    ],
    series: [
      {
        name: 'StupidBot V2 + EMA200',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: ec.stupidbot_ema200,
        smooth: 0.25,
        showSymbol: false,
        lineStyle: { width: 3, color: COLORS.blue },
        itemStyle: { color: COLORS.blue },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(37, 99, 235, 0.20)' },
            { offset: 1, color: 'rgba(37, 99, 235, 0.01)' },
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
        smooth: 0.25,
        showSymbol: false,
        lineStyle: { width: 2.2, color: COLORS.emerald },
        itemStyle: { color: COLORS.emerald },
        z: 3,
      },
      {
        name: 'Buy & Hold',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: ec.buy_and_hold,
        smooth: 0.25,
        showSymbol: false,
        lineStyle: { width: 1.8, color: '#94A3B8', type: 'dashed' },
        itemStyle: { color: '#94A3B8' },
        z: 2,
      },
      {
        name: 'Periodic DCA',
        type: 'line',
        xAxisIndex: 0,
        yAxisIndex: 0,
        data: ec.dca,
        smooth: 0.25,
        showSymbol: false,
        lineStyle: { width: 1.8, color: COLORS.amber, type: 'dotted' },
        itemStyle: { color: COLORS.amber },
        z: 2,
      },
      {
        name: 'BUY Rebalance',
        type: 'scatter',
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbolSize: 8,
        itemStyle: { color: COLORS.emerald, borderColor: '#FFFFFF', borderWidth: 1.5 },
        data: buyPoints,
        z: 6,
      },
      {
        name: 'SELL Rebalance',
        type: 'scatter',
        xAxisIndex: 0,
        yAxisIndex: 0,
        symbolSize: 8,
        itemStyle: { color: COLORS.coral, borderColor: '#FFFFFF', borderWidth: 1.5 },
        data: sellPoints,
        z: 6,
      },
      {
        name: 'Drawdown %',
        type: 'line',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: ec.drawdown_primary,
        smooth: 0.2,
        showSymbol: false,
        lineStyle: { width: 1.6, color: COLORS.coral },
        itemStyle: { color: COLORS.coral },
        areaStyle: { color: 'rgba(239, 68, 68, 0.16)' },
      },
    ],
  }, true);
}

// CHART 2: Pie Chart — Current vs Target Asset Allocation
function renderChart2Pie(data) {
  const chart = getOrInitChart('chart-pie');
  if (!chart) return;
  const rows = data.live_allocation_pie || data.allocation_pie || [];
  const mob = isNarrowViewport();

  const innerTarget = rows.map((r) => ({
    name: r.asset,
    value: r.target_pct,
    itemStyle: { color: ASSET_COLORS[r.asset] || COLORS.blue, opacity: 0.55 },
  }));
  const outerCurrent = rows.map((r) => ({
    name: r.asset,
    value: r.current_pct,
    itemStyle: { color: ASSET_COLORS[r.asset] || COLORS.blue },
  }));

  chart.setOption({
    animationDuration: 700,
    textStyle: { fontFamily: PRIMARY_FONT },
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: COLORS.grid,
      textStyle: { color: COLORS.navy, fontFamily: PRIMARY_FONT, fontSize: 12.5 },
      formatter: (p) => `<strong>${p.seriesName}</strong><br/>${p.name}: <b>${Number(p.value).toFixed(1)}%</b>`,
    },
    legend: {
      bottom: 4,
      icon: 'circle',
      itemGap: mob ? 10 : 14,
      textStyle: { color: COLORS.navy, fontSize: mob ? 11.5 : 12.5, fontWeight: 600, fontFamily: PRIMARY_FONT },
    },
    series: [
      {
        name: 'Target Allocation (เป้า)',
        type: 'pie',
        radius: mob ? ['0%', '31%'] : ['0%', '38%'],
        center: ['50%', mob ? '44%' : '46%'],
        label: {
          position: 'inner',
          fontSize: mob ? 9.5 : 10.5,
          fontWeight: 700,
          color: '#FFFFFF',
          formatter: (p) => (Number(p.value) >= 8 ? `${p.name}\n${Number(p.value).toFixed(0)}%` : ''),
        },
        itemStyle: { borderColor: '#FFFFFF', borderWidth: 2 },
        data: innerTarget,
      },
      {
        name: 'Current Live Portfolio (จริง)',
        type: 'pie',
        radius: mob ? ['42%', '60%'] : ['50%', '72%'],
        center: ['50%', mob ? '44%' : '46%'],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: '#FFFFFF', borderWidth: 2.5, borderRadius: 6 },
        label: {
          color: COLORS.navy,
          fontSize: mob ? 10.5 : 12.5,
          fontWeight: 600,
          fontFamily: PRIMARY_FONT,
          formatter: (p) => (mob ? `${p.name}\n${Number(p.value).toFixed(1)}%` : `${p.name}: ${Number(p.value).toFixed(2)}%`),
        },
        labelLine: { length: mob ? 7 : 14, length2: mob ? 6 : 10, lineStyle: { color: '#CBD5E1' } },
        data: outerCurrent,
      },
    ],
  }, true);
}

// CHART 3: Donut Chart — Profit & Cost Attribution Breakdown
function renderChart3Donut(data) {
  const chart = getOrInitChart('chart-donut');
  if (!chart) return;
  const items = data.profit_attribution_donut || [];
  const netProfit = data.summary.primary.net_profit_usd;
  const mob = isNarrowViewport();

  const badge = document.getElementById('donut-net-badge');
  if (badge) {
    badge.textContent = `Net ${fmtUSD(netProfit, 0)}`;
    badge.className = `pill mono ${netProfit >= 0 ? 'pill-emerald' : 'pill-coral'}`;
  }

  chart.setOption({
    animationDuration: 750,
    textStyle: { fontFamily: PRIMARY_FONT },
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: COLORS.grid,
      textStyle: { color: COLORS.navy, fontFamily: PRIMARY_FONT, fontSize: 12.5 },
      formatter: (p) => {
        const signed = p.data.signed_usd;
        const signStr = signed >= 0 ? `+${fmtUSD(signed)}` : fmtUSD(signed);
        return `<strong>${p.name}</strong><br/>ผลกระทบสุทธิ: <b>${signStr}</b> (${p.percent}%)`;
      },
    },
    legend: {
      bottom: 0,
      icon: 'roundRect',
      itemWidth: mob ? 9 : 11,
      itemHeight: mob ? 9 : 11,
      itemGap: mob ? 6 : 10,
      textStyle: { color: COLORS.slate, fontSize: mob ? 10 : 11.5, fontFamily: PRIMARY_FONT },
    },
    title: {
      text: fmtUSD(netProfit, 0),
      subtext: 'Net Profit (USD)',
      left: 'center',
      top: mob ? '28%' : '31%',
      textStyle: {
        fontSize: mob ? 16 : 21,
        fontWeight: 700,
        color: netProfit >= 0 ? COLORS.emerald : COLORS.coral,
        fontFamily: MONO_FONT,
      },
      subtextStyle: {
        fontSize: mob ? 10 : 11.5,
        color: COLORS.slate,
        fontFamily: PRIMARY_FONT,
      },
    },
    series: [
      {
        name: 'Profit Attribution',
        type: 'pie',
        radius: mob ? ['40%', '56%'] : ['46%', '66%'],
        center: ['50%', mob ? '35%' : '38%'],
        avoidLabelOverlap: true,
        itemStyle: { borderRadius: 8, borderColor: '#FFFFFF', borderWidth: 3 },
        label: {
          show: true,
          fontSize: mob ? 10.5 : 11.5,
          color: COLORS.navy,
          fontFamily: PRIMARY_FONT,
          formatter: '{d}%',
        },
        labelLine: { length: mob ? 6 : 10, length2: mob ? 5 : 8 },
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

// CHART 4: 7x24 Heatmap — Day-of-Week x Hour-of-Day Volatility & Rebalance Profit Matrix
function renderChart4Heatmap(data) {
  const chart = getOrInitChart('chart-heatmap');
  if (!chart) return;
  const hm = data.heatmap_7x24;
  if (!hm) return;
  const mob = isNarrowViewport();

  const goldenBadge = document.getElementById('heatmap-golden-badge');
  if (goldenBadge && hm.golden_hour) {
    goldenBadge.textContent = `🔥 Golden Hour: ${hm.golden_hour.day_th} ${hm.golden_hour.hour_th}`;
  }

  chart.setOption({
    animationDuration: 700,
    textStyle: { fontFamily: PRIMARY_FONT },
    tooltip: {
      position: 'top',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: COLORS.grid,
      textStyle: { color: COLORS.navy, fontFamily: PRIMARY_FONT, fontSize: 12 },
      formatter: (p) => {
        const [hIdx, dIdx, score] = p.value;
        const thHour = (hIdx + 7) % 24;
        return `<strong>${hm.days_th[dIdx]} (${hm.days[dIdx]})</strong><br/>เวลา: <b>${String(hIdx).padStart(2, '0')}:00 UTC</b> (${String(thHour).padStart(2, '0')}:00 ไทย)<br/>ความหนาแน่นกำไร/ความผันผวน: <b>${score}/100</b>`;
      },
    },
    grid: { left: mob ? 38 : 54, right: mob ? 8 : 16, top: 14, bottom: 54 },
    xAxis: {
      type: 'category',
      data: hm.hours.map((h) => h.slice(0, 2)),
      splitArea: { show: false },
      axisLine: { lineStyle: { color: COLORS.grid } },
      axisLabel: { color: COLORS.slate, fontSize: mob ? 9.5 : 10.5, fontFamily: 'JetBrains Mono, monospace', interval: mob ? 3 : 1 },
    },
    yAxis: {
      type: 'category',
      data: hm.days,
      splitArea: { show: false },
      axisLine: { lineStyle: { color: COLORS.grid } },
      axisLabel: { color: COLORS.navy, fontSize: mob ? 10 : 11.5, fontWeight: 600 },
    },
    visualMap: {
      min: 0,
      max: 100,
      calculable: false,
      orient: 'horizontal',
      left: 'center',
      bottom: 4,
      itemWidth: 12,
      itemHeight: mob ? 110 : 160,
      text: mob ? ['Hot', 'Calm'] : ['Hot (ผันผวนสูง)', 'Calm'],
      textStyle: { color: COLORS.slate, fontSize: mob ? 10 : 11 },
      inRange: {
        color: ['#F0F9FF', '#BAE6FD', '#38BDF8', '#2563EB', '#F59E0B'],
      },
    },
    series: [
      {
        name: 'Rebalance Activity Score',
        type: 'heatmap',
        data: hm.data,
        itemStyle: { borderColor: '#FFFFFF', borderWidth: mob ? 1 : 2, borderRadius: mob ? 2 : 4 },
        emphasis: {
          itemStyle: { shadowBlur: 10, shadowColor: 'rgba(37, 99, 235, 0.35)' },
        },
      },
    ],
  }, true);
}

// CHART 5: Bar Chart — Head-to-Head Strategy Benchmark across Bull / Sideways / Bear
function renderChart5Bar(data) {
  const chart = getOrInitChart('chart-bar');
  if (!chart) return;
  const rows = data.regime_benchmarks || [];
  const mob = isNarrowViewport();
  const shortLabels = { bull: 'Bull', sideways: 'Sideways', bear: 'Bear' };

  chart.setOption({
    animationDuration: 750,
    textStyle: { fontFamily: PRIMARY_FONT },
    tooltip: {
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow' },
      backgroundColor: '#FFFFFF',
      borderColor: COLORS.grid,
      textStyle: { color: COLORS.navy, fontFamily: PRIMARY_FONT, fontSize: 12.5 },
      valueFormatter: (v) => fmtPct(v),
    },
    legend: {
      top: 0,
      icon: 'roundRect',
      itemWidth: mob ? 9 : 11,
      itemHeight: mob ? 9 : 11,
      itemGap: mob ? 8 : 10,
      textStyle: { color: COLORS.slate, fontSize: mob ? 10.5 : 11.5, fontFamily: PRIMARY_FONT },
    },
    grid: { left: mob ? 42 : 48, right: mob ? 10 : 14, top: mob ? 56 : 44, bottom: 32 },
    xAxis: {
      type: 'category',
      data: rows.map((r) => (mob ? (shortLabels[r.regime] || r.label) : r.label)),
      axisLine: { lineStyle: { color: COLORS.grid } },
      axisLabel: { color: COLORS.navy, fontSize: mob ? 11 : 11.5, fontWeight: 600, interval: 0 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#F1F5F9' } },
      axisLabel: {
        color: COLORS.slate,
        fontSize: mob ? 10 : 11,
        fontFamily: 'JetBrains Mono, monospace',
        formatter: (v) => `${v}%`,
      },
    },
    series: [
      {
        name: 'Buy & Hold',
        type: 'bar',
        barMaxWidth: mob ? 11 : 16,
        itemStyle: { color: '#94A3B8', borderRadius: [5, 5, 0, 0] },
        data: rows.map((r) => r.buy_and_hold_pct),
      },
      {
        name: 'DCA',
        type: 'bar',
        barMaxWidth: mob ? 11 : 16,
        itemStyle: { color: COLORS.amber, borderRadius: [5, 5, 0, 0] },
        data: rows.map((r) => r.dca_pct),
      },
      {
        name: 'StupidBot V2',
        type: 'bar',
        barMaxWidth: mob ? 11 : 16,
        itemStyle: { color: COLORS.emerald, borderRadius: [5, 5, 0, 0] },
        data: rows.map((r) => r.stupidbot_v2_pct),
      },
      {
        name: 'V2 + EMA200',
        type: 'bar',
        barMaxWidth: mob ? 11 : 16,
        itemStyle: { color: COLORS.blue, borderRadius: [5, 5, 0, 0] },
        data: rows.map((r) => r.stupidbot_ema200_pct),
      },
    ],
  }, true);
}

// --- Live Status Rendering (Header, KPI 1 & 6, Tab 2 Studio) ---
function applyStatus(status) {
  if (!status || !status.portfolio) return;
  state.status = status;
  state.speedMultiplier = status.speed_multiplier || 10;

  // Header status pill
  const chip = document.getElementById('header-status-chip');
  const chipTxt = document.getElementById('header-status-text');
  const modeLabel = status.exchange_mode === 'paper' ? 'Paper Mode' : status.exchange_mode.toUpperCase();
  if (chip && chipTxt) {
    chip.className = `status-chip ${status.is_running ? '' : 'paused'}`;
    chipTxt.textContent = status.is_running
      ? `${modeLabel} • Running (${status.speed_multiplier}x)`
      : `${modeLabel} • Paused`;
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

  // Overview Live Equity KPI + EMA200 Status KPI
  const pf = status.portfolio;
  const ema = status.ema200_status;
  const kpiLiveEq = document.getElementById('kpi-live-equity');
  if (kpiLiveEq) kpiLiveEq.textContent = fmtUSD(pf.equity_usd);

  const kpiLiveRet = document.getElementById('kpi-live-return');
  if (kpiLiveRet) {
    kpiLiveRet.textContent = fmtPct(pf.total_return_pct);
    kpiLiveRet.className = `pill mono ${pf.total_return_pct >= 0 ? 'pill-emerald' : 'pill-coral'}`;
  }
  const kpiDrift = document.getElementById('kpi-live-drift');
  if (kpiDrift) kpiDrift.textContent = `Drift ${pf.max_drift_pct.toFixed(1)}%`;

  const kpiEma = document.getElementById('kpi-ema-status');
  if (kpiEma) {
    kpiEma.textContent = ema.defensive_mode ? 'SHIELD ON' : (ema.enabled ? 'BULL OK' : 'OFF');
    kpiEma.style.color = ema.defensive_mode ? COLORS.amber : (ema.enabled ? COLORS.emerald : COLORS.slate);
  }

  const pieBadge = document.getElementById('pie-shield-badge');
  if (pieBadge) {
    pieBadge.textContent = ema.defensive_mode ? '🛡️ EMA200 Shield Active' : 'สัดส่วนปกติ (Bull)';
    pieBadge.className = `pill ${ema.defensive_mode ? 'pill-amber' : 'pill-blue'}`;
  }

  // Tab 2 Live Studio details
  const regBadge = document.getElementById('bot-regime-badge');
  if (regBadge) regBadge.textContent = `Regime: ${String(status.regime || 'live').toUpperCase()}`;

  const simTime = document.getElementById('live-sim-time');
  if (simTime) simTime.textContent = fmtShortTime(status.sim_timestamp);

  const emaInfo = document.getElementById('live-ema-info');
  if (emaInfo) {
    emaInfo.textContent = `BTC ${fmtUSD(ema.btc_price, 0)} vs EMA200 ${fmtUSD(ema.btc_ema200, 0)} (${fmtPct(ema.distance_pct)})`;
  }

  const driftPill = document.getElementById('live-drift-pill');
  if (driftPill) {
    driftPill.textContent = `Max Drift: ${pf.max_drift_pct.toFixed(2)}% / ${pf.rebalance_threshold_pct.toFixed(1)}%`;
    driftPill.className = `pill mono ${pf.max_drift_pct >= pf.rebalance_threshold_pct ? 'pill-amber' : 'pill-blue'}`;
  }

  const eqPill = document.getElementById('live-eq-pill');
  if (eqPill) {
    eqPill.textContent = `${fmtUSD(pf.equity_usd)} (${fmtPct(pf.total_return_pct)})`;
    eqPill.className = `pill mono ${pf.total_return_pct >= 0 ? 'pill-emerald' : 'pill-coral'}`;
  }

  const tcEl = document.getElementById('live-trade-count');
  if (tcEl) tcEl.textContent = `${pf.total_rebalances} Rebalances`;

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
    pill.className = `pill mono ${total === 100 ? 'pill-blue' : 'pill-coral'}`;
  }
}

function onAllocSlider(changedAsset, rawValue) {
  const newVal = Math.max(0, Math.min(100, Math.round(Number(rawValue))));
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
    // Largest-remainder proportional scaling guarantees exact sum === 100%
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
  tbody.innerHTML = positions
    .map((p) => {
      const driftClass = Math.abs(p.drift_pct) >= 2.5 ? 'pill-amber' : 'pill-slate';
      const driftSign = p.drift_pct > 0 ? '+' : '';
      return `
        <tr>
          <td>
            <strong style="color:var(--navy);">${p.asset}</strong>
            <span class="mono" style="font-size:11px; color:${p.change_24h_pct >= 0 ? '#059669' : '#DC2626'}; margin-left:6px;">
              ${p.asset === 'USDT' ? 'Stable' : fmtPct(p.change_24h_pct)}
            </span>
          </td>
          <td class="num-right mono">${Number(p.balance).toFixed(p.asset === 'USDT' ? 2 : 5)}</td>
          <td class="num-right mono">${fmtUSD(p.price, p.price >= 100 ? 2 : 3)}</td>
          <td class="num-right mono" style="font-weight:700; color:var(--navy);">${fmtUSD(p.value_usd)}</td>
          <td class="num-right mono">${p.current_weight_pct.toFixed(1)}% / <span style="color:var(--blue);">${p.effective_target_pct.toFixed(1)}%</span></td>
          <td class="num-right"><span class="pill ${driftClass} mono">${driftSign}${p.drift_pct.toFixed(2)}%</span></td>
        </tr>`;
    })
    .join('');
}

function renderActivityFeed(activities) {
  const list = document.getElementById('activity-feed');
  if (!list) return;
  if (!activities.length) {
    list.innerHTML = '<div style="padding:14px; color:var(--text-muted); font-size:12.5px;">ยังไม่มีกิจกรรม — กดปุ่ม "เริ่มบอท" เพื่อดูการรีบาลานซ์แบบเรียลไทม์</div>';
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
        <span class="activity-time mono">${fmtShortTime(a.timestamp).slice(11, 16)}</span>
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

  chart.setOption({
    animationDuration: 400,
    textStyle: { fontFamily: PRIMARY_FONT },
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: '#FFFFFF',
      borderColor: COLORS.grid,
      textStyle: { color: COLORS.navy, fontSize: 12.5, fontFamily: PRIMARY_FONT },
    },
    legend: {
      top: 0,
      left: 0,
      textStyle: { color: COLORS.slate, fontSize: mob ? 10.5 : 11.5 },
      data: ['Live Paper Equity', 'Buy & Hold Ref'],
    },
    grid: { left: mob ? 48 : 60, right: mob ? 10 : 18, top: mob ? 38 : 34, bottom: 26 },
    xAxis: {
      type: 'category',
      data: xs,
      boundaryGap: false,
      axisLine: { lineStyle: { color: COLORS.grid } },
      axisLabel: { color: COLORS.slate, fontSize: mob ? 9.5 : 10.5, fontFamily: 'JetBrains Mono, monospace' },
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: { lineStyle: { color: '#F1F5F9' } },
      axisLabel: {
        color: COLORS.slate,
        fontSize: mob ? 9.5 : 10.5,
        fontFamily: 'JetBrains Mono, monospace',
        formatter: (v) => (mob && Math.abs(v) >= 1000 ? '$' + (v / 1000).toFixed(1) + 'k' : '$' + Math.round(v).toLocaleString()),
      },
    },
    series: [
      {
        name: 'Live Paper Equity',
        type: 'line',
        data: eqs,
        smooth: 0.25,
        showSymbol: false,
        lineStyle: { width: 2.8, color: COLORS.blue },
        itemStyle: { color: COLORS.blue },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(37, 99, 235, 0.22)' },
            { offset: 1, color: 'rgba(37, 99, 235, 0.01)' },
          ]),
        },
      },
      {
        name: 'Buy & Hold Ref',
        type: 'line',
        data: bhs,
        smooth: 0.25,
        showSymbol: false,
        lineStyle: { width: 1.6, color: '#94A3B8', type: 'dashed' },
        itemStyle: { color: '#94A3B8' },
      },
    ],
  }, true);
}

// --- Bot Actions ---
async function setSpeed(mult) {
  state.speedMultiplier = mult;
  document.querySelectorAll('#speed-seg .seg-btn').forEach((b) => {
    b.classList.toggle('active', Number(b.dataset.speed) === mult);
  });
  if (state.status && state.status.is_running) {
    await startBot();
  }
}

async function startBot() {
  try {
    const res = await apiFetch('/api/bot/start', {
      method: 'POST',
      body: JSON.stringify({ speed_multiplier: state.speedMultiplier }),
    });
    applyStatus(res.status);
    showToast('เริ่มบอท Paper Trading แล้ว', `ความเร็วจำลอง ${state.speedMultiplier}x Demo`, 'emerald');
  } catch (err) {
    showToast('เริ่มบอทไม่สำเร็จ', err.message, 'coral');
  }
}

async function stopBot() {
  try {
    const res = await apiFetch('/api/bot/stop', { method: 'POST' });
    applyStatus(res.status);
    showToast('หยุดบอทชั่วคราว', 'บันทึกสถานะพอร์ตลง SQLite เรียบร้อย', 'amber');
  } catch (err) {
    showToast('หยุดบอทไม่สำเร็จ', err.message, 'coral');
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
      `ข้ามเวลา +${steps} ชั่วโมงเรียบร้อย`,
      nTrades > 0 ? `เกิดการรีบาลานซ์ ${nTrades} คำสั่ง!` : 'พอร์ตยังอยู่ในระยะสมดุล (ยังไม่เกิน Threshold)',
      nTrades > 0 ? 'emerald' : 'blue'
    );
  } catch (err) {
    showToast('Step ไม่สำเร็จ', err.message, 'coral');
  }
}

async function resetBot() {
  try {
    const res = await apiFetch('/api/bot/reset', {
      method: 'POST',
      body: JSON.stringify({}),
    });
    applyStatus(res.status);
    showToast('รีเซ็ตพอร์ต Paper เรียบร้อย', 'เริ่มต้นใหม่ที่เงินทุนตั้งต้นอย่างปลอดภัย', 'blue');
  } catch (err) {
    showToast('รีเซ็ตไม่สำเร็จ', err.message, 'coral');
  }
}

async function saveBotConfig() {
  try {
    const curCfg = state.status?.config || {};
    const payload = {
      initial_capital: curCfg.initial_capital ?? 10000,
      target_allocations: { ...state.allocations },
      rebalance_threshold_pct: parseNumOrDefault(document.getElementById('sl-threshold').value, 3.0),
      check_interval_hours: curCfg.check_interval_hours ?? 1,
      trading_fee_pct: parseNumOrDefault(document.getElementById('in-fee').value, 0.1),
      slippage_pct: parseNumOrDefault(document.getElementById('in-slippage').value, 0.05),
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
    showToast('บันทึกกลยุทธ์เรียบร้อย', 'อัปเดตสัดส่วนและเงื่อนไขเกราะป้องกันแล้ว', 'emerald');
  } catch (err) {
    showToast('บันทึกกลยุทธ์ไม่สำเร็จ', err.message, 'coral');
  }
}

// --- Tab 3: Backtest Lab ---
async function runBacktestLab() {
  const btn = document.getElementById('btn-run-bt');
  if (btn) {
    btn.disabled = true;
    btn.textContent = '⏳ กำลังคำนวณ...';
  }
  try {
    const curCfg = state.status?.config || {};
    const payload = {
      regime: document.getElementById('bt-regime').value,
      initial_capital: parseNumOrDefault(document.getElementById('bt-capital').value, 10000),
      target_allocations: { ...state.allocations },
      rebalance_threshold_pct: parseNumOrDefault(document.getElementById('bt-threshold').value, 3.0),
      check_interval_hours: curCfg.check_interval_hours ?? 1,
      trading_fee_pct: parseNumOrDefault(document.getElementById('bt-fee').value, 0.1),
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
      srcBadge.textContent = `Source: ${data.data_source} (${data.days} วัน / ${data.total_bars} แท่ง)`;
    }

    renderBacktestCompareCards(data);
    renderBacktestCharts(data);
    showToast('รัน Backtest เสร็จสมบูรณ์', `ทดสอบครบ ${data.total_bars} แท่งเทียน`, 'emerald');
  } catch (err) {
    showToast('รัน Backtest ไม่สำเร็จ', err.message, 'coral');
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = '🚀 รัน Backtest';
    }
  }
}

function renderBacktestCompareCards(data) {
  const grid = document.getElementById('bt-compare-grid');
  if (!grid) return;
  const s = data.summary;
  const items = [
    { key: 'buy_and_hold', title: 'Buy & Hold', tag: 'ถือเฉยๆ', m: s.buy_and_hold },
    { key: 'dca', title: 'Periodic DCA', tag: 'ทยอยซื้อรายสัปดาห์', m: s.dca },
    { key: 'stupidbot_v2', title: 'StupidBot V2', tag: 'Smart Rebalance', m: s.stupidbot_v2 },
    { key: 'stupidbot_ema200', title: 'StupidBot V2 + EMA200', tag: 'Full Shield', m: s.stupidbot_ema200 },
  ];
  const bestSharpe = Math.max(...items.map((x) => Number(x.m.sharpe_ratio || -99)));

  grid.innerHTML = items
    .map((it) => {
      const isWinner = Number(it.m.sharpe_ratio) === bestSharpe;
      const retColor = it.m.total_return_pct >= 0 ? '#059669' : '#DC2626';
      return `
        <div class="compare-card ${isWinner ? 'winner' : ''}">
          <h3>
            <span>${it.title}</span>
            <span class="pill ${isWinner ? 'pill-emerald' : 'pill-slate'}">${isWinner ? '👑 Best Risk-Adj' : it.tag}</span>
          </h3>
          <div class="compare-stat-row"><span>มูลค่าสุดท้าย</span><strong class="mono">${fmtUSD(it.m.final_equity)}</strong></div>
          <div class="compare-stat-row"><span>ผลตอบแทนรวม</span><strong class="mono" style="color:${retColor};">${fmtPct(it.m.total_return_pct)}</strong></div>
          <div class="compare-stat-row"><span>Max Drawdown</span><strong class="mono" style="color:var(--coral);">${Number(it.m.max_drawdown_pct).toFixed(2)}%</strong></div>
          <div class="compare-stat-row"><span>Sharpe Ratio</span><strong class="mono">${Number(it.m.sharpe_ratio).toFixed(2)}</strong></div>
          <div class="compare-stat-row"><span>รอบรีบาลานซ์ / ค่าฟี</span><span class="mono">${it.m.total_rebalances ?? 0} รอบ / ${fmtUSD(it.m.total_fees_paid ?? 0, 2)}</span></div>
        </div>`;
    })
    .join('');
}

function renderBacktestCharts(data) {
  const mob = isNarrowViewport();
  const eqChart = getOrInitChart('chart-bt-equity');
  if (eqChart) {
    const ec = data.equity_curve;
    eqChart.setOption({
      animationDuration: 650,
      textStyle: { fontFamily: PRIMARY_FONT },
      tooltip: { trigger: 'axis', confine: true, backgroundColor: '#FFFFFF', borderColor: COLORS.grid, textStyle: { color: COLORS.navy, fontFamily: PRIMARY_FONT } },
      legend: { top: 0, left: 0, itemWidth: mob ? 10 : 14, itemGap: mob ? 8 : 12, textStyle: { color: COLORS.slate, fontSize: mob ? 10.5 : 12, fontFamily: PRIMARY_FONT } },
      grid: { left: mob ? 48 : 62, right: mob ? 10 : 20, top: mob ? 56 : 38, bottom: 30 },
      xAxis: {
        type: 'category',
        data: ec.timestamps.map((t) => t.slice(5, 10)),
        boundaryGap: false,
        axisLine: { lineStyle: { color: COLORS.grid } },
        axisLabel: { color: COLORS.slate, fontSize: mob ? 9.5 : 10.5, fontFamily: 'JetBrains Mono, monospace' },
      },
      yAxis: {
        type: 'value',
        scale: true,
        splitLine: { lineStyle: { color: '#F1F5F9' } },
        axisLabel: {
          color: COLORS.slate,
          fontSize: mob ? 9.5 : 10.5,
          formatter: (v) => (mob && Math.abs(v) >= 1000 ? '$' + (v / 1000).toFixed(0) + 'k' : '$' + Math.round(v).toLocaleString()),
        },
      },
      series: [
        { name: 'V2 + EMA200', type: 'line', data: ec.stupidbot_ema200, showSymbol: false, smooth: 0.2, lineStyle: { width: 3, color: COLORS.blue }, itemStyle: { color: COLORS.blue } },
        { name: 'StupidBot V2', type: 'line', data: ec.stupidbot_v2, showSymbol: false, smooth: 0.2, lineStyle: { width: 2.2, color: COLORS.emerald }, itemStyle: { color: COLORS.emerald } },
        { name: 'Buy & Hold', type: 'line', data: ec.buy_and_hold, showSymbol: false, smooth: 0.2, lineStyle: { width: 1.8, color: '#94A3B8', type: 'dashed' }, itemStyle: { color: '#94A3B8' } },
        { name: 'Periodic DCA', type: 'line', data: ec.dca, showSymbol: false, smooth: 0.2, lineStyle: { width: 1.8, color: COLORS.amber, type: 'dotted' }, itemStyle: { color: COLORS.amber } },
      ],
    }, true);
  }

  const mChart = getOrInitChart('chart-bt-monthly');
  if (mChart) {
    const rows = data.monthly_returns || [];
    mChart.setOption({
      animationDuration: 650,
      textStyle: { fontFamily: PRIMARY_FONT },
      tooltip: { trigger: 'axis', confine: true, axisPointer: { type: 'shadow' }, backgroundColor: '#FFFFFF', borderColor: COLORS.grid, textStyle: { color: COLORS.navy, fontFamily: PRIMARY_FONT } },
      legend: { top: 0, textStyle: { color: COLORS.slate, fontSize: mob ? 10.5 : 11.5, fontFamily: PRIMARY_FONT } },
      grid: { left: mob ? 42 : 46, right: 12, top: 38, bottom: 30 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => (mob ? r.month.slice(2) : r.month)),
        axisLine: { lineStyle: { color: COLORS.grid } },
        axisLabel: { color: COLORS.slate, fontSize: mob ? 9.5 : 10.5, fontFamily: 'JetBrains Mono, monospace' },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: '#F1F5F9' } },
        axisLabel: { color: COLORS.slate, fontSize: mob ? 9.5 : 10.5, formatter: (v) => `${v}%` },
      },
      series: [
        { name: 'StupidBot V2', type: 'bar', barMaxWidth: mob ? 12 : 16, itemStyle: { color: COLORS.blue, borderRadius: [4, 4, 0, 0] }, data: rows.map((r) => r.bot_return_pct) },
        { name: 'Buy & Hold', type: 'bar', barMaxWidth: mob ? 12 : 16, itemStyle: { color: '#CBD5E1', borderRadius: [4, 4, 0, 0] }, data: rows.map((r) => r.buy_and_hold_pct) },
      ],
    }, true);
  }
}

// --- Tab 4: Trade Audit & CSV Export ---
async function loadTrades() {
  const search = document.getElementById('filter-search')?.value || '';
  const symbol = document.getElementById('filter-symbol')?.value || 'ALL';
  const side = document.getElementById('filter-side')?.value || 'ALL';

  const qs = new URLSearchParams();
  if (search) qs.set('search', search);
  if (symbol !== 'ALL') qs.set('symbol', symbol);
  if (side !== 'ALL') qs.set('side', side);

  const exportBtn = document.getElementById('btn-export-csv');
  if (exportBtn) exportBtn.href = `/api/trades/export.csv?${qs.toString()}`;

  try {
    const data = await apiFetch(`/api/trades?${qs.toString()}`);
    document.getElementById('audit-count-pill').textContent = `${data.count} รายการ`;
    document.getElementById('audit-vol-pill').textContent = `Volume ${fmtUSD(data.summary.total_volume_usd, 0)}`;
    document.getElementById('audit-fee-pill').textContent = `Fees ${fmtUSD(data.summary.total_fees_usd, 2)}`;

    const tbody = document.getElementById('trades-tbody');
    if (!tbody) return;
    if (!data.trades.length) {
      tbody.innerHTML = '<tr><td colspan="9" style="text-align:center; padding:26px; color:var(--text-muted);">ไม่พบรายการเทรดที่ตรงกับเงื่อนไข</td></tr>';
      return;
    }

    tbody.innerHTML = data.trades
      .map(
        (t) => `
        <tr>
          <td class="mono" style="font-size:12px; white-space:nowrap;">${fmtShortTime(t.timestamp)}</td>
          <td><strong style="color:var(--navy);">${escapeHtml(t.symbol)}</strong></td>
          <td><span class="pill ${t.side === 'BUY' ? 'pill-emerald' : 'pill-coral'}">${escapeHtml(t.side)}</span></td>
          <td class="num-right mono">${Number(t.quantity).toFixed(5)}</td>
          <td class="num-right mono">${fmtUSD(t.price)}</td>
          <td class="num-right mono" style="font-weight:700;">${fmtUSD(t.quote_amount)}</td>
          <td class="num-right mono" style="color:var(--text-muted);">${fmtUSD(t.fee, 3)}</td>
          <td style="font-size:12px; max-width:260px;">${escapeHtml(t.reason)}</td>
          <td class="num-right mono" style="font-weight:700; color:var(--navy);">${fmtUSD(t.portfolio_value_after)}</td>
        </tr>`
      )
      .join('');
  } catch (err) {
    showToast('โหลดประวัติเทรดไม่สำเร็จ', err.message, 'coral');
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
    document.getElementById('set-dry-run').checked = Boolean(s.dry_run_lock);
    document.getElementById('set-tg-en').checked = Boolean(s.telegram_enabled);
    document.getElementById('set-dc-en').checked = Boolean(s.discord_enabled);
    document.getElementById('set-wh-en').checked = Boolean(s.webhook_enabled);

    const sec = s.secrets_status || {};
    document.getElementById('set-tg-chat').value = sec.telegram_chat_id || '';
    const bkStat = document.getElementById('status-bk-key');
    if (bkStat) {
      bkStat.textContent = sec.bitkub_api_key_set ? `ตั้งค่าแล้ว (${sec.bitkub_api_key_masked})` : 'ยังไม่ได้ตั้งค่า';
      bkStat.className = `pill ${sec.bitkub_api_key_set ? 'pill-emerald' : 'pill-slate'}`;
    }
    const bnStat = document.getElementById('status-bn-key');
    if (bnStat) {
      bnStat.textContent = sec.binance_api_key_set ? `ตั้งค่าแล้ว (${sec.binance_api_key_masked})` : 'ยังไม่ได้ตั้งค่า';
      bnStat.className = `pill ${sec.binance_api_key_set ? 'pill-emerald' : 'pill-slate'}`;
    }
    const tgStat = document.getElementById('status-tg-token');
    if (tgStat) {
      tgStat.textContent = sec.telegram_bot_token_set ? `ตั้งค่าแล้ว (${sec.telegram_bot_token_masked})` : 'ยังไม่ได้ตั้งค่า';
      tgStat.className = `pill ${sec.telegram_bot_token_set ? 'pill-emerald' : 'pill-slate'}`;
    }
    const dcStat = document.getElementById('status-dc-url');
    if (dcStat) {
      dcStat.textContent = sec.discord_webhook_set ? 'ตั้งค่าแล้ว' : 'ยังไม่ได้ตั้งค่า';
      dcStat.className = `pill ${sec.discord_webhook_set ? 'pill-emerald' : 'pill-slate'}`;
    }
    const whStat = document.getElementById('status-wh-url');
    if (whStat) {
      whStat.textContent = sec.generic_webhook_set ? 'ตั้งค่าแล้ว' : 'ยังไม่ได้ตั้งค่า';
      whStat.className = `pill ${sec.generic_webhook_set ? 'pill-emerald' : 'pill-slate'}`;
    }
  } catch (err) {
    showToast('โหลดการตั้งค่าไม่สำเร็จ', err.message, 'coral');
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
      telegram_chat_id: document.getElementById('set-tg-chat').value || null,
      discord_enabled: document.getElementById('set-dc-en').checked,
      discord_webhook_url: document.getElementById('set-dc-url').value || null,
      webhook_enabled: document.getElementById('set-wh-en').checked,
      generic_webhook_url: document.getElementById('set-wh-url').value || null,
      notify_on_trade: true,
    };
    await apiFetch('/api/settings', { method: 'PUT', body: JSON.stringify(payload) });
    // Clear sensitive inputs after saving
    ['set-bk-key', 'set-bk-secret', 'set-bn-key', 'set-bn-secret', 'set-tg-token', 'set-dc-url', 'set-wh-url'].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.value = '';
    });
    await loadSettings();
    showToast('บันทึกการตั้งค่าแล้ว', 'คีย์ทั้งหมดถูกเก็บลงไฟล์ .env ในเครื่องของคุณอย่างปลอดภัย', 'emerald');
  } catch (err) {
    showToast('บันทึกไม่สำเร็จ', err.message, 'coral');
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
    showToast(
      dryRun ? 'พรีวิวแจ้งเตือนสำเร็จ (Dry-Run)' : 'ส่งแจ้งเตือนทดสอบแล้ว',
      `ตรวจสอบผลลัพธ์ ${res.results.length} ช่องทางด้านล่าง`,
      'emerald'
    );
  } catch (err) {
    showToast('ทดสอบแจ้งเตือนไม่สำเร็จ', err.message, 'coral');
  }
}

// --- Real-Time WebSocket Stream ---
function connectWebSocket() {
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
            `🤖 ${first.side} ${first.symbol} (${fmtUSD(first.quote_amount)})`,
            first.reason,
            first.side === 'BUY' ? 'emerald' : 'amber'
          );
          if (state.activeTab === 'trades') {
            loadTrades();
          }
        }
      } catch (_) {}
    };
    ws.onclose = () => {
      clearTimeout(state.wsRetryTimer);
      state.wsRetryTimer = setTimeout(connectWebSocket, 3500);
    };
    ws.onerror = () => {
      ws.close();
    };
  } catch (_) {}
}

// --- Boot Application ---
async function initApp() {
  try {
    const status = await apiFetch('/api/status');
    applyStatus(status);
    syncConfigInputs(status.config);
  } catch (err) {
    showToast('เชื่อมต่อ Backend ไม่สำเร็จ', err.message, 'coral');
  }

  await Promise.all([loadAnalytics(), loadLivePrices()]);
  connectWebSocket();

  // Refresh public tickers every 30 seconds
  setInterval(loadLivePrices, 30000);
}

document.addEventListener('DOMContentLoaded', initApp);
