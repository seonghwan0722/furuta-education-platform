'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {LearningContext:C} = require('../src/js/learning-context.js');
const {PolicyPreview:P} = require('../src/js/policy-preview.js');

test('policy preview maps upright-relative state to the deployed six-input observation', () => {
  let seen;
  const policy={forward:o=>{seen=Array.from(o);return o[4]-o[5];}};
  const result=P.evaluate(policy,{obs_scale:{arm:20,pend:40}},
    {phi:0,arm:Math.PI/2,armVelocity:4,pendVelocity:-8});
  const expected=[0,1,-1,0,.2,-.2];
  expected.forEach((n,i)=>assert.ok(Math.abs(seen[i]-n)<1e-12));
  assert.equal(result.action,.4);
  P.evaluate(policy,{obs_scale:{arm:20,pend:40}},{phi:-Math.PI,arm:0,armVelocity:0,pendVelocity:0});
  assert.deepEqual(seen,[1,0,1,0,0,0]);
});

test('policy preview rejects missing actors, invalid states and invalid outputs instead of inventing zero', () => {
  const model={obs_scale:{arm:20,pend:40}},s={phi:0,arm:0,armVelocity:0,pendVelocity:0};
  assert.throws(()=>P.evaluate(null,model,s));
  assert.throws(()=>P.evaluate({forward:()=>0},model,{...s,phi:NaN}));
  for (const action of [NaN,Infinity,1.1,-1.1]) assert.throws(()=>P.evaluate({forward:()=>action},model,s));
});

test('finite preview includes only remaining rewards, including negative and empty trajectories', () => {
  assert.deepEqual(Array.from(C.returnPreview([2,4],0.5).returns),[4,4]);
  assert.deepEqual(Array.from(C.returnPreview([2,4],0.5).scaled),[0,0]);
  assert.deepEqual(Array.from(C.returnPreview([-2,-4],1).returns),[-6,-4]);
  assert.deepEqual(Array.from(C.returnPreview([-2,-4],1).scaled),[0,1]);
  assert.deepEqual(Array.from(C.returnPreview([3],0.99).returns),[3]);
  assert.equal(C.returnPreview([]).scaled.length,0);
  assert.throws(()=>C.returnPreview([NaN]));
  assert.throws(()=>C.returnPreview([1],1.1));
});

test('a policy of unknown origin is not described as pretrained', () => {
  assert.equal(C.describe({source:'이전 파일',policy:true}).title,'불러온 정책 준비됨');
  assert.equal(C.describe({policy:true}).title,'불러온 정책 준비됨');
});
test('a loaded preset never claims current training or offers a transformed curve', () => {
  const a = C.describe({source:'SAC 사전 정책',policy:true});
  assert.equal(a.curve,false); assert.match(a.result,/새 정책을 학습하지 않고/);
  assert.match(C.describe({source:'SAC 사전 정책',policy:true,replay:true}).title,/재실행/);
});
test('a rejected CEM candidate keeps its measured curve distinct from the executed policy', () => {
  for (const why of ['고정 시험 미통과','개선 없음']) {
    const a=C.describe({source:'SAC 사전 정책 (CEM 후보 미채택: '+why+')',policy:true});
    assert.equal(a.curve,true); assert.match(a.result,/출발 정책을 유지/);
    assert.match(a.curveNote,/실제 재생 정책은 다릅니다/); assert.ok(a.next.length);
  }
});
test('readiness does not reuse device checks or stale leveling on disconnect', () => {
  const s={connected:true,checked:true,level:'ready',policy:true,simPlayed:true,tier:'ok'};
  assert.ok(C.readiness(s).every(x=>x.ok));
  assert.ok(C.readiness({...s,connected:false}).slice(0,3).every(x=>!x.ok));
  assert.equal(C.readiness({...s,level:'stale'})[2].ok,false);
  assert.equal(C.readiness({...s,tier:'warn'})[3].ok,false);
  assert.equal(C.readiness({...s,policy:false})[3].ok,false);
});
