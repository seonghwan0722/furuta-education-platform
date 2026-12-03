(function(PS){
  'use strict';
  const E=PS.Experiments;
  const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  PS.ExperimentUI=function(host,h){
    let selection=['',''],time=0,playing=false,raf=0,last=0,signature='';
    host.append(el('h3','기록을 나란히 재생하고 원인을 살펴보기'),el('p','저장된 상태만 재생합니다. 학습이나 모터 실행은 일어나지 않습니다. 파랑 A · 주황 B','inquiry-note'));
    const controls=el('div',undefined,'inquiry-actions'),choices=[el('select'),el('select')];host.append(controls);
    choices.forEach((s,i)=>{s.setAttribute('aria-label','기록 분석 '+(i?'B':'A'));controls.append(s);s.onchange=()=>{const old=selection[i];selection[i]=s.value;if(selection[1-i]===s.value)selection[1-i]=old;time=0;pause();refresh();};});
    const play=el('button','기록 재생'),slider=el('input'),clock=el('output'),note=el('p',undefined,'inquiry-note');
    slider.type='range';slider.min=0;slider.max=10;slider.step=.02;slider.value=0;slider.setAttribute('aria-label','기록 재생 시각');slider.className='record-scrubber';controls.append(play,clock);host.append(slider,note);
    const grid=el('div',undefined,'record-grid'),cards=[el('section'),el('section')];cards.forEach(c=>grid.append(c));host.append(grid);
    const graphs=el('div',undefined,'record-graphs');host.append(graphs);
    const tools=el('div',undefined,'inquiry-actions'),bookmark=el('button','A 정책 보관'),restore=el('button','A 규칙·정책 복원'),report=el('button','A·B 보고서 저장'),repeat=el('button','현재 정책 3회 반복 시험');tools.append(bookmark,restore,report,repeat);host.append(tools);
    const feedback=el('p');feedback.setAttribute('role','status');host.append(feedback,el('p','정책 보관은 최대 12개입니다. 보관한 정책은 상단 저장하기로 파일에 담으세요. 반복 시험은 현재 정책의 시뮬레이션 확인 후 가능하며, 정지하기로 남은 시험까지 취소합니다.','inquiry-note'));
    host.append(el('h3','같은 조건의 반복 시험'),el('p','같은 정책·규칙·모델·시작 상태·시험 시간의 시뮬레이션만 묶습니다. 현재 시뮬레이션은 결정론적이므로 편차가 0일 수 있으며, 여러 환경에서의 강건성을 뜻하지 않습니다.','inquiry-note'));
    const summary=el('div');host.append(summary);
    function rows(){return selection.map(no=>h.rows().find(r=>String(r.no)===no));}
    function pause(){playing=false;cancelAnimationFrame(raf);play.textContent='기록 재생';}
    function tick(now){
      if(!playing)return;if(host.hidden||h.busy()||!host.getClientRects().length){pause();return;}
      time=Math.min(+slider.max,time+(now-last)/1000);last=now;draw();
      if(time>=+slider.max)pause();else raf=requestAnimationFrame(tick);
    }
    play.onclick=()=>{if(playing){pause();return;}if(time>=+slider.max)time=+slider.min;playing=true;last=performance.now();play.textContent='재생 일시정지';raf=requestAnimationFrame(tick);};
    slider.oninput=()=>{pause();time=+slider.value;draw();};
    async function action(fn){try{feedback.textContent=await fn()||'완료했습니다.';refresh();}catch(e){feedback.textContent=e.message;}}
    bookmark.onclick=()=>action(()=>h.bookmark(rows()[0]));restore.onclick=()=>action(()=>h.restore(rows()[0]));repeat.onclick=()=>action(()=>h.repeat());
    report.onclick=()=>action(async()=>{await h.flush();const selected=rows().filter((r,i,a)=>r&&a.indexOf(r)===i);if(!selected.length)return;const url=URL.createObjectURL(new Blob([E.report(selected,h.state())],{type:'text/html;charset=utf-8'}));const a=el('a');a.href=url;a.download='진자_탐구_보고서.html';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);return '보고서를 저장했습니다. 브라우저로 열고 Ctrl+P를 누르면 A4 인쇄·PDF 저장이 가능합니다.';});
    function draw(){
      slider.value=time;clock.textContent=E.fmt(time,2)+' s';
      rows().forEach((r,i)=>{
        const card=cards[i];card.replaceChildren();if(!r){card.append(el('p','시험 기록을 먼저 만들어 주세요.'));return;}
        card.append(el('h4',(i?'B':'A')+' · '+r.no+'회 · '+E.environment(r.snapshot?.source)));
        const s=E.sample(r,time);if(!s){card.append(el('p','이 시각의 기록이 없습니다.'));return;}
        if(s.error!==null){const a=s.error*Math.PI/180,x=80+55*Math.sin(a),y=70-55*Math.cos(a);const drawing=el('div');drawing.innerHTML='<svg viewBox="0 0 160 140" role="img" aria-label="기록된 진자 각도 개념도"><path d="M80 10V130" stroke="#b9c5d7" stroke-dasharray="4 4"/><path d="M55 75H105" stroke="#aeb8ca" stroke-width="8"/><path d="M80 70L'+x+' '+y+'" stroke="'+(i?'#d66b27':'#4c63d9')+'" stroke-width="6"/><circle cx="'+x+'" cy="'+y+'" r="7" fill="#dfad45"/></svg>';card.append(drawing);}
        card.append(el('p','직립 오차 '+E.fmt(s.error,1)+'° · 팔 각도 '+E.fmt(s.armAngle===null?null:s.armAngle*180/Math.PI,1)+'°'),el('p','모터 지령 '+E.fmt(s.action)+' · 기록 '+E.fmt(s.t,2)+' s','inquiry-note'));
        const trace=E.reward(r,s);
        if(!trace){card.append(el('p','이전 기록에 규칙 또는 상태값이 없어 점수는 재계산하지 않습니다.','inquiry-note'));return;}
        if(trace.issues?.some(x=>x.level==='error'||!x.level)){card.append(el('p','저장된 규칙의 계산 오류를 확인해 주세요.'));return;}
        card.append(el('b','당시 규칙의 점수 '+E.fmt(trace.value)));
        const grouped=new Map();for(const v of trace.events.filter(v=>v.kind==='score')){const k=v.id||v.label,old=grouped.get(k)||{label:v.label,value:0};old.value+=v.value;grouped.set(k,old);}
        const max=Math.max(1,...[...grouped.values()].map(v=>Math.abs(v.value)));
        for(const v of grouped.values()){const line=el('div',undefined,'record-contribution');line.append(el('span',v.label),el('b',E.fmt(v.value)));const meter=el('i');meter.style.width=Math.abs(v.value)/max*100+'%';meter.className=v.value<0?'negative':'positive';line.append(meter);card.append(line);}
      });
    }
    function refresh(){
      const all=h.rows();for(let i=0;i<2;i++)if(!all.some(r=>String(r.no)===selection[i]))selection[i]=String(all[i]?.no||all[0]?.no||'');
      if(all.length>1&&selection[0]===selection[1])selection[1]=String(all.find(r=>String(r.no)!==selection[0]).no);
      choices.forEach((s,i)=>{s.replaceChildren();all.forEach(r=>{const o=el('option',r.no+'회 · '+E.environment(r.snapshot?.source)+' · '+r.label.slice(0,30));o.value=r.no;s.append(o);});s.value=selection[i];s.disabled=h.busy()||!all.length;});
      const pair=rows(),a=pair[0],b=pair[1];const newSignature=pair.map(r=>r?.no).join('|')+'|'+all.length;
      const valid=pair.filter(r=>r?.data?.t?.length);slider.min=valid.length?Math.max(...valid.map(r=>r.data.t[0])):0;slider.max=valid.length?Math.min(...valid.map(r=>r.data.t.at(-1))):0;
      time=Math.max(+slider.min,Math.min(time,+slider.max));play.disabled=slider.disabled=!valid.length||+slider.max<=+slider.min||h.busy();if(play.disabled)pause();
      bookmark.disabled=h.busy()||!a||(!a.checkpoint&&!a._checkpoint);bookmark.textContent=a?.checkpoint?'A 정책 보관 해제':'A 정책 보관';restore.disabled=h.busy()||!a?.checkpoint;report.disabled=h.busy()||!a;repeat.disabled=!h.canRepeat();
      note.textContent=a&&b?'기록 시작 후 경과 시간을 맞춰 재생합니다. '+(a.snapshot?.policyDigest===b.snapshot?.policyDigest?'같은 정책입니다. ':'정책이 다릅니다. ')+(a.snapshot?.modelSignature===b.snapshot?.modelSignature?'':'모델도 다릅니다. ')+'동작 차이만으로 원인을 단정하지 말고 초기 자세·센서·물성을 함께 확인하세요.':'먼저 시뮬레이션 시험을 실행하세요.';
      if(signature!==newSignature){signature=newSignature;graphs.replaceChildren();for(const [k,label] of [['error','진자 직립 오차 (°)'],['action','모터 지령 (−1~1)']]){const section=el('section');section.append(el('h4',label));const svg=el('div');svg.innerHTML=E.chart(pair,k,label);section.append(svg);graphs.append(section);}summary.replaceChildren();const s=E.aggregate(all,a);summary.append(el('p','동일 조건 '+s.n+'회 · '+s.numbers.map(n=>n+'회').join(', ')));const table=el('table');for(const [k,label] of E.fields){const tr=el('tr'),v=s[k];tr.append(el('th',label),el('td',E.fmt(v.mean)+' ± '+E.fmt(v.sd)),el('td','유효 n='+v.n));table.append(tr);}summary.append(table,el('p','평균 ± 표본 표준편차. 미포착 값은 제외하며 유효 표본 수를 따로 표시합니다. n<2의 편차는 —입니다.','inquiry-note'));}
      draw();
    }
    this.refresh=refresh;this.pause=pause;
  };
})(window.PS=window.PS||{});
