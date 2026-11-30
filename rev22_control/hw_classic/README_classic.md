# rev22 PID·LQR·LMPC 실물 세우기 (hw_classic)

SAC/PPO 캠페인 러너(campaign.py)를 그대로 쓰고, 제어기만 PID·LQR·LMPC로 바꾼 패키지입니다.
초기화(진자 멈춤·팔 원위치·온도 대기), 진자 영점(session.zero_raw), 안전 정지(팔 15 rad/s, 진자 25 rad/s, 받침 IMU 2°, 전류 1.5 A 상한), 팀 CSV 형식은 캠페인과 같습니다.

## 설계 근거
- 11-28 실물 SAC/PPO 로그 14개(약 600초)로 모델을 다시 맞췄습니다.
  - 진자 쪽: γ/β2 = 0.643 (CAD 0.660), δ/β2 = 81.4 (CAD 80.9) → CAD 진자 값이 실제와 거의 같음 (R² 0.99)
  - 팔 쪽: α = 0.024, 점성 0.155, 쿨롱 0.30 N·m, 명령 후 실효 지연 약 1.5주기(15 ms) (R² 0.92)
- 이 모델(HWID)로 LQR K = [1.444 20.77 0.863 2.332] (Q 10,10,1,1), PID = 0.75×K + I 0.5, LMPC Q 3,10,5,5 slew 0.3, 관측기 20 ms 예측.
- 스윙업 팔 속도 제한 8→12 rad/s, 스윙업 제동 0.2 (rev22b와 같음): 시뮬 팔 최대 약 12 rad/s (15 rad/s 정지선 여유).
- classic_hw.py는 rev22_control/code/ctrl.py와 출력이 같습니다(시뮬 12회 차이 0). LMPC QP는 numpy만으로 풉니다(quadprog와 1e-10 이내 일치, x86 p99 1.5 ms).

## 실행 (Pi, ~/rev22_classic)
```
python3 tune.py PID_v0 --hw                          # 15 s 시험 1회 (첫 실행 때 부호·영점 보정 먼저)
python3 tune.py PID_v1 --hw --from PID_v0 --set kscale=0.85   # 게인 하나 바꾼 새 변형 + 1회
python3 tune.py LMPC_v0 --hw --cond hold60           # 60 s 유지 시험
python3 tune.py --list                               # 지금까지 변형별 게인과 결과
```
결과는 runs/classic_tune/ (campaign_state.json, events.log, trials/<변형>__<조건>/run_XXXX.csv).
변형은 한 번 시험한 뒤에는 바꾸지 않고, 새 이름으로만 추가합니다(기록이 섞이지 않게).

## 바꿀 수 있는 값 (--set 이름=값)
| 이름 | 뜻 | 기본 |
|---|---|---|
| kscale | 균형 게인 배율 (LQR K, PID 전체, LMPC 출력) | 1 |
| pid | [진자 P, 진자 D, 팔 P, 팔 D, 진자 I] | 0.75×K, 0.5 |
| capAng_deg / capRate | 균형 모드로 넘어가는 각도(°)·진자 속도(rad/s) | 20 / 4.5 |
| relAng_deg | 균형 포기 각도 | 40 |
| kE | 스윙업 에너지 게인 | 600 |
| v1 / v2 | 스윙업 팔 속도 감속 시작·0 되는 속도 | 8 / 12 |
| armClamp | 균형 중 팔 위치 오차 상한(rad) | 0.6 |
| slewBal | 균형 중 한 주기 출력 변화 상한 | LMPC 0.3 |
| predExtra | 관측기 추가 예측(×2 ms) | LMPC 5 |
| fc | 균형 중 팔 쿨롱 보상 (1 = 0.30 N·m) | 0 |
