'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const ctx={window:{PS:{}},TextEncoder,console};vm.createContext(ctx);
for(const name of ['blockdefs','block-checks','reward','classroom-core','project','experiment-tools'])vm.runInContext(fs.readFileSync(path.join(__dirname,'../src/js',name+'.js'),'utf8'),ctx);
const P=ctx.window.PS,E=P.Experiments,plain=x=>JSON.parse(JSON.stringify(x));
function row(no=1){return {no,label:'규칙',text:'점수',snapshot:{mode:'guide',smooth:1,effort:1,rewardKey:'s1e1',policyDigest:'p1',modelSignature:'model',source:'sim',start:{arm:0},seconds:10,options:{gens:24},learningSource:'SAC'},analysis:{duration:10,uprightSeconds:8,captureTime:2,postCaptureMAE:1,rmsAction:.1},data:{t:[.02,.04,.06],error:[0,1,2],velocity:[0,.1,.2],action:[0,.1,.2],armAngle:[0,-1,2],armVelocity:[0,2,3]}};}
test('record replay respects time bounds, previous sample and signed arm state',()=>{const r=row();assert.equal(E.sample(r,0),null);assert.equal(E.sample(r,.07),null);assert.equal(E.sample(r,.049).t,.04);assert.equal(E.sample(r,.04).armAngle,-1);assert.equal(E.sample({data:{t:[1],error:[5]}},1).action,null);});
test('reward replay uses archived rule, missing states are never invented',()=>{const r=row(),s=E.sample(r,.04);assert.equal(E.reward(r,s).value,P.reward.basic(1,1).fn(Math.PI/180,.1,2,.1,-1));r.snapshot.rewardKey='changed';assert.equal(E.reward(r,s),null);delete r.data.armVelocity;assert.equal(E.reward(r,E.sample(r,.04)),null);});
test('repeat aggregation excludes different policies, starts, hardware, missing capture',()=>{const a=row(),b=row(2),c=row(3),d=row(4);b.analysis.captureTime=null;b.analysis.uprightSeconds=6;c.snapshot.policyDigest='other';d.snapshot.source='kit';const s=E.aggregate([a,b,c,d],a);assert.equal(s.n,2);assert.equal(s.uprightSeconds.mean,7);assert.ok(Math.abs(s.uprightSeconds.sd-Math.SQRT2)<1e-12);assert.equal(s.captureTime.n,1);assert.equal(s.captureTime.sd,null);assert.equal(E.aggregate([d],d).n,0);});
test('report escapes student text, has vector plots and print stylesheet',()=>{const r=row();r.label='<script>alert(1)</script>';const html=E.report([r],{missions:{x:{predict:'<img src=x onerror=alert(1)>',observe:'실험',explain:'설명'}}});assert.ok(!html.includes('<script>'));assert.ok(!html.includes('<img'));assert.match(html,/&lt;script&gt;/);assert.match(html,/<polyline/);assert.match(html,/@page\{size:A4/);assert.match(html,/default-src 'none'/);});
test('v5 checkpoints round trip; mismatched weights and excess archives are rejected',()=>{
 const blocks={B:{},scripts:{reward:[],run:[]},pos:{reward:null,run:null},loose:[],next:1};
 const rt=P.Project.runtime({name:'test'},1),policy={name:'small',algo:'test',activation:'tanh',squash:true,layers:[{w:[[1]],b:[0]}]};
 const r=row();r.m=null;r.sim='완료';r.kit='-';r.data={...r.data,label:'test',curve:[],height:[100,99,98],force:[0,10,20],arm:[0,1,2],secs:10};
 r.snapshot={...r.snapshot,modelSignature:JSON.stringify(rt),policyDigest:P.Classroom.digest(policy),blocks,createdAt:new Date().toISOString()};r.checkpoint={policy,runtime:rt,key:'s1e1',seconds:0};
 const p={app:'pendulum-studio',v:5,name:'수업',savedAt:new Date().toISOString(),mode:'guide',smooth:1,effort:1,blocks,view:{step:3,tab:'inquiry'},progress:{done1:true,wrote:true},classroom:null,runtime:rt,learning:null,results:{runNo:1,currentNo:1,pinnedNo:null,runData:r.data,rows:[r]}};
 const decoded=P.Project.decode(P.Project.encode(p)).project;assert.equal(decoded.v,5);assert.deepEqual(plain(decoded.results.rows[0].checkpoint.policy),policy);assert.deepEqual(plain(decoded.results.rows[0].data.armAngle),[0,-1,2]);
 const bad=structuredClone(p);bad.results.rows[0].checkpoint.policy.layers[0].w[0][0]=2;assert.throws(()=>P.Project.encode(bad),/일치/);
 const many=structuredClone(p);many.results.runNo=13;many.results.rows=Array.from({length:13},(_,i)=>({...r,no:i+1}));assert.throws(()=>P.Project.encode(many),/12개/);
 const legacy=structuredClone(p);legacy.v=4;delete legacy.results.rows[0].checkpoint;assert.equal(P.Project.decode(P.Project.encode(legacy)).project.results.rows[0].checkpoint,null);
});
