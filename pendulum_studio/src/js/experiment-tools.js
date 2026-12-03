/* Recorded-data analysis only: never calls a simulator or a device. */
(function (PS) {
  'use strict';
  const finite = Number.isFinite;
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (v, n=3) => finite(v) ? v.toFixed(n) : '—';
  const environment = s => ({sim:'시뮬레이션',kit:'실제 키트',fake:'가상 키트'}[s] || '미기록');
  function sample(row, time) {
    const d=row?.data, t=d?.t;
    if (!t?.length || time<t[0]-1e-9 || time>t.at(-1)+1e-9) return null;
    let lo=0, hi=t.length-1;
    while(lo<hi){const m=Math.ceil((lo+hi)/2);if(t[m]<=time+1e-9)lo=m;else hi=m-1;}
    const out={t:t[lo]};
    for(const k of ['error','velocity','action','armAngle','armVelocity'])out[k]=finite(d[k]?.[lo])?d[k][lo]:null;
    return out;
  }
  function reward(row, s) {
    if(!s || ['error','velocity','action','armAngle','armVelocity'].some(k=>!finite(s[k])))return null;
    const snap=row.snapshot;if(!snap)return null;
    const r=snap.mode==='guide'?PS.reward.basic(snap.smooth,snap.effort):snap.mode==='free'&&snap.blocks?PS.reward.blocks(snap.blocks):null;
    if(!r||r.key!==snap.rewardKey)return null;
    return r.debug(s.error*Math.PI/180,s.velocity,s.armVelocity,s.action,s.armAngle);
  }
  function condition(row) {
    const s=row?.snapshot;
    if(!s||!s.policyDigest||!s.modelSignature)return null;
    // Actual-kit starts are observed, not reset to an identical state.
    if(s.source!=='sim')return null;
    return JSON.stringify([s.rewardKey,s.policyDigest,s.modelSignature,s.start,s.seconds,s.options,s.learningSource,s.seed??null]);
  }
  function stats(values) {
    values=values.filter(finite);const n=values.length;
    if(!n)return {n:0,mean:null,sd:null};
    const mean=values.reduce((a,b)=>a+b,0)/n;
    return {n,mean,sd:n>1?Math.sqrt(values.reduce((a,b)=>a+(b-mean)**2,0)/(n-1)):null};
  }
  function aggregate(rows, anchor) {
    const key=condition(anchor), matching=key?rows.filter(r=>condition(r)===key):[];
    const result={n:matching.length,numbers:matching.map(r=>r.no)};
    for(const k of ['duration','uprightSeconds','captureTime','postCaptureMAE','rmsAction'])result[k]=stats(matching.map(r=>r.analysis?.[k]));
    return result;
  }
  function chart(rows, key, label) {
    const width=640,height=180,pad=35,points=rows.flatMap(r=>r?.data?.[key]||[]).filter(finite);
    if(!points.length)return '<p>상세 기록 없음</p>';
    const end=Math.max(.01,...rows.map(r=>r?.data?.t?.at(-1)||0));
    let low=Math.min(0,...points),high=Math.max(0,...points);if(high===low)high=low+1;
    const x=t=>pad+t/end*(width-2*pad),y=v=>height-pad-(v-low)/(high-low)*(height-2*pad);
    let svg=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(label)}"><title>${esc(label)}</title><path d="M${pad} ${pad}V${height-pad}H${width-pad}" fill="none" stroke="#aeb8ca"/>`;
    [low,(low+high)/2,high].forEach(v=>{svg+=`<text x="2" y="${y(v)+4}" font-size="11">${fmt(v,1)}</text>`;});
    rows.forEach((r,i)=>{const d=r?.data;if(!d?.[key])return;const p=d.t.map((t,j)=>finite(d[key][j])?`${x(t)},${y(d[key][j])}`:null).filter(Boolean).join(' ');svg+=`<polyline points="${p}" fill="none" stroke="${i?'#d66b27':'#4c63d9'}" stroke-width="2"/>`;});
    return svg+`<text x="${pad}" y="175" font-size="12">0 s</text><text x="${width-pad-50}" y="175" font-size="12">${fmt(end,1)} s</text></svg>`;
  }
  const fields=[['duration','기록 시간 (s)'],['uprightSeconds','직립 만족 합계 (s)'],['captureTime','포착 시각 (s)'],['postCaptureMAE','포착 후 MAE (°)'],['rmsAction','지령 RMS']];
  function report(rows, classroom) {
    const headers=rows.map(r=>`<th>${r.no}회 · ${esc(environment(r.snapshot?.source))}</th>`).join('');
    const table=fields.map(([k,label])=>`<tr><th>${label}</th>${rows.map(r=>`<td>${fmt(r.analysis?.[k])}</td>`).join('')}</tr>`).join('');
    const notes=Object.values(classroom?.missions||{}).filter(m=>m.predict||m.observe||m.explain).map(m=>['predict','observe','explain'].map((k,i)=>`<p><b>${['예상','관찰','설명'][i]}</b> ${esc(m[k])}</p>`).join('')).join('');
    return `<!doctype html><html lang="ko"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>진자 탐구 실험 보고서</title><style>@page{size:A4;margin:15mm}body{font:14px 'Malgun Gothic',sans-serif;color:#20304a;max-width:800px;margin:24px auto}h1{font-size:24px;color:#3456c3}h2{font-size:18px}table{width:100%;border-collapse:collapse}td,th{border:1px solid #cbd3df;padding:7px}p{white-space:pre-wrap;overflow-wrap:anywhere}svg{width:100%}section,table,svg{break-inside:avoid}.note{font-size:12px;color:#56677e}@media print{body{margin:0}.print-help{display:none}}</style><h1>진자 탐구 실험 보고서</h1><p class="print-help">브라우저에서 Ctrl+P → A4 → 인쇄 또는 PDF 저장</p><p class="note">작성 ${esc(new Date().toLocaleString('ko-KR'))} · 파랑 A / 주황 B · 저장된 시험 기록</p>${rows.map(r=>`<section><h2>${r.no}회 · ${esc(r.label)}</h2><p>${esc(r.text)}</p><p class="note">${esc(r.snapshot?.createdAt)} · ${esc(r.snapshot?.learningSource)} · 정책 ${esc(r.snapshot?.policyDigest)} · ${r.snapshot?.seconds||'—'}초</p></section>`).join('')}<table><tr><th>지표</th>${headers}</tr>${table}</table><p class="note">직립: |오차| ≤ 5°, |진자 각속도| ≤ 0.5 rad/s. 포착: 0.5초 연속 만족 시작. —는 미포착 또는 미기록. 지령 RMS는 소비 전력이 아닙니다. 환경·규칙·정책·시작 조건이 다르면 단순 순위를 매기지 않습니다.</p><h2>진자 직립 오차 (°)</h2>${chart(rows,'error','진자 직립 오차')}<h2>모터 지령 (−1~1)</h2>${chart(rows,'action','모터 지령')}<h2>예상 → 관찰 → 설명</h2>${notes||'<p>아직 작성한 미션 기록이 없습니다.</p>'}</html>`;
  }
  PS.Experiments={sample,reward,condition,stats,aggregate,chart,report,fmt,environment,fields};
})(typeof window==='undefined'?module.exports:window.PS=window.PS||{});
