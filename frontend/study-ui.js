function displayReport(d) {
  current=d;
  if(d.mode==='sample')$('pages').value='10';
  $('report').innerHTML=overview(d)+evidence(d)+method(d);
  $('code').value=d.code;
  $('market').href='/?code='+d.code;
  $('news').href='/news.html?code='+d.code;
  document.title=d.name+' '+d.code+' · 场内外综合分析';
  $('status').textContent=modeName(d)+'　·　'+d.name+'　·　'+d.end+' 收盘　·　'+d.counts.received+' 条原始记录'+warning(d);
  $('status').className='online';
  document.querySelectorAll('.exports button').forEach(b=>b.disabled=false);
}
function audit() {
  const code=$('filter').value;
  const names={pending:'暂无对应收盘',unscored:'未识别方向性事件',future:'时间异常',outside:'窗口外'};
  const rows=current.documents.filter(d=>code==='all'||code===d.status);
  $('entries').innerHTML=rows.map(doc=>{
    const hits=doc.hits?.map(h=>'<b class="'+tone(h.sign)+'">'+(h.sign>0?'+':'−')+h.event+' · '+escapeText(h.term)+' · '+h.weight+'</b>').join('　');
    return '<article><small>#'+doc.id+'　 '+escapeText(doc.media)+'　'+doc.published_at.slice(0,16).replace('T',' ')+'　 →　'+(doc.assigned||'待对齐')+'</small><h3>'+safeLink(doc.url,doc.title)+'</h3><p>'+escapeText(doc.content)+'</p><p>'+(hits||names[doc.status]||'')+(doc.suppressed?.length?'　已忽略否定表达 '+escapeText(doc.suppressed.join('、')):'')+'</p></article>';
  }).join('')||'<p>当前分类下暂无记录。</p>';
  $('entries').scrollTop=0;
}
async function request(code, mode, batch_id=null) {
  $('status').textContent=mode==='online'?'正在检索新闻和匹配日线，采集多页需要一些时间…':'正在计算对齐结果…';
  $('status').className='online';
  document.querySelectorAll('.actions button').forEach(b=>b.disabled=true);
  try {
    const response=await fetch('api/analysis',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({code,mode,batch_id,pages:Number($('pages').value)})});
    const body=await response.json();
    if(!response.ok) throw Error(typeof body.detail==='string'?body.detail:'请检查股票代码与批次。');
    displayReport(body);
    const query=new URLSearchParams({code:body.code,mode,pages:$('pages').value});
    if(batch_id)query.set('batch',batch_id);
    history.replaceState(null,'','?'+query);
  } catch(e) {
    $('status').textContent=(e instanceof TypeError?'网络连接失败。':e.message)+(current?' 仍显示上一次的 '+current.name+' 报告。':' 可点击茅台样本复算。');
    $('status').className='online error';
  } finally {
    $('go').disabled=$('sample').disabled=false;
    document.querySelectorAll('.exports button').forEach(b=>b.disabled=!current);
  }
}
$('form').onsubmit=e=>{e.preventDefault();request($('code').value.trim(),'online');};
$('sample').onclick=()=>request('600519','sample');
$('print').onclick=()=>window.print();
$('save').onclick=()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:'application/json'}));
  a.download='StockLens_'+current.code+'_'+current.end+'.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$('details').onclick=()=>{audit();$('audit').showModal();};
$('filter').onchange=audit;
$('close').onclick=()=>$('audit').close();
if (window.STOCKLENS_REPORT) {
  document.body.classList.add('offline');
  displayReport(window.STOCKLENS_REPORT);
} else {
  const params=new URLSearchParams(location.search);
  const code=params.get('code')||'600519';
  const id=Number(params.get('batch'));
  if(['3','5','10'].includes(params.get('pages'))) $('pages').value=params.get('pages');
  $('code').value=code;
  request(code,id?'batch':code==='600519'&&params.get('mode')!=='online'?'sample':'online',id||null);
}
