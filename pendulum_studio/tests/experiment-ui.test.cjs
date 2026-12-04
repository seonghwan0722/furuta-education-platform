'use strict';
// Headless classroom flow. Uses a memory-backed project dialog; never connects a kit.
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.RUNTIME_NODE_MODULES + '/playwright');
const root = path.resolve(__dirname, '../src');
const out = process.env.BLOCK_SCREENSHOTS;
if (out) fs.mkdirSync(out, {recursive:true});
const server = http.createServer((req, res) => {
  const name = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
  const file = path.resolve(root, '.' + (name === '/' ? '/index.html' : name));
  if (!file.startsWith(root + path.sep)) { res.writeHead(403).end(); return; }
  fs.readFile(file, (error, bytes) => {
    if (error) { res.writeHead(404).end(); return; }
    const type = {'.html':'text/html', '.js':'text/javascript', '.css':'text/css', '.svg':'image/svg+xml'}[path.extname(file)];
    res.writeHead(200, {'Content-Type':type || 'application/octet-stream'}).end(bytes);
  });
});
(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  let browser;
  try {
    browser = await chromium.launch({headless:true, executablePath:process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe'});
    const page = await browser.newPage({viewport:{width:1440,height:1000}}), errors = [];
    page.on('pageerror', error => (errors.push(error.message),console.error('PAGE ERROR',error.message)));
    let acceptNew=false;
    page.on('dialog', dialog => { if(acceptNew&&dialog.type()==='confirm')return dialog.accept();errors.push('Unexpected dialog: ' + dialog.message()); return dialog.dismiss(); });
    await page.addInitScript(() => {
      window.__files = {saved:null, reads:0, writes:0};
      window.studio = {project:{
        save:async file => { window.__files.saved = file; window.__files.writes++; return {name:file.name}; },
        open:async () => { window.__files.reads++; return window.__files.saved; }
      }};
    });
    await page.goto('http://127.0.0.1:'+server.address().port+'/?step=2');
    const save=async()=>{const n=await page.evaluate(()=>__files.writes);await page.locator('#mSave').click();await page.waitForFunction(n=>__files.writes>n,n);return page.evaluate(()=>JSON.parse(__files.saved.text));};
    await page.evaluate(()=>{const run=PS.runEpisode;PS.runEpisode=(dev,ctrl,opt)=>run(dev,ctrl,{...opt,speed:dev.kind==='sim'?20:1});});
    await page.locator('#wrote').check();await page.locator('#btnStart').click();await page.waitForFunction(()=>!document.getElementById('btnStart').disabled);
    const first=await save();assert.equal(first.results.rows.length,1);assert.equal(first.results.rows[0].data.armAngle.length,500);
    await page.locator('[data-tab="inquiry"]').click();await page.locator('[data-inquiry="records"]').click();
    await page.getByRole('button',{name:'현재 정책 3회 반복 시험',exact:true}).click();await page.waitForFunction(()=>!document.getElementById('btnStart').disabled);
    const repeated=await save();assert.equal(repeated.results.rows.length,4);assert.deepEqual(repeated.results.rows.at(-1),first.results.rows[0]);
    assert.match(await page.locator('#inquiry').innerText(),/동일 조건 4회/);
    // Simulate only the transport/UI boundary; never open a serial port or issue a motor command.
    await page.evaluate(()=>{
      studio.serial={available:async()=>true,list:async()=>[{path:'TEST-MEMORY',friendlyName:'메모리 가상 키트'}]};
      PS.KitDevice=class {
        constructor(port){Object.assign(this,{port,kind:'kit',ctrlDt:.02,name:'test',connected:false,running:false,info:{fake:true,fw:'test',hz:50,tau_mNm:2520},imu:{status:'unavailable'},last:{t:0,th:0,al:0,thd:0,ald:0,u:0,flags:0}});}
        async connect(){this.connected=true;}on(){}async calInfo(){}async disconnect(){this.connected=false;}state(){return this.last;}
      };
      const run=PS.runEpisode;PS.runEpisode=(dev,controller,opt)=>{
        if(dev.kind==='sim')return run(dev,controller,opt);
        const timer=setTimeout(()=>{for(let i=1;i<=50;i++){dev.last={t:i*.02,th:0,al:Math.PI,thd:0,ald:0,u:.1,flags:0};opt.onSample(dev.last);}opt.onTick(dev.last);opt.onDone(dev.last,{reason:'done',steps:50});},50);
        return {cancel:()=>clearTimeout(timer)};
      };
    });
    await page.locator('#mConn').click();await page.locator('.devcard').first().click();await page.locator('#devConnect').click();await page.locator('#devConnected').waitFor();await page.locator('#devClose').click();
    await page.locator('#lpKit').click();await page.waitForFunction(()=>!document.getElementById('btnStart').disabled);
    assert.equal(await page.locator('.vnote').innerText(),'표시 안 함','nominal simulation return must not appear as a kit prediction');
    assert.equal(await page.locator('.vbar').isVisible(),false);
    assert.ok(Number(await page.locator('.rw').innerText())>0,'keep the measured final sample reward after playback');
    const withKit=await save();assert.equal(withKit.results.rows.length,5);assert.equal(withKit.results.rows[0].snapshot.source,'fake');assert.deepEqual(withKit.results.rows.slice(1),repeated.results.rows,'kit execution must not overwrite any simulation record');assert.match(await page.locator('#lpMetrics').innerText(),/시뮬레이션 4회/);
    await page.getByLabel('기록 분석 B',{exact:true}).selectOption('5');assert.match(await page.locator('.record-grid').innerText(),/가상 키트/);
    await page.getByRole('button',{name:'A 정책 보관',exact:true}).click();const archived=await save();const ar=archived.results.rows.find(r=>r.checkpoint);assert.ok(ar);assert.equal(ar.checkpoint.key,'s1e1');
    await page.getByLabel('기록 재생 시각').fill('0.5');await page.getByLabel('기록 재생 시각').dispatchEvent('input');assert.match(await page.locator('.record-grid').innerText(),/당시 규칙의 점수/);
    if(out)await page.screenshot({path:path.join(out,'record-analysis.png')});
    const download=page.waitForEvent('download');await page.getByRole('button',{name:'A·B 보고서 저장',exact:true}).click();const report=await download;const html=fs.readFileSync(await report.path(),'utf8');assert.match(html,/<polyline/);assert.match(html,/A4/);
    await page.getByRole('button',{name:'A 규칙·정책 복원',exact:true}).click();await page.waitForFunction(()=>document.getElementById('learnState').textContent==='정책 불러옴');
    const restored=await save();assert.deepEqual(restored.learning.policy,ar.checkpoint.policy);assert.equal(await page.getByRole('button',{name:'현재 정책 3회 반복 시험',exact:true}).isDisabled(),true);assert.equal(await page.locator('#btnKitPlay').isVisible(),false);
    await page.locator('#btnStart').click();await page.waitForFunction(()=>!document.getElementById('btnStart').disabled);
    await page.evaluate(()=>{const run=PS.runEpisode;PS.runEpisode=(dev,ctrl,opt)=>run(dev,ctrl,{...opt,speed:1});});
    // The preceding wrapper still accelerates; stop synchronously before the first trial finishes.
    const beforeStop=await save();await page.getByRole('button',{name:'현재 정책 3회 반복 시험',exact:true}).click();await page.locator('#btnStop').click();await page.waitForTimeout(1200);
    const stopped=await save();assert.ok(stopped.results.rows.length<=beforeStop.results.rows.length+1);assert.equal(await page.locator('#btnStart').isEnabled(),true);
    await page.locator('#mDensity').click();assert.equal(await page.locator('body').evaluate(e=>e.classList.contains('compact-view')),true);await page.locator('#mDensity').click();
    await page.locator('[data-m="free"]').click();await page.locator('[data-tab="examples"]').click();await page.getByRole('button',{name:'우리 앱의 실제 보상 · 약하게 / 약하게 규칙 불러오기',exact:true}).click();
    const base=await save(),ids=base.blocks.scripts.reward.slice(0,2),selector=id=>'#boardHost .block[data-id="'+id+'"]';
    await page.locator(selector(ids[0])).focus();await page.keyboard.press('Enter');
    await page.locator(selector(ids[1])).dispatchEvent('pointerdown',{button:0,shiftKey:true,pointerId:1});assert.equal(await page.locator('#boardHost .block.is-selected').count(),2);
    await page.locator('[data-tool="copy"]').click();const copied=await save();assert.equal(copied.blocks.scripts.reward.length,base.blocks.scripts.reward.length+2);
    await page.locator('#mUndo').click();const undo=await save();assert.deepEqual(undo.blocks,base.blocks);
    await page.locator(selector(ids[0])).focus();await page.keyboard.press('Enter');await page.locator(selector(ids[1])).dispatchEvent('pointerdown',{button:0,shiftKey:true,pointerId:1});await page.keyboard.press('Delete');
    const deleted=await save();assert.deepEqual(deleted.blocks.scripts.reward,base.blocks.scripts.reward.slice(2));await page.locator('#mUndo').click();assert.deepEqual((await save()).blocks,base.blocks);
    await page.setViewportSize({width:1280,height:850});await page.locator('[data-tab="inquiry"]').click();await page.locator('[data-inquiry="records"]').click();assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    if(out)await page.screenshot({path:path.join(out,'record-analysis-1280.png')});
    assert.deepEqual(errors,[]);console.log('PASS repeat/cancel, archived-policy restore, record-time rewards, printable report, compact view, multi-block copy/delete/undo, 1280px layout');
  } finally {if(browser)await browser.close();await new Promise(resolve=>server.close(resolve));}
})().catch(error=>{console.error(error);process.exitCode=1;});
