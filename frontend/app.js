const $ = id => document.getElementById(id);
const apiBase = window.STOCKLENS_API_BASE.replace(/\/$/, '');
let current = null, activeCode = '600519', period = 30, filter = '全部', requestSequence = 0, controller;
const number = (n, digits = 2) => Number(n).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
const signed = n => (n > 0 ? '+' : '') + number(n);
const NS = 'http://www.w3.org/2000/svg';
function svg(tag, attrs = {}, text = '') { const e = document.createElementNS(NS, tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); if (text) e.textContent = text; return e; }
async function request(path, signal) {
  const response = await fetch(apiBase + path, { signal });
  if (!response.ok) {
    let message = '查询失败，请稍后重试。';
    try { const data = await response.json(); if (typeof data.detail === 'string') message = data.detail; } catch {}
    throw new Error(message);
  }
  return response.json();
}
async function loadStock(code, desiredPeriod = period) {
  const seq = ++requestSequence;
  controller?.abort(); controller = new AbortController();
  const ownController = controller;
  const timer = setTimeout(() => ownController.abort(), 10000);
  $('error').hidden = true;
  $('research').setAttribute('aria-busy', 'true'); $('search-button').disabled = true;
  $('search-button').textContent = '正在查询…';
  try {
    const data = await request(`/api/stocks/${encodeURIComponent(code)}?period=${desiredPeriod}`, ownController.signal);
    if (seq !== requestSequence) return;
    current = data; activeCode = data.stock.code; period = desiredPeriod;
    $('stock-input').value = activeCode;
    $('connection').textContent = '● 服务已连接';
    render();
  } catch (e) {
    if (seq !== requestSequence) return;
    $('error').textContent = (e.name === 'AbortError' ? '请求超时，请检查服务是否启动后重试。' : e instanceof TypeError ? '无法连接后端，请检查服务是否启动。' : e.message) + (current ? ' 下方保留上次成功查询的数据。' : '');
    $('error').hidden = false;
  } finally {
    clearTimeout(timer);
    if (seq === requestSequence) {
      $('research').setAttribute('aria-busy', 'false'); $('search-button').disabled = false;
      $('search-button').innerHTML = '开始研究 <span>↗</span>';
    }
  }
}
function render() {
  const { stock, quote, meta } = current;
  document.title = `${stock.name} · 股语 StockLens`;
  $('stock-name').textContent = stock.name; $('stock-icon').textContent = stock.name[0];
  $('stock-code').textContent = `${stock.market} · ${stock.code}`; $('stock-sector').textContent = stock.sector;
  $('price').textContent = number(quote.price); $('change').textContent = `${signed(quote.change)}  /  ${signed(quote.change_pct)}%  较上一样本日`;
  $('change').className = quote.change >= 0 ? 'positive' : 'negative';
  $('volume').textContent = number(quote.volume / 10000) + ' 万';
  $('high').textContent = number(quote.period_high); $('low').textContent = number(quote.period_low);
  $('range-high').textContent = $('range-low').textContent = `最近 ${meta.period} 个样本日 · 收盘价`;
  $('snapshot-date').textContent = `样本快照 ${meta.as_of}`;
  document.querySelectorAll('[data-period]').forEach(b => { const active = Number(b.dataset.period) === period; b.classList.toggle('active', active); b.setAttribute('aria-pressed', active); });
  document.querySelectorAll('[data-code]').forEach(b => b.classList.toggle('active', b.dataset.code === activeCode));
  renderChart(); renderNews();
}
function renderChart() {
  const chart = $('price-chart'), rows = current.history;
  chart.replaceChildren(); $('chart-tooltip').hidden = true;
  const low = Math.min(...rows.map(r => r.close)), high = Math.max(...rows.map(r => r.close));
  const padding = Math.max((high - low) * .2, high * .003), min = low - padding, max = high + padding;
  const left = 12, right = 687, top = 20, bottom = 248;
  const x = i => left + i / (rows.length - 1) * (right - left), y = v => bottom - (v - min) / (max - min) * (bottom - top);
  const defs = svg('defs'), gradient = svg('linearGradient', { id: 'area', x1: 0, y1: 0, x2: 0, y2: 1 });
  gradient.append(svg('stop', { offset: '0%', 'stop-color': '#b6d7a6', 'stop-opacity': '.2' }), svg('stop', { offset: '100%', 'stop-color': '#b6d7a6', 'stop-opacity': '0' }));
  defs.append(gradient); chart.append(defs);
  for (let i = 0; i <= 4; i++) {
    const value = min + (max - min) * i / 4, yy = y(value);
    chart.append(svg('line', { x1: left, x2: right, y1: yy, y2: yy, stroke: '#2c3540', 'stroke-dasharray': '3 5', 'stroke-width': '.7' }), svg('text', { x: 703, y: yy + 4 }, number(value)));
  }
  const points = rows.map((r, i) => `${x(i)},${y(r.close)}`);
  chart.append(svg('path', { d: `M${left},${bottom} L${points.join(' L')} L${right},${bottom} Z`, fill: 'url(#area)' }), svg('path', { d: 'M' + points.join(' L'), fill: 'none', stroke: '#b6d7a6', 'stroke-width': '2', 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
  for (let i = 0; i < 4; i++) {
    const index = Math.round(i * (rows.length - 1) / 3);
    chart.append(svg('text', { x: x(index), y: 276, 'text-anchor': i === 0 ? 'start' : i === 3 ? 'end' : 'middle' }, rows[index].date.slice(5)));
  }
  const end = rows.at(-1);
  chart.append(svg('circle', { cx: right, cy: y(end.close), r: 4, fill: '#b6d7a6', stroke: '#171d24', 'stroke-width': 2 }));
  const cursor = svg('line', { y1: top, y2: bottom, stroke: '#b6d7a6', 'stroke-dasharray': '4 4', opacity: 0 });
  chart.append(cursor);
  chart.onpointermove = e => {
    const rect = chart.getBoundingClientRect(), px = (e.clientX - rect.left) / rect.width * 760;
    const i = Math.max(0, Math.min(rows.length - 1, Math.round((px - left) / (right - left) * (rows.length - 1))));
    cursor.setAttribute('x1', x(i)); cursor.setAttribute('x2', x(i)); cursor.setAttribute('opacity', 1);
    $('chart-tooltip').hidden = false; $('chart-tooltip').textContent = `${rows[i].date} / ¥ ${number(rows[i].close)}`;
  };
  chart.onpointerleave = () => { $('chart-tooltip').hidden = true; cursor.setAttribute('opacity', 0); };
  $('chart-dates').textContent = rows[0].date + ' — ' + end.date;
  const change = (end.close / rows[0].close - 1) * 100;
  $('chart-return').textContent = `区间变化 ${signed(change)}%`; $('chart-return').className = change >= 0 ? 'positive' : 'negative';
  chart.setAttribute('aria-label', `${current.stock.name}最近${period}个模拟样本日收盘价，最低${number(low)}元，最高${number(high)}元`);
}
function renderNews() {
  const list = $('news-list'); list.replaceChildren();
  const items = current.news.filter(n => filter === '全部' || n.category === filter);
  $('news-count').textContent = `${items.length} 条样本`;
  for (const n of items) {
    const article = document.createElement('article'); article.className = 'news-item'; article.tabIndex = 0; article.setAttribute('role', 'button'); article.setAttribute('aria-label', '阅读：' + n.title);
    const date = document.createElement('div'); date.className = 'news-date'; date.textContent = n.published_at.slice(0, 10); const time = document.createElement('small'); time.textContent = n.published_at.slice(11); date.append(time);
    const content = document.createElement('div'), heading = document.createElement('h4'), body = document.createElement('p'), tags = document.createElement('div'), category = document.createElement('b'), source = document.createElement('span');
    heading.textContent = n.title; body.className = 'news-description'; body.textContent = n.body; tags.className = 'news-tags'; category.textContent = n.category; source.textContent = n.source; tags.append(category, source); content.append(heading, body, tags);
    const arrow = document.createElement('span'); arrow.className = 'news-arrow'; arrow.textContent = '↗'; article.append(date, content, arrow);
    const open = () => { $('dialog-title').textContent = n.title; $('dialog-meta').textContent = `${n.published_at} / ${n.source}`; $('dialog-body').textContent = n.body; $('news-dialog').showModal(); };
    article.onclick = open; article.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } }; list.append(article);
  }
}
$('search-form').onsubmit = e => { e.preventDefault(); const code = $('stock-input').value.trim().toUpperCase(); if (!code) { $('error').textContent = '请先输入股票代码。'; $('error').hidden = false; return; } loadStock(code); };
document.querySelectorAll('[data-period]').forEach(b => b.onclick = () => loadStock(activeCode, Number(b.dataset.period)));
document.querySelectorAll('[data-filter]').forEach(b => b.onclick = () => { filter = b.dataset.filter; document.querySelectorAll('[data-filter]').forEach(x => { const active = x === b; x.classList.toggle('active', active); x.setAttribute('aria-pressed', active); }); if (current) renderNews(); });
$('close-dialog').onclick = () => $('news-dialog').close();
$('download').onclick = () => { if (!current) return; const text = '\ufeffcode,date,close_CNY,volume_shares,data_mode\r\n' + current.history.map(r => `${current.stock.code},${r.date},${r.close},${r.volume},mock`).join('\r\n'); const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' })); const link = document.createElement('a'); link.href = url; link.download = `StockLens_${activeCode}_${period}days_MOCK.csv`; link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); };
async function init() {
  try {
    const data = await request('/api/stocks', AbortSignal.timeout(10000));
    data.items.forEach(s => { const b = document.createElement('button'); b.type = 'button'; b.textContent = `${s.name} ${s.code}`; b.dataset.code = s.code; b.onclick = () => loadStock(s.code); $('quick-stocks').append(b); });
    await loadStock(activeCode);
  } catch { $('connection').textContent = '● 服务未连接'; $('error').textContent = '无法连接后端。请启动 FastAPI 服务后刷新页面。'; $('error').hidden = false; $('research').setAttribute('aria-busy', 'false'); }
}
init();
