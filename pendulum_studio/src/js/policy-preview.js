/* One forward pass at an explicitly supplied observation. No simulation or I/O. */
(function (PS) {
  'use strict';
  function evaluate(policy, model, state) {
    if (!policy || typeof policy.forward !== 'function') throw Error('정책을 먼저 준비해 주세요.');
    if (!['phi','arm','pendVelocity','armVelocity'].every(k => Number.isFinite(state[k]))) throw Error('상태값을 확인해 주세요.');
    const armScale = model.obs_scale.arm, pendScale = model.obs_scale.pend;
    if (!(armScale > 0 && pendScale > 0 && Number.isFinite(armScale) && Number.isFinite(pendScale))) throw Error('정책 관측값 규격을 확인해 주세요.');
    // UI phi is upright-relative. The deployed 6-input actor uses al=0 hanging down.
    const al = state.phi + Math.PI;
    const observation = Float64Array.of(Math.cos(state.arm), Math.sin(state.arm),
      Math.cos(al), Math.sin(al), state.armVelocity / armScale, state.pendVelocity / pendScale);
    const action = policy.forward(observation);
    if (!Number.isFinite(action) || action < -1 || action > 1) throw Error('정책의 모터 지령을 계산할 수 없습니다.');
    return {action, observation};
  }
  PS.PolicyPreview = {evaluate};
})(typeof window === 'undefined' ? module.exports : (window.PS = window.PS || {}));
