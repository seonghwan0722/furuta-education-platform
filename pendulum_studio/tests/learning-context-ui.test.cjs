'use strict';
// UI state transitions only; no kit is connected and no motor command is sent.
const path=require('node:path'), fs=require('node:fs'), os=require('node:os'), assert=require('node:assert/strict');
const {_electron:electron}=require(process.env.RUNTIME_NODE_MODULES+'/playwright');
(async()=>{
  const userData=fs.mkdtempSync(path.join(os.tmpdir(),'pendulum-context-test-'));
  const app=await electron.launch({executablePath:require('electron'),args:[path.resolve(__dirname,'..'),'--user-data-dir='+userData],env:{...process.env,PS_UI_TEST:'1',PS_KIT_TCP:''}});
  try {
    const page=await app.firstWindow(), errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('dialog',d=>d.accept());
    await page.waitForLoadState('load');
    await page.waitForFunction(()=>document.getElementById('appVersion').textContent.includes('개발본'));
    const version=require('../package.json').version;
    assert.match(await page.locator('#modelNote').innerText(),new RegExp(version.replaceAll('.','\\.')));
    await page.locator('#mHelp').click();await page.locator('.app-info summary').click();
    assert.match(await page.locator('#appLocation').innerText(),/pendulum_studio/);
    await page.locator('[data-help-close]').first().click();
    await page.locator('[data-step="2"]').click();
    await page.evaluate(()=>{const run=PS.runEpisode;PS.runEpisode=(dev,ctrl,opt)=>run(dev,ctrl,{...opt,speed:dev.kind==='sim'?20:1});});
    await page.locator('#wrote').check();await page.locator('#btnStart').click();
    await page.waitForFunction(()=>!document.getElementById('btnStart').disabled);
    assert.match(await page.locator('#learnState').innerText(),/사전 정책 불러옴/);
    assert.match(await page.locator('#learningContextTitle').innerText(),/사전 정책/);
    assert.equal(await page.locator('#lpChart').isVisible(),false);
    await page.locator('[data-tab="graphs"]').click();
    assert.equal(await page.locator('#chLearn').isVisible(),false);
    assert.match(await page.locator('#graphCurveSource').innerText(),/추가 학습 곡선은 없습니다/);
    assert.match(await page.locator('#mRate').innerText(),/\d+\/40/);
    assert.equal((await page.locator('#mRate').innerText()).includes('%'),false);
    assert.equal(await page.locator('.vnote').innerText(),'모델 예상');
    assert.notEqual(await page.locator('.rw').innerText(),'0.00');
    await page.locator('#btnStart').click();await page.waitForFunction(()=>!document.getElementById('btnStart').disabled);
    assert.equal(await page.locator('#learningContextTitle').innerText(),'기존 정책 재실행');
    // Force the difficult-to-reproduce candidate rejection branch, retaining real playback and safety evaluation.
    await page.locator('[data-m="free"]').click();
    await page.evaluate(()=>{PS.learn.run=(C,base,r,o,progress,done)=>{
      const timer=setTimeout(()=>{progress(1,[400],{steps:400,gens:1,gen:1,baseScore:0},'train');done({mlp:base,gate:40,fallback:'noimprove',picked:'base'});},20);
      return {cancel:()=>clearTimeout(timer)};
    };});
    await page.locator('#wrote').check();await page.locator('#btnStart').click();
    await page.waitForFunction(()=>!document.getElementById('btnStart').disabled);
    assert.equal(await page.locator('#learnState').innerText(),'출발 정책 유지');
    assert.match(await page.locator('#learningOutcomeReason').innerText(),/개선되지 않아 출발 정책/);
    assert.match(await page.locator('#lpCurveSource').innerText(),/곡선과 실제 재생 정책은 다릅니다/);
    assert.equal(await page.locator('#lpChart').isVisible(),true);
    await page.locator('[data-m="guide"]').click();
    await page.locator('[data-tab="graphs"]').click();
    assert.equal(await page.locator('#learningContextTitle').innerText(),'정책 준비 전');
    assert.equal(await page.locator('#chLearn').isVisible(),true,'editing a rule must not hide the saved CEM record');
    assert.match(await page.locator('#graphCurveSource').innerText(),/3회 기록.*CEM/);
    if(process.env.BLOCK_SCREENSHOTS){
      fs.mkdirSync(process.env.BLOCK_SCREENSHOTS,{recursive:true});
      const png=await app.evaluate(async({BrowserWindow})=>(await BrowserWindow.getAllWindows()[0].webContents.capturePage(undefined,{stayHidden:true,stayAwake:true})).toPNG().toString('base64'));
      fs.writeFileSync(path.join(process.env.BLOCK_SCREENSHOTS,'learning-context.png'),Buffer.from(png,'base64'));
    }
    await page.locator('#mConn').click();
    assert.equal(await page.locator('#devReadiness li').count(),4);
    assert.match(await page.locator('#devReadiness li').first().innerText(),/포트를 선택/);
    await page.locator('#devClose').click();
    await page.locator('#mNew').click();
    assert.equal(await page.locator('#learningContextTitle').textContent(),'정책 준비 전');
    await page.locator('[data-step="2"]').click();
    await page.setViewportSize({width:1280,height:720});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    assert.deepEqual(errors,[]);
    console.log('PASS Electron: runtime identity, preset/replay, rejected candidate, graph provenance, disconnected preparation, new project and 1280px layout');
  } finally {
    await app.close();
    assert.equal(path.dirname(path.resolve(userData)),path.resolve(os.tmpdir()));
    assert.ok(path.basename(userData).startsWith('pendulum-context-test-'));
    fs.rmSync(userData,{recursive:true,force:true,maxRetries:3,retryDelay:200});
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
