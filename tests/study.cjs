// Browser integration test for frozen, archived, and on-demand reports.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const pw = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const url = process.env.BASE_URL || 'http://127.0.0.1:8044/';
const out = path.resolve(process.env.ARTIFACTS || 'output/playwright');
fs.mkdirSync(out,{recursive:true});
(async()=>{
  const browser=await pw.chromium.launch({channel:process.env.BROWSER_CHANNEL||'chrome'});
  const page=await browser.newPage({viewport:{width:1240,height:980}});
  const errors=[], checks=[];
  page.setDefaultTimeout(60000);
  page.on('pageerror',e=>errors.push(e.message));
  const click=s=>page.locator(s).click();
  const wait=s=>page.waitForSelector(s);
  const content=sel=>page.locator(sel).innerText();
  try{
    await page.goto(url,{timeout:120000});
    await wait('#analysis[href*="600519"]');await click('#analysis');
    await wait('.hero');
    assert((await content('.hero')).includes('+9.82'));
    assert.equal(await page.locator('.sheet').count(),3);
    assert.equal(await page.locator('.sources tbody tr').count(),7);
    await page.screenshot({path:path.join(out,'dashboard.png')});
    checks.push('market navigation','frozen score','three report pages','seven evidence groups');
    await click('#details');
    assert.equal(await page.locator('article').count(),32);
    await page.selectOption('#filter','pending');
    assert.equal(await page.locator('article').count(),28);
    await page.selectOption('#filter','all');
    assert.equal(await page.locator('article').count(),174);
    await click('#close');
    const waiting=page.waitForEvent('download');
    await click('#save');
    const json=JSON.parse(fs.readFileSync(await (await waiting).path(),'utf8'));
    assert.equal(json.counts.received,200);
    assert.equal(json.days[0].events[0].count,18);
    checks.push('32 scored','28 pending','174 deduplicated','audit JSON and merged dividend reports');
    for (const width of [1024,768,390,360]) {
      await page.setViewportSize({width,height:850});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'horizontal page overflow at '+width);
      if(width===390)await page.screenshot({path:path.join(out,'mobile.png')});
    }
    checks.push('responsive layout');
    await page.setViewportSize({width:1360,height:980});
    await click('#news');await page.waitForSelector('#batch-select option[value="1"]',{state:'attached'});
    await page.selectOption('#batch-select','1'); await wait('#study[href*="batch=1"]');
    await click('#study'); await wait('.hero');
    assert((await content('#status')).includes('历史批次 #1'));
    assert((await content('#status')).includes('2026-12-08'));
    checks.push('stage 2 SQLite batch replay','historical date anchoring');
    await page.fill('#code','300750');
    await page.selectOption('#pages','3');
    await click('#go');await wait('#go:enabled');
    assert((await content('#status')).includes('宁德时代'),await content('#status'));
    assert((await content('#status')).includes('在线检索'));
    await page.screenshot({path:path.join(out,'online.png')});
    checks.push('new stock real-time retrieval');
    await page.fill('#code','999999');await click('#go');await wait('#status.error');
    assert((await content('.topline')).includes('宁德时代'));
    await click('#sample');await wait('#go:enabled');assert((await content('.hero')).includes('+9.82'));
    checks.push('error recovery','sample reset');
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({url,checks,errors},null,2));
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
