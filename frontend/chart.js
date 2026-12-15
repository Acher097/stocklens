const $ = id => document.getElementById(id);
const rise = '#ff6577', fall = '#20cda0', flat = '#9aaac2', gold = '#ffc467';
const tint = d => d.close > d.open ? rise : d.close < d.open ? fall : flat;
const price = v => v == null ? '—' : v.toFixed(2);
const shares = v => v >= 1e8 ? (v/1e8).toFixed(2)+'亿' : v >= 1e4 ? (v/1e4).toFixed(2)+'万' : String(v);
const lines = [
  ['ma5','MA5',gold], ['ma10','MA10','#bd98ff'],
  ['boll_upper','上轨','#62b7ff'], ['boll_mid','中轨','#8aa4d3'], ['boll_lower','下轨','#62b7ff']
];
const chart = echarts.init($('chart'), null, {renderer:'canvas'});
let rows = [], left = 0, right = 0, days = 60;
const display = {ma:true, boll:true, macd:false, spike:true};
const colored = (label,value,color) => `<span style="color:${color}">${label} &nbsp;${value}</span>`;
const activeLines = () => lines.filter(([key]) => key.startsWith('ma') ? display.ma : display.boll);

function legends(d) {
  $('legend').innerHTML = activeLines().map(([key, label, color]) =>
    colored(label === '上轨' ? 'BOLL(20,2) 上轨' : label, price(d[key]), color)).join('') || '价格 · 元';
  $('volLabel').innerHTML = '<strong>成交量</strong>' + colored('',shares(d.volume)+'股',tint(d)) +
    (display.spike ? '<span><em></em>异常放量</span>' : '');
  $('macdLabel').hidden = !display.macd;
  if (display.macd) $('macdLabel').innerHTML = '<strong>MACD</strong>' +
    colored('DIF',d.dif.toFixed(3),gold) + colored('DEA',d.dea.toFixed(3),'#bd98ff') +
    colored('柱',d.macd.toFixed(3),d.macd>=0?rise:fall);
}

function stats() {
  const visible = rows.slice(left, right + 1), last = visible.at(-1);
  const hi = Math.max(...visible.map(d=>d.high)), lo = Math.min(...visible.map(d=>d.low));
  const base = visible[0].prev_close ?? visible[0].open;
  const pct = 100*(last.close/base - 1);
  $('period').textContent = visible.length+' 个交易日';
  $('dates').textContent = visible[0].date+'  —  '+last.date;
  $('top').textContent = price(hi);
  $('bottom').textContent = price(lo);
  $('track').firstElementChild.style.left = (hi === lo ? 50 : 100*(last.close-lo)/(hi-lo))+'%';
  $('return').textContent = (pct>0?'+':'') + pct.toFixed(2)+'%';
  $('return').className = pct > 0 ? 'up' : pct < 0 ? 'down' : '';
  $('avg').textContent = shares(Math.round(visible.reduce((s,d)=>s+d.volume,0)/visible.length))+'股';
  $('spikes').textContent = visible.filter(d=>d.spike).length+' 次';
  document.querySelectorAll('[data-days]').forEach(b=>{
    b.setAttribute('aria-pressed',String(days === Number(b.dataset.days)));
  });
  legends(last);
}

function tip(items) {
  const d = rows[items[0]?.dataIndex];
  if (!d) return '';
  legends(d);
  const color = d.pct > 0 ? rise : d.pct < 0 ? fall : flat;
  const fields = [['开盘',price(d.open)],['收盘',price(d.close)],['最高',price(d.high)],['最低',price(d.low)],
    ['成交量',shares(d.volume)+'股'],['较前 5 日均量',d.volume_ratio == null ? '—' : price(d.volume_ratio)+' 倍']];
  return '<b>'+d.date+'</b>　'+colored('',d.pct == null ? '—' : (d.pct>0?'+':'')+price(d.pct)+'%',color) +
    fields.map(([label,v])=>'<div style="display:flex;justify-content:space-between;gap:20px"><span style="color:#a0b3ce">'+label+'</span><b>'+v+'</b></div>').join('') +
    (d.spike && display.spike ? '<div style="color:'+gold+'">◆ 异常放量</div>' : '');
}

function geometry() {
  const height = chart.getHeight(), mobile = chart.getWidth() < 570;
  const end = height - 66, gap = 38, start = 14;
  const aux = Math.round((end-start-(display.macd?2:1)*gap)*(display.macd ? .225 : .24));
  const main = end-start-(display.macd?2:1)*(gap+aux);
  const grid = (top,h) => ({top,height:h,left:mobile?12:20,right:mobile?67:77,outerBoundsMode:'none'});
  const grids = [grid(start,main),grid(start+main+gap,aux)];
  if (display.macd) grids.push(grid(end-aux,aux));
  $('volLabel').style.top = grids[1].top-29+'px';
  if (display.macd) $('macdLabel').style.top = grids[2].top-29+'px';
  return grids;
}

function paint() {
  if (!rows.length) return;
  stats();
  const grids = geometry(), indexes = grids.map((_,i)=>i);
  const dates = rows.map(d=>d.date), mobile = chart.getWidth()<570;
  const axis = {color:'#90a4bf',fontSize:11,margin:10,hideOverlap:true};
  const split = {lineStyle:{color:'#243247',type:'dashed',opacity:.85}};
  const xAxis = indexes.map(i=>({
    gridIndex:i, type:'category', data:dates, boundaryGap:true, axisTick:{show:false},
    axisLine:{onZero:false,lineStyle:{color:'#2b3b52'}}, splitLine:{...split,show:true},
    axisLabel:{...axis,show:i===indexes.at(-1),formatter:v=>mobile?v.slice(5):v,showMinLabel:true,showMaxLabel:true,
      alignMinLabel:'left', alignMaxLabel:'right'},
    axisPointer:{show:true,snap:true,label:{show:i===indexes.at(-1)}}
  }));
  const yAxis = indexes.map(i=>({
    type:'value',gridIndex:i,scale:i!==1,position:'right',splitNumber:i===0?5:2,
    ...(i===1?{min:0,max:v=>Math.max(1,Math.ceil(v.max*1.24))}:{}),
    axisLabel:{...axis,formatter:v=>i===1?shares(v).replace(/\.00(?=[万亿])/,''):v.toFixed(2)},splitLine:split,
    axisPointer:{label:{formatter:p=>i===1?shares(Math.round(p.value)):price(p.value)}}
  }));
  const overlay = ([key,name,color],i=0) => ({
    name, type:'line', xAxisIndex:i, yAxisIndex:i, symbol:'none', showSymbol:false,
    data:rows.map(d=>d[key]), silent:true, lineStyle:{width:key.startsWith('boll')?1.15:1.6,
      color,opacity:key.startsWith('boll') ? .8 : 1,type:key==='boll_mid'?'dashed':'solid'}, itemStyle:{color}
  });
  const series = [
    {name:'日 K',type:'candlestick',data:rows.map(d=>[d.open,d.close,d.low,d.high]),
      barMaxWidth:28, itemStyle:{color:rise,color0:fall,borderColor:rise,borderColor0:fall,borderColorDoji:flat},
      emphasis:{disabled:true}},
    ...activeLines().map(line=>overlay(line)),
    {name:'成交量',type:'bar',xAxisIndex:1,yAxisIndex:1,barWidth:'58%',barMaxWidth:28,
      data:rows.map(d=>({value:d.volume,itemStyle:{color:tint(d),opacity:.82,borderRadius:[1,1,0,0]}}))}
  ];
  if (display.spike) series.push({name:'异常放量',type:'scatter',xAxisIndex:1,yAxisIndex:1,
    itemStyle:{color:gold,opacity:1},symbol:'diamond',symbolSize:8,symbolOffset:[0,-7],silent:true,
    data:rows.map(d=>d.spike?d.volume:null)});
  if (display.macd) series.push(
    {name:'MACD',type:'bar',xAxisIndex:2,yAxisIndex:2,barWidth:'50%',
      data:rows.map(d=>({value:d.macd,itemStyle:{color:d.macd>=0?rise:fall}}))},
    overlay(['dif','DIF',gold],2),overlay(['dea','DEA','#bd98ff'],2));
  const zoom = {xAxisIndex:indexes,startValue:left,endValue:right,minValueSpan:Math.min(6,rows.length-1),filterMode:'filter'};
  chart.setOption({
    animation:false, grid:grids,xAxis,yAxis,series,
    axisPointer:{link:[{xAxisIndex:'all'}],lineStyle:{color:'#a8bcd7',type:'dashed'},label:{backgroundColor:'#345075',fontSize:11}},
    tooltip:{trigger:'axis',axisPointer:{type:'cross',crossStyle:{color:'#849cbf'}},confine:true,
      backgroundColor:'rgba(15,25,42,.97)',borderColor:'#384f70',textStyle:{fontSize:12,color:'#e6eefc'},
      transitionDuration:0,padding:[10,14],formatter:tip,
      position:(point,items,el,rect,size)=>[point[0]>size.viewSize[0]/2?10:size.viewSize[0]-size.contentSize[0]-12,12]},
    dataZoom:[
      {...zoom,type:'inside',preventDefaultMouseMove:true},
      {...zoom,type:'slider',bottom:2,height:26,left:mobile?12:20,right:mobile?16:23,
        showDetail:false,brushSelect:false,showDataShadow:true,handleSize:'100%',backgroundColor:'#131f30',
        borderColor:'#27374f',dataBackground:{lineStyle:{color:'#688bb6'},areaStyle:{color:'#243b5b'}},
        selectedDataBackground:{lineStyle:{color:'#79bcff'},areaStyle:{color:'#2860a7'}},
        handleStyle:{color:'#70adff',borderColor:'#80baff'},fillerColor:'rgba(56,135,255,.19)'}
    ]}, {notMerge:true});
}

export function setRows(next) {
  rows = next;
  days ??= 60;
  left = days ? Math.max(0,rows.length-days) : 0;
  right = rows.length-1;
  paint();
}

export const visibleRows = () => rows.slice(left,right+1);
chart.on('datazoom',()=>{
  const zoom = chart.getOption().dataZoom[0];
  left = Math.round((rows.length-1)*zoom.start/100);
  right = Math.round((rows.length-1)*zoom.end/100);
  days = right === rows.length-1 ? (left === 0 ? 0 : right-left+1) : null;
  stats();
});
chart.getZr().on('globalout',()=>{ if(rows.length) legends(rows[right]); });
document.querySelectorAll('[data-days]').forEach(b=>b.onclick=()=>{
  days = Number(b.dataset.days);
  if (rows.length) setRows(rows);
});
document.querySelectorAll('[data-toggle]').forEach(b=>b.onclick=()=>{
  const key = b.dataset.toggle;
  display[key] = !display[key];
  b.setAttribute('aria-pressed',String(display[key]));
  paint();
});
$('expand').onclick=()=>{
  const big = $('plot').classList.toggle('enlarged');
  $('expand').title = big ? '还原图表 (Esc)' : '展开图表';
  $('expand').setAttribute('aria-label',$('expand').title);
};
document.addEventListener('keydown',e=>{
  if (e.key==='Escape' && $('plot').classList.contains('enlarged')) $('expand').click();
});
new ResizeObserver(()=>{
  chart.resize();
  if (rows.length) paint();
}).observe($('chart'));
