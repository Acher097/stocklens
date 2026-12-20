'use strict';
const $ = id => document.getElementById(id);
const escapeText = s=>String(s??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const fixed = (x,n=2) => x==null?'—':x.toFixed(n);
const signed = (x,n=1) => x==null?'—':(x>0?'+':'')+fixed(x,n);
const percent = x=>signed(x,2)+'%';
const short = s=>s.slice(5,10).replace('-','/');
const stamp = s=>short(s)+' '+s.slice(11,16);
const tone = n=>n==null?'dim':n>0?'pos':n<0?'neg':'';
const score = (x,n=1)=>'<b class="'+tone(x)+'">'+signed(x,n)+'</b>';
const localTime = s=>new Date(s).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}).replaceAll('/','-');
const label = v=>v>=10?'偏强':v<=-10?'偏弱':'中性';
const modeName = d=>({sample:'冻结样本',online:'在线检索',batch:'历史批次 #'+d.batch_id})[d.mode];
const safeLink = (url,text)=>/^https?:\/\//i.test(url)?'<a target="_blank" rel="noopener noreferrer" href="'+escapeText(url)+'">'+escapeText(text)+'</a>':escapeText(text);
const truncate = (s,n)=>s.length>n?s.slice(0,n-1)+'…':s;
const head=(n,title)=>'<div class="sheethead"><div><i class="symbol"></i> 股语 <strong>StockLens</strong></div><span>0'+n+' / 03　 '+title+'</span></div>';
const foot=(d,n)=>'<div class="sheetfoot"><span>'+escapeText(d.name)+'　'+d.exchange+' '+d.code+'　 /　'+d.start+' 至 '+d.end+'</span><span>仅供课程研究　 ·　'+n+' / 3</span></div>';
const title=(no,name)=>'<h2><i>'+no+'</i>'+name+'</h2>';
const metric=(name,x,extra)=>'<div><small>'+name+'</small><b>'+x+'</b><span>'+extra+'</span></div>';
const lineKey=(color,name)=>'<span class="key" style="--line:'+color+'">'+name+'</span>';
const warning = d=>['stale','snapshot'].includes(d.market_state)?' · 行情使用历史快照':'';
let current=null;

function chart(days) {
  const colors=['#bd6918','#098779','#2851c8'];
  const names=['场外文本 T','场内盘面 M','综合分 F'];
  const keys=['text','tape','fusion'];
  const cap=Math.max(40,Math.ceil(Math.max(...days.flatMap(d=>keys.map(k=>Math.abs(d[k]||0))))/20)*20);
  const y=x=>98-x*78/cap, x=i=>65+i*143;
  let s='<svg viewBox="0 0 686 206" role="img" aria-label="逐日文本、盘面和综合分走势">';
  for(const v of [cap,cap/2,0,-cap/2,-cap]) {
    s+='<line x1="40" x2="667" y1="'+y(v)+'" y2="'+y(v)+'" stroke="'+(v===0?'#a1b1c6':'#e0e5ef')+'" stroke-dasharray="'+(v===0?'0':'3 3')+'"/><text x="30" y="'+(y(v)+4)+'" text-anchor="end">'+signed(v,0)+'</text>';
  }
  days.forEach((d,i)=>{s+='<text x="'+x(i)+'" y="199" text-anchor="middle">'+short(d.date)+'</text>';});
  keys.forEach((k,j)=>{
    days.forEach((d,i)=>{
      if(d[k]==null)return;
      if(i && days[i-1][k]!=null) s+='<line x1="'+x(i-1)+'" y1="'+y(days[i-1][k])+'" x2="'+x(i)+'" y2="'+y(d[k])+'" stroke="'+colors[j]+'" stroke-width="'+(j===2?3:1.9)+'"/>';
      s+='<circle cx="'+x(i)+'" cy="'+y(d[k])+'" r="'+(j===2?4.7:3.5)+'" fill="'+colors[j]+'" stroke="white" stroke-width="1.5"/>';
    });
  });
  return '<div class="keys">'+names.map((name,i)=>lineKey(colors[i],name)).join('')+'</div><div class="graph">'+s+'</svg></div>';
}

function overview(d) {
  const s=d.summary, c=d.counts, last=d.days.at(-1).bar;
  const rows=d.days.map(day=>{
    const b=day.bar;
    return '<tr><td>'+short(day.date)+'</td><td>'+day.count+' / '+day.matched+'</td><td>'+fixed(b.open)+'</td><td>'+fixed(b.close)+'</td><td>'+percent(day.move)+'</td><td>'+fixed(b.ma5)+'</td><td>'+fixed(b.macd)+'</td><td>'+fixed(b.volume_ratio)+'</td><td>'+signed(day.text)+'</td><td>'+signed(day.tape)+'</td><td>'+score(day.fusion)+'</td></tr>';
  }).join('');
  return `<section class="sheet">${head(1,'综合结论')}
    <div class="topline"><span>${escapeText(d.name)}　 /　 ${d.exchange} ${d.code}</span><span>${modeName(d)}${warning(d)}</span></div>
    <h1>场内外综合分析</h1>
    <p class="sub">${d.start} 至 ${d.end}　 ·　 5 个交易日　 ·　 A 股不复权日线</p>
    <div class="hero"><div><p>综合指数　 /　±100</p><strong>${signed(s.fusion,2)}</strong></div><div><h3>${s.headline}</h3><p>${s.reason}</p></div></div>
    <div class="metrics">${metric('场外文本均分',signed(s.text,2),c.scored+' 篇命中事件')}${metric('场内盘面均分',signed(s.tape,2),'收盘 '+fixed(last.close)+' 元')}${metric('有效配对',s.n+' / 5',s.opposite+' 日方向相反')}${metric('事件分组',c.groups+' 组',c.aligned+' 篇已对齐')}</div>
    ${title('01','文本和盘面是否同向？')}
    ${chart(d.days)}
    <div class="insight">${s.contrast}</div>
    ${title('02','逐日行情与融合结果')}
    <div class="scroll"><table><thead><tr><th>日期</th><th>对齐 / 命中</th><th>开盘</th><th>收盘</th><th>日内</th><th>MA5</th><th>MACD</th><th>量倍</th><th>T</th><th>M</th><th>F</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="note">价格单位为元。日内涨跌按开盘至收盘计算，量倍为成交量除以前 5 个交易日均量，仅作参照。缺少任一侧证据的日期不计算综合分，连线在缺值处断开。所有均值均取自有效配对日。</p>
    ${foot(d,1)}</section>`;
}

function evidence(d) {
  const c=d.counts, docs=d.documents;
  const events=d.days.flatMap(day=>day.events.map(e=>({...e,date:day.date,doc:docs[e.example-1]})));
  const featured=events.length<=7 ? events : d.days.flatMap(day=>events.filter(e=>e.date===day.date).slice(0,1));
  const list=featured.map(e=>`<tr><td>${short(e.date)}</td><td>${stamp(e.doc.published_at)}</td>
    <td class="${tone(e.sign)}">${e.sign>0?'+':'−'} ${e.event}</td><td>${e.count} 篇</td><td>${fixed(e.weight,1)}</td>
    <td class="quote">${safeLink(e.doc.url,truncate(e.fragment,30))}<small>${escapeText(e.doc.media)}　·　${e.field==='title'?'标题':'摘要'}　·　文档 ${e.doc.id}</small></td></tr>`).join('');
  const shifted=featured.find(e=>e.doc.published_at.slice(0,10)!==e.date);
  const held=docs.find(x=>x.status==='pending'&&x.title.includes(d.name))||docs.find(x=>x.status==='pending');
  const more=Object.keys(d.summary.themes).length && d.summary.n && Math.max(...Object.values(d.summary.themes))>1;
  return `<section class="sheet">${head(2,'文本证据')}
    <h1 class="inner">哪些消息进入了计算？</h1>
    <p class="sub">${d.news_source}　 /　 新闻标题与检索摘要　 /　 采集于 ${localTime(d.collected)}（北京时间）</p>
    <div class="steps">${metric('检索返回',c.received,'条记录')}${metric('清洗去重',c.unique,'篇文档')}${metric('窗口内对齐',c.aligned,'篇文档')}${metric('命中事件',c.scored,'篇文档')}${metric('合并计权',c.groups,'个日内分组')}</div>
    <p class="note">无效 ${c.invalid} 条、重复 ${c.duplicate} 条。去重后，窗口外 ${c.outside} 篇，时间异常 ${c.future} 篇，等待收盘 ${c.pending} 篇。已对齐文章中 ${c.unscored} 篇未找到可归属的方向性事件，不参与文本打分。</p>
    ${title('03','按发布时间匹配有效收盘')}
    <p>时间统一为北京时间。前一有效交易日 15:00 起、当日 15:00 前的报道归入当日。周末、节假日和无成交日顺延。日线以实际有成交且已收盘的记录为准。窗口从 ${d.previous} 15:00 起算，共 ${c.rolled} 篇跨日归入。</p>
    ${shifted?'<div class="insight">'+stamp(shifted.doc.published_at)+' 发布的“'+escapeText(truncate(shifted.fragment,36))+'”归入 '+short(shifted.date)+'，没有回填到发布前的收盘。</div>':''}
    ${held?'<p class="note">待对齐示例　'+stamp(held.published_at)+'　'+safeLink(held.url,truncate(held.title,38))+'。尚无对应收盘，不参与本期得分。</p>':''}
    ${title('04','参与计权的事件与出处')}
    <p class="note before">按交易日、事件类型和方向分组。每组仅保留最大权重，权重相同时展示较早记录。点击末列可查原文。${events.length>7?'此处每个有事件的日期展示一组，完整记录见 JSON。':''}</p>
    <div class="scroll"><table class="sources"><thead><tr><th>归入日</th><th>代表发布时间</th><th>事件方向</th><th>合并</th><th>权重</th><th>代表分句与出处</th></tr></thead>
    <tbody>${list||'<tr><td colspan="6">没有满足条件的事件。可查看逐条证据，或提高检索数量。</td></tr>'}</tbody></table></div>
    <div class="caution">${more?'同一主题可以连续多日出现，反映报道持续性。多次出现不等于多次发生独立事件。':'命中条数受检索深度与摘要截断影响。'} 正负号表示规则对事件措辞的分类，不能据此推断股价受到该事件的因果影响。</div>
    ${foot(d,2)}</section>`;
}

function method(d) {
  const s=d.summary, eg=d.days.find(day=>day.date===s.example_date);
  const contributions=eg?.events.map(e=>(e.sign>0?'+':'−')+fixed(e.weight,1)+'（'+e.event+'）').join('，');
  const total=eg?.events.reduce((v,e)=>v+e.weight,0);
  const sensitivity=s.sensitivity.map((f,i)=>`<div class="${i===1?'chosen':''}"><span>文本 ${20+i*20}%　盘面 ${80-i*20}%</span><strong>${signed(f,2)}</strong><b>${label(f)}</b></div>`).join('');
  const unstable=new Set(s.sensitivity.map(label)).size>1;
  const hasCash=d.days.some(day=>day.events.some(e=>e.event==='现金分配'));
  return `<section class="sheet">${head(3,'计算与边界')}
    <h1 class="inner">从新闻分句到综合指数</h1><p class="sub">计算版本　${d.model}　 /　 后端生成　 /　 分值范围 −100 至 +100</p>
    ${title('05','如何融合两类信号？')}
    <div class="method"><b>T</b><div><h3>文本情绪　 ·　 40%</h3>
    <p>清洗 HTML 后按标点切分，锁定含公司名称或代码的分句，匹配其附近的金融事件词。跳过否定表达和混杂其他已识别公司的分句。现金分配、增持、订单等记正向，减持、净流出、合规风险等记负向。单纯涨跌描述不计入文本。</p>
    <div class="formula">T = 100 × Σ(方向 × 权重) / (1 + Σ权重)</div>
    <p>标题权重 1.0，摘要 0.7。分母加 1，使单条消息的分值向零收缩。没有命中时记为缺失，正负证据相抵才可能得零。</p></div></div>
    <div class="method"><b>M</b><div><h3>盘面强度　 ·　 60%</h3>
    <p>令 r 为日内涨跌百分数，g 为收盘相对 MA5 的偏离百分数，h 为 MACD 柱值除以收盘价再乘 100。每个分量用 clip 截断到 [−1, 1]，避免极值主导结果。</p>
    <div class="formula">M = 100 × [0.5 clip(r/2) + 0.3 clip(g/3) + 0.2 clip(h)]</div>
    <p>MA5 使用含当日在内的 5 个收盘价。MACD 柱为 2 × (DIF − DEA)，周期为 12、26、9。先按完整序列计算，再取窗口。日内涨跌按开盘价计算，以减小隔夜跳空的影响。</p></div></div>
    <div class="method"><b>F</b><div><h3>每日融合　 ·　 F = 0.4 T + 0.6 M</h3>
    <p>同日有两侧信号才计算 F，区间分为有效日 F 的算术平均。盘面权重较高，因为摘要易受截断和重复报道影响。≥ +10 为偏强，≤ −10 为偏弱，其余为中性。权重和阈值是教学设定。</p></div></div>
    ${eg?`<div class="insight"><strong>${short(eg.date)} 复算</strong>　${escapeText(truncate(contributions,54))}，总权重 ${fixed(total,1)}。T = ${signed(eg.text,2)}。当日 r = ${signed(eg.move,2)}，g = ${signed(eg.gap,2)}，h = ${signed(eg.momentum,2)}，得到 M = ${signed(eg.tape,2)}。两者加权后 F = ${signed(eg.fusion,2)}。展示值四舍五入。</div>`:''}
    ${title('06','调整权重后，结论会变吗？')}
    ${sensitivity?'<div class="weights">'+sensitivity+'</div>':''}
    <p>${!s.n?'缺少可配对的交易日，无法比较权重。':unstable?'结论对权重敏感。相同数据在不同权重下跨过了分档界线，应结合分值和逐日证据阅读。':'三组权重给出的分档相同。这个结果仅适用于本次样本。'}${hasCash?' 样本涉及分红，不复权均线和 MACD 仍可能受除息影响。':''}</p>
     ${s.reading?'<div class="insight"><strong>结合事件与走势阅读</strong>　'+escapeText(s.reading)+'</div>':''}
    <p class="note">数据来自${d.market_source}日线和东方财富搜索摘要，按公开发布时间回溯配对。样本可能存在漏报、摘要更新和误分类。指数描述同期表现，不代表涨跌概率、未来收益或投资建议。</p>
    <p class="refs">方法参考　${safeLink('https://aclanthology.org/2020.lrec-1.620/','Yuan 等，中文金融新闻目标情感标注（2020）')}　 /　 ${safeLink('https://edu.sse.com.cn/best/article/gsxlsc/c/4725367.shtml','上交所收盘交易机制')}</p>
    ${foot(d,3)}</section>`;
}
