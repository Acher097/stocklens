import {setRows,visibleRows} from './chart.js';

const $ = id=>document.getElementById(id);
const icons = {
  search:'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0m-2 6 6 6',
  enter:'M20 5v10H4m5-5-5 5 5 5', info:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9v.4',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  star:'m12 2 3.1 6.4 7 1-5.1 5 1.2 7-6.2-3.3-6.2 3.3 1.2-7-5.1-5 7-1Z',
  refresh:'M21 3v6h-6M3 21v-6h6M5 8a8 8 0 0 1 15-1l1 2M3 15l1 2a8 8 0 0 0 15-1',
  expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
  move:'M2 12h20M6 8l-4 4 4 4m12-8 4 4-4 4',
  bookmark:'M5 4a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v17l-7-5-7 5Z',
  plus:'M4 12h16m-8-8v16', stats:'M4 19v-6m5 6V5m6 14V9m5 10V3',
  link:'M5 19 19 5M6 5h13v13',close:'M5 5l14 14M5 19 19 5'
};
document.querySelectorAll('[data-icon]').forEach(i=>{
  i.innerHTML = `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${icons[i.dataset.icon]}"/></svg>`;
});
const names = {'600519':'贵州茅台','300750':'宁德时代','000001':'平安银行','002594':'比亚迪','688981':'中芯国际',
  '600000':'浦发银行','601318':'中国平安','600036':'招商银行','600900':'长江电力','000858':'五粮液',
  '000333':'美的集团','601012':'隆基绿能','300059':'东方财富','600030':'中信证券','000651':'格力电器','920001':'纬达光电'};
const quotes = new Map();
let focus = null, request = 0, activeController, adding = false;
let favorites = ['600519','300750','000001','002594','688981','600000'];
try {
  const local = JSON.parse(localStorage.getItem('stocklens-favorites'));
  if(Array.isArray(local)) favorites = [...new Set(local.filter(x=>/^\d{6}$/.test(x)))].slice(0,18);
} catch {}
const tone = x=>x>0?'up':x<0?'down':'';
const fmt = x=>x==null?'—':x.toFixed(2);
const signed = x=>(x>0?'+':'')+fmt(x);
const percent = x=>x==null?'—':signed(x)+'%';
function assign(id,text,color=0) {
  const el = $(id);
  el.textContent = text;
  el.classList.toggle('up',color>0);
  el.classList.toggle('down',color<0);
}
function message(text='') {
  $('notice').hidden = !text;
  $('notice').textContent = text;
}
function drawHeader(data) {
  const last = data.rows.at(-1), prev = last.prev_close;
  document.title = data.name+' '+data.code+' · 股语 StockLens';
  assign('name',data.name);
  assign('code',data.exchange+' '+data.code);
  assign('price',fmt(last.close),last.change);
  assign('pct',percent(last.pct),last.change);
  assign('change',signed(last.change),last.change);
  for(const field of ['open','high','low']) assign(field,fmt(last[field]),prev ? last[field]-prev : 0);
  assign('previous',fmt(prev));
  assign('vol',last.volume >= 1e8 ? fmt(last.volume/1e8)+'亿股' : fmt(last.volume/1e4)+'万股');
  assign('amp',prev ? fmt((last.high-last.low)/prev*100)+'%' : '—');
  assign('day',last.date);
  const stale = ['snapshot','stale'].includes(data.state);
  $('provider').closest('.source').classList.toggle('caution',stale);
  $('provider').title = '采集时间 '+new Date(data.fetched_at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})+' 北京时间';
  assign('provider',data.source+' · '+(stale?'历史快照':'日线')+' · 不复权');
  if (stale) message('行情源暂时不可用，当前展示截至 '+last.date+' 的历史快照。');
  else if(data.rows.length<20) message('该股票仅返回 '+data.rows.length+' 条日线，数据不足的指标暂时留空。');
  $('news').href = 'news.html?code='+data.code;
  $('analysis').href = 'analysis.html?code='+data.code;
  $('export').disabled = $('star').disabled = false;
  $('waiting').hidden = true;
}
function spark(data) {
  const prices = data.rows.slice(-20).map(d=>d.close);
  const min = Math.min(...prices), delta = Math.max(...prices)-min;
  const path = prices.map((v,i)=>(i?'L':'M')+(i*70/Math.max(1,prices.length-1)).toFixed(1)+' '+(delta?24-21*(v-min)/delta:13).toFixed(1)).join(' ');
  const id = 'g'+data.code;
  return `<svg aria-hidden="true" viewBox="0 0 70 28" preserveAspectRatio="none" class="${tone(data.rows.at(-1).pct)}">
    <defs><linearGradient id="${id}" x2="0" y2="100%"><stop stop-color="currentColor" stop-opacity=".3"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
    <path d="${path} L70 28H0Z" fill="url(#${id})"/><path d="${path}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
}
function renderList() {
  const starred = favorites.includes(focus?.code);
  $('star').setAttribute('aria-pressed',String(starred));
  $('star').title = starred ? '移出自选' : '加入自选';
  $('star').setAttribute('aria-label',$('star').title);
  assign('count',favorites.length);
  const list = $('list');
  list.replaceChildren();
  if (!favorites.length) list.innerHTML = '<p>点股票名称旁的星标添加自选股。</p>';
  for(const code of favorites) {
    const data = quotes.get(code), last = data?.rows.at(-1);
    const b = document.createElement('button');
    b.className = 'watchrow'+(code===focus?.code?' active':'');
    b.dataset.code = code;
    b.innerHTML = '<span><span></span><small></small></span>'+(data?spark(data):'<span></span>')+
      '<span>'+fmt(last?.close)+'</span><span class="badge '+tone(last?.pct)+'">'+percent(last?.pct)+'</span>';
    b.querySelector('span span').textContent = data?.name ?? names[code] ?? code;
    const old = ['snapshot','stale'].includes(data?.state);
    b.querySelector('small').textContent = code+(old?' 快照':'');
    b.title = last ? last.date+' · '+data.source+(old?' 历史快照':'') : '点击查询 '+code;
    b.onclick = ()=>load(code);
    list.append(b);
  }
}
function favorite(code) {
  if(favorites.includes(code)) favorites = favorites.filter(c=>c!==code);
  else if (favorites.length<18) favorites.unshift(code);
  else return message('已添加 18 只股票，请先移除一只。');
  try { localStorage.setItem('stocklens-favorites',JSON.stringify(favorites)); } catch {}
  renderList();
}
async function api(code, params, signal) {
  const res = await fetch('/api/market/'+encodeURIComponent(code)+'?'+params,{signal,cache:'no-store'});
  if(!res.ok) {
    const error = await res.json().catch(()=>({}));
    throw Error(typeof error.detail === 'string'?error.detail:'行情请求失败，请稍后重试。');
  }
  return res.json();
}
async function load(code,refresh=false,save=false) {
  const turn = ++request;
  activeController?.abort();
  activeController = new AbortController();
  $('choices').hidden = true;
  $('refresh').disabled = true;
  message(focus ? '正在读取 '+code+' 的日线…':'');
  try {
    const data = await api(code,'refresh='+refresh,activeController.signal);
    if (request!==turn) return;
    focus = data;
    quotes.set(data.code,data);
    names[data.code] = data.name;

    history.replaceState(null,'','?code='+data.code);
    $('ticker').value = '';
    $('ticker').blur();
    message();
    drawHeader(data);
    if (save && !favorites.includes(data.code)) favorite(data.code);
    renderList();
    setRows(data.rows);
  } catch(e) {
    if (request!==turn) return;
    const hint = e instanceof TypeError ? '无法连接行情服务，请检查网络后刷新。' : e.message;
    message(hint+(focus?' 仍显示 '+focus.name+' 的数据。':''));
    if(!focus) $('waiting').textContent = '暂无行情，请重新查询。';
  } finally {
    if(turn===request) $('refresh').disabled = false;
  }
}
function suggest() {
  const query = $('ticker').value.trim();
  const box = $('choices');
  box.replaceChildren();
  for(const [code,name] of Object.entries(names).filter(([c,n])=>c.includes(query)||n.includes(query)).slice(0,7)) {
    const b = document.createElement('button');
    b.type='button';
    b.textContent=name;
    const tag = document.createElement('small');
    tag.textContent=(adding?'＋ ':'')+code;
    b.append(tag);
    b.onclick=()=>{load(code,false,adding);endSearch();};
    box.append(b);
  }
  box.hidden = !box.childElementCount;
}
function endSearch() {
  $('choices').hidden = true;
  adding = false;
  $('ticker').placeholder='搜索代码 / 常用股名称';
}
$('ticker').oninput = $('ticker').onfocus = suggest;
$('ticker').onkeydown=e=>{if(e.key==='Escape'){endSearch();$('ticker').blur();}};
$('add').onclick=()=>{
  adding=true;
  $('ticker').value='';
  $('ticker').placeholder='输入代码，回车加入自选';
  $('ticker').focus();
  suggest();
};
document.addEventListener('click',e=>{ if (!e.target.closest('#search,#add')) endSearch(); });
$('search').onsubmit=e=>{
  e.preventDefault();
  const query = $('ticker').value.trim();
  const code = Object.keys(names).find(k=>names[k]===query) || query;
  if (!/^(?:(?:sh|sz|bj))?\d{6}(?:\.(?:sh|sz|bj))?$/i.test(code)) {
    endSearch();
    return message('请输入六位 A 股代码，或选择下拉列表中的常用股票。');
  }
  load(code,false,adding);
  endSearch();
};
$('star').onclick=()=>favorite(focus.code);
$('refresh').onclick=()=>load(focus?.code||'600519',true);
$('help').onclick=()=>$('guide').showModal();
$('close').onclick=()=>$('guide').close();
$('export').onclick=()=>{
  const data = visibleRows();
  const fields = ['date','open','high','low','close','volume','pct','ma5','ma10','boll_upper','boll_mid','boll_lower','dif','dea','macd','volume_ratio','spike'];
  const csv = ['股票代码,来源,日期,开盘,最高,最低,收盘,成交量(股),涨跌幅(%),MA5,MA10,BOLL上轨,BOLL中轨,BOLL下轨,DIF,DEA,MACD,相对前5日均量,异常放量',
    ...data.map(d=>[focus.exchange+focus.code,focus.source,...fields.map(k=>d[k])].join(','))].join('\r\n');
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}));
  link.download = 'StockLens_'+focus.code+'_'+data[0].date+'_'+data.at(-1).date+'.csv';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
};

renderList();
const initial = new URLSearchParams(location.search).get('code');
await load(/^\d{6}$/.test(initial)?initial:'600519');
const queue = favorites.filter(c=>c!==focus?.code);
async function watchWorker() {
  while(queue.length) {
    const code = queue.shift();
    try {
      const data = await api(code,'summary=true');
      if(code!==focus?.code) quotes.set(code,data);
      names[code]=data.name;
      renderList();
    } catch { /* A failed watch row remains clickable for a direct query. */ }
  }
}
await Promise.all([watchWorker(),watchWorker()]);
