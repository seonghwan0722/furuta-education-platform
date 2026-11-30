# rev22 실물 시험 정리 (2026-11-28 ~ 11-30)

| 폴더 | 내용 |
|---|---|
| `hw_campaign/` | 무인 실물 캠페인 러너 (SPRT·이어하기·초기화), PPO·SAC·CEM 공통 시험. `README.md` 참고 |
| `hw_campaign/hw_runs/` | 실물 캠페인 결과 요약 (`hw_final`: PPO_ML·SAC_Py 107회, `hw_cem`: CEM-MPC 39회, `hw_practice*`: 연습·중단 런). 시행별 원본 CSV(약 65 MB)는 제외, PC `C:\Capstone1\rev22_campaign_runs\`에 보관 |
| `hw_campaign/comparison/` | 실물 정책 종합 비교(md) + 발표 PPT 2종과 생성 스크립트 |
| `hw_campaign/mk_cem_*.py`, `time_cem.py` | CEM-MPC 실물용 정책 파일 생성·Pi 계산시간 측정 |
| `hw_classic/` | PID·LQR·LMPC 실물 세우기 (HWID 모델, `tune.py`), `report/` 보고서 PDF·그림 |
| `hw_classic/report/raw/` | 11-29 실물 결과 (3종 모두 1회차 strict PASS) |
| `hw_classic/report/raw_20261130/` | 11-30 재시험 (전원 재투입 후 영점 재설정, 3종 모두 1회차 strict PASS) |
| `rl/cemrl/` | CEM-RL 학습 스크립트·로그 (11-29 중단) |
| `../docs/hardware/wiring_rev4c/` | 최종 배선도·회로도 rev4c (PNG, PDF, 편집용 PPTX, 생성 소스) |

주의: 11-30 재시험 때 바꾼 팀 공용 `session.py` 영점(ZERO_C,A,PHI = 1038.6, 3.97, 104.8)은 Pi에만 있고 이 저장소에는 포함되지 않았습니다.
