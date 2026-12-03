// Install Playwright separately, or point PLAYWRIGHT_PATH at an existing package.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const pw = require(process.env.PLAYWRIGHT_PATH || 'playwright');
(async () => {
  const browser = await pw.chromium.launch({headless: true, ...(process.env.EDGE_PATH ? {executablePath:process.env.EDGE_PATH} : {})});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1100}}), errors = [], requests = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if(r.url().includes('/api/stocks/')) requests.push(r.url()); });
    await page.goto(process.env.BASE_URL || 'http://127.0.0.1:8000');
    await page.waitForFunction(() => document.getElementById('stock-name').textContent === '贵州茅台');
    assert.equal(await page.locator('.news-item').count(), 4);
    const initialPrice = await page.locator('#price').textContent();
    await page.locator('#stock-input').fill('000001'); await page.locator('#search-button').click();
    await page.waitForFunction(() => document.getElementById('stock-name').textContent === '平安银行');
    assert.notEqual(await page.locator('#price').textContent(), initialPrice);
    assert((await page.locator('.news-item h4').first().textContent()).includes('平安银行'));
    await page.locator('[data-period="90"]').click();
    await page.waitForFunction(() => document.getElementById('range-high').textContent.includes('90'));
    await page.locator('[data-filter="风险跟踪"]').click(); assert.equal(await page.locator('.news-item').count(),1);
    await page.locator('.news-item').click(); assert(await page.locator('#news-dialog').isVisible()); await page.locator('#close-dialog').click();
    const download = page.waitForEvent('download'); await page.locator('#download').click(); const file = await download;
    assert(file.suggestedFilename().includes('000001_90days_MOCK'));
    await page.locator('#stock-input').fill('abc'); await page.locator('#search-button').click();
    await page.waitForFunction(() => !document.getElementById('error').hidden);
    assert((await page.locator('#error').textContent()).includes('六位')); assert.equal(await page.locator('#stock-name').textContent(),'平安银行');
    await page.locator('#stock-input').fill('999999'); await page.locator('#search-button').click();
    await page.waitForFunction(() => document.getElementById('error').textContent.includes('暂不支持'));
    // A slower earlier request must never overwrite the latest successful query.
    await page.route('**/api/stocks/600519?*', async route => { await new Promise(r=>setTimeout(r,300)); await route.continue().catch(()=>{}); });
    await page.locator('[data-code="600519"]').click(); await page.locator('[data-code="300750"]').click();
    await page.waitForFunction(() => document.getElementById('stock-name').textContent === '宁德时代');
    await page.waitForTimeout(400); assert.equal(await page.locator('#stock-name').textContent(),'宁德时代');
    // Offline failure keeps prior content and offers an explicit error.
    await page.route('**/api/stocks/002594?*',route=>route.abort());
    await page.locator('[data-code="002594"]').click();
    await page.waitForFunction(() => document.getElementById('error').textContent.includes('无法连接'));
    assert.equal(await page.locator('#stock-name').textContent(),'宁德时代');
    const out = path.resolve('artifacts'); fs.mkdirSync(out,{recursive:true});
    await page.screenshot({path:path.join(out,'desktop.png'),fullPage:true});
    await page.setViewportSize({width:390,height:844});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.screenshot({path:path.join(out,'mobile.png'),fullPage:true});
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({result:'passed',checks:['initial API render','stock switch','90-day range','news filtering','article dialog','CSV download','invalid input','unsupported code','latest request wins','offline recovery state','mobile overflow'],stockRequests:requests.length,pageErrors:errors},null,2));
  } finally { await browser.close(); }
})().catch(e => {console.error(e);process.exitCode=1;});
