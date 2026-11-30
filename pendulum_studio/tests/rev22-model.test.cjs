const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict'),{test}=require('node:test');
const root=path.join(__dirname,'../src');const ctx={window:{},Math,Float64Array,TextEncoder};ctx.PS=ctx.window.PS={};vm.createContext(ctx);
for(const f of ['assets/model.js','js/physics.js','js/control-core.js','js/policy.js','assets/policies.js','assets/base_sac_s0.js','js/learn.js','js/project.js']) vm.runInContext(fs.readFileSync(path.join(root,f),'utf8'),ctx);
const P=ctx.PS,C=P.MODEL;
test('rev22 dynamics agrees with independent MuJoCo full tensor and bias at 120 states',()=>{
 const ref=JSON.parse(fs.readFileSync(path.join(__dirname,'rev22-mujoco-reference.json'),'utf8'));
 assert.equal(C.provenance.sha256,ref.source_sha256);assert.equal(C.name,'rev22');
 for(const r of ref.samples){const s=new P.Furuta(C).reset(...r.state);s.substep(r.tau);const got=[s.th,s.al,s.thd,s.ald];got.forEach((v,i)=>assert.ok(Math.abs(v-r.next[i])<2e-8,`${v} vs ${r.next[i]}`));}
});
test('rev22 mass matrix is positive over the full angle and gate parameter range',()=>{
 for(const condition of C.gate.conds){const s=new P.Furuta(C,condition.over);
 for(let a=-Math.PI;a<=Math.PI;a+=.01){const m=s.m00,b=s.m01;const A=m[0]+m[1]*Math.cos(a)+m[2]*Math.sin(a)+m[3]*Math.cos(2*a)+m[4]*Math.sin(2*a),B=b[0]+b[1]*Math.cos(a)+b[2]*Math.sin(a);assert.ok(A*C.m11-B*B>0);}}
});
test('classical exports use rev22 model and preserve the 50 Hz 1.2 A device contract',()=>{
 for(const method of ['pid','lqr','lmpc']){const c=P.ControlLab.buildHardwareConfig(C,{method});assert.equal(c.model,'rev22-control-lab-upright-v1');assert.equal(c.dt,.02);assert.equal(c.tau_max,2.52);assert.ok(Math.abs(c.swingup.model.m11-C.m11)<1e-15);}
});
test('old rev11 project runtime is incompatible; six-observation policies remain finite on rev22',()=>{
 const old=JSON.parse(fs.readFileSync(path.join(__dirname,'../tools/rev11-runtime-reference.json'),'utf8'));
 assert.notEqual(P.Project.runtime(old,6).modelSignature,P.Project.runtime(C,6).modelSignature);
 for(const spec of Object.values(P.POLICIES)){const net=new P.MLP(spec),s=new P.Furuta(C);for(let i=0;i<30&&!s.dead;i++){const u=net.forward(s.obs());assert.ok(Number.isFinite(u)&&Math.abs(u)<=1);s.step(u);}}
 assert.throws(()=>new P.MLP({layers:[{w:[[1,1,1,1,1]],b:[0]}]}),/규격/);
});
