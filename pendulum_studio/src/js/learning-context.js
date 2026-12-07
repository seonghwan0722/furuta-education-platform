/* Presentation-only descriptions. Never grants hardware permission or changes a policy. */
(function (PS) {
  'use strict';
  function describe(s) {
    const source = s.source || '', candidate = /CEM/.test(source);
    let title = '정책 준비 전', detail = '따라 하기는 사전 정책을 불러오고, 자유롭게 만들기는 내 규칙으로 추가 학습합니다.';
    let result = '', next = '';
    if (s.observe) {
      title = '사전 정책 관찰';
      detail = '미리 학습된 에이전트의 동작을 관찰합니다. 지금 새로 학습하는 과정이 아닙니다.';
    } else if (s.phase === 'loading') {
      title = '사전 정책 불러오는 중'; detail = '현재 규칙에 대응하는 정책을 불러옵니다. 이 PC에서 새로 학습하지 않습니다.';
    } else if (s.phase === 'training' || s.phase === 'checking') {
      title = s.phase === 'checking' ? '학습 후보 검증 중' : '내 규칙으로 추가 학습 중';
      detail = '미리 배운 정책에서 출발해 CEM으로 후보를 비교합니다. 그래프는 이번 추가 학습에서 계산한 점수입니다.';
    } else if (s.policy) {
      title = s.replay ? '기존 정책 재실행' : candidate && !/미채택/.test(source) ? '추가 학습 정책 준비됨' : /사전 정책/.test(source) ? '사전 정책 준비됨' : '불러온 정책 준비됨';
      detail = '정책 출처: ' + (source || '이전 파일 · 출처 확인 필요') + (s.restored ? ' · 수업 파일에서 복원' : '');
      if (/미채택/.test(source)) {
        const gate = /고정 시험 미통과/.test(source);
        result = gate ? '새 후보가 고정 시험을 통과하지 못해 출발 정책을 유지했습니다.' : '새 후보의 평가 점수가 개선되지 않아 출발 정책을 유지했습니다.';
        next = gate ? '직립 유지·속도·모터 지령 그래프를 확인하고 감점 강도를 한 가지씩 바꿔 다시 비교하세요.' : '서 있을 때와 흔들릴 때의 점수 차이를 미리보기에서 확인하고, 보상 항목 하나만 바꿔 보세요.';
      } else if (candidate) {
        result = '추가 학습에서 선택한 정책을 사용합니다.';
        next = '같은 시작 조건에서 직립 유지 시간과 모터 지령 크기가 어떻게 달라졌는지 비교하세요.';
      } else {
        result = '새 정책을 학습하지 않고 저장된 정책을 사용합니다.';
        next = '직접 만든 보상으로 추가 학습하려면 자유롭게 만들기를 선택하세요.';
      }
    }
    return {title, detail, result, next, curve: candidate,
      curveNote: candidate
        ? '이번 CEM 추가 학습의 후보 평가 · 8초 시험의 순간 점수 평균. 후보 미채택 시 곡선과 실제 재생 정책은 다릅니다.'
        : '이 정책의 추가 학습 곡선은 없습니다. 움직임과 제어 결과는 시험 그래프에서 확인하세요.'};
  }
  // Finite-horizon return for a nominal simulation preview, NOT a learned critic.
  // Scaling is within this trajectory only; bar lengths cannot compare policies.
  function returnPreview(rewards, gamma = 0.99) {
    if (!Number.isFinite(gamma) || gamma < 0 || gamma > 1) throw new Error('Invalid discount');
    const returns = new Float64Array(rewards.length), scaled = new Float64Array(rewards.length);
    let g = 0, lo = Infinity, hi = -Infinity;
    for (let i = rewards.length - 1; i >= 0; i--) {
      if (!Number.isFinite(rewards[i])) throw new Error('Invalid reward');
      g = rewards[i] + gamma * g;
      if (!Number.isFinite(g)) throw new Error('Return overflow');
      returns[i] = g; lo = Math.min(lo, g); hi = Math.max(hi, g);
    }
    const span = hi - lo;
    if (rewards.length && !Number.isFinite(span)) throw new Error('Return range overflow');
    for (let i = 0; i < scaled.length; i++) scaled[i] = span ? (returns[i] - lo) / span : 0;
    return {returns, scaled};
  }
  function readiness(s) {
    const connected = !!s.connected, checked = connected && !!s.checked;
    const level = connected && s.level === 'ready';
    const policy = !!s.policy, evaluated = policy && !!s.simPlayed && s.tier === 'ok';
    return [
      {name:'장치 연결', ok:connected, text:connected ? (s.fake ? '가상 키트 · 통신 시험용' : 'Pi 프로그램 응답 확인') : '키트 연결하기에서 Pi 포트를 선택하세요.'},
      {name:'센서·모터 점검', ok:checked, text:checked ? '이번 연결의 점검 통과' : '키트 상태 → 키트 점검을 누르세요.'},
      {name:'받침 수평', ok:level, text:level ? '수평 조정 목표 충족' : (s.levelText || '연결 후 수평계에서 새 측정값을 확인하세요.')},
      {name:'정책·시뮬레이션', ok:evaluated, text:evaluated ? '현재 정책의 시뮬레이션 확인 완료' : !policy ? '시뮬레이션에서 정책을 먼저 준비하세요.' : '현재 정책을 시뮬레이션에서 재생하고 검증 결과를 확인하세요.'}
    ];
  }
  PS.LearningContext = {describe, readiness, returnPreview};
})(typeof window === 'undefined' ? module.exports : (window.PS = window.PS || {}));
