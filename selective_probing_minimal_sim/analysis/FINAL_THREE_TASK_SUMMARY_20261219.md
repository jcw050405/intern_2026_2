# Lift · Push · Insertion 최종 연구 결과 요약 (2026-12-19)

Task-aware Selective Probing for Deformable Object Manipulation. 현재 채택한 최종 Saltelli 데이터와 Hurdle B 모델의 결과를 정리했다.

## 1. 시뮬레이션 실험 수 및 상태

- Lift는 파지력 0.3–6 N 및 압축 margin 0 버전, Push는 수평 EE·고정 8 mm 상향 보정 버전, Insertion은 슬롯 0.98W(44.10 mm) 버전이다.
- Task별 Saltelli D=6, N=128, 2차 지수 제외로 1,024회씩 **총 3,072회** 종료했다. 대기·실행 중·외부 실행 중단은 모두 0회다.

| Task | 종료 | J=1 | 0<J<1 | J=0 | 원본 null | 유효 J |
|---|---:|---:|---:|---:|---:|---:|
| Lift | 1,024 | 44 | 551 | 415 | 14 | 1010 |
| Push | 1,024 | 0 | 772 | 0 | 252 | 772 |
| Insertion | 1,024 | 22 | 6 | 868 | 128 | 896 |

| Task | 정상 종료 | 물리 실패 후 평가 완료 | 수치 무효 | 물리적 중단 | null 주요 원인 |
|---|---:|---:|---:|---:|---|
| Lift | 524 | 486 | 14 | 0 | 사면체 반전 14 |
| Push | 772 | 0 | 175 | 77 | 사면체 반전 175, 로봇–환경 접촉 77 |
| Insertion | 896 | 0 | 111 | 17 | 사면체 반전 111, 해제 미확인 16, 운반 중 조기 슬롯 접촉 1 |

정상 종료 상태에는 유효 0점이 포함된다. 승인된 null은 원본에 보존하고 Sobol·MLP의 파생 점수에만 0을 부여했다.
원본 행별 결과 · [Lift](lift_push_final_20261122T112342Z/lift_main/results.csv) · [Push](../data_collection/push_saltelli_compensation8_20261208/results.csv) · [Insertion](../data_collection/insertion_saltelli_slot098_20261217/results.csv)

별도 검증으로 Lift 최종 모델의 대응 평가 294회 배정 중 288회 종료·6회 중단이 기록됐다. 본수집 3,072행과 구분한다. [별도 평가 결과](../validation/lift_hurdle_push_20261206T081004Z/lift/lift_summary.json)

## 2. 직접 Sobol 민감도 및 C2 물성

128개 완전 Saltelli 블록에서 S1(1차), ST(총효과)를 계산하고 20,000회 블록 bootstrap을 적용했다. 아래 각 칸의 숫자는 S1 / ST다.

| 입력 | Lift S1 / ST | Push S1 / ST | Insertion S1 / ST |
|---|---:|---:|---:|
| 질량 | 0.2321 / 0.5124 | -0.0250 / 0.3532 | -0.0119 / 1.0533 |
| 유효 강성 | 0.0571 / 0.1192 | 0.0626 / 0.2122 | -0.0102 / 0.2147 |
| 테이블 마찰 | 0.0035 / 0.0005 | 0.0193 / 0.8270 | -0.0108 / 0.2137 |
| 행동 1 (파지력 / 속도 / 파지력) | 0.2757 / 0.5856 | 0.2315 / 0.4553 | -0.0157 / 0.6633 |
| 행동 2 (파지·접촉 높이/H) | 0.0077 / 0.1769 | -0.0055 / 0.4212 | -0.0086 / 1.3272 |
| 행동 3 (상승 가속도 / 측방 offset / 좌우 기울기) | -0.0072 / 0.0019 | 0.0552 / 0.3697 | 0.0097 / 0.5927 |

| Task | C2 최상위 물성 | ST | ST 95% CI | 물성 1·2위 차이 95% CI |
|---|---|---:|---|---|
| Lift | **질량** | 0.5124 | [0.3652, 0.6728] | [0.2140, 0.5805] |
| Push | **테이블 마찰** | 0.8270 | [0.5696, 1.1770] | [0.1770, 0.8147] |
| Insertion | **질량** | 1.0533 | [0.2942, 3.8507] | [-0.0417, 2.9822] |

Insertion은 물성 1·2위 차이 신뢰구간이 0을 포함한다. 음의 S1 및 1을 초과한 ST는 유한 표본 추정값이며 그대로 기록했다.
상세 Sobol 결과·전체 신뢰구간 · [Lift](final_lift_push_20261206T111110Z/analysis/sobol_summary.json) · [Push](push_compensation8_20261208/artifacts/sobol_summary.json) · [Insertion](insertion_slot098_20261218/sobol_summary.json)

## 3. Hurdle MLP 예측 성능

공통 Model B는 Gate와 Quality 각각 6→32→16→1, tanh·tanh·sigmoid이며 총 1,538개 파라미터다. 개발 816행(3-fold CV), 보류 208행을 블록 단위로 분리한 후 확정 설정으로 전체 1,024행을 다시 학습했다.

| Task | 보류 R² | MAE | RMSE | Top-1 Regret | 순위 정확도 | 비동률 비교쌍 |
|---|---:|---:|---:|---:|---:|---:|
| Lift | 0.9065 | 0.0630 | 0.1428 | 0.0029 | 74.55% | 110 |
| Push | 0.4047 | 0.1017 | 0.1859 | 0.0368 | 77.69% | 121 |
| Insertion | 0.8556 | 0.0112 | 0.0582 | 0.0000 | 100.00% | 6 |

Insertion의 양수 점수는 학습 전체 28행, 보류 5행이다. 순위 정확도 100%는 비동률 6쌍의 결과로, 보류 양수 행만의 MAE는 0.1015·RMSE는 0.1334다. 전체 오차와 순위를 해석할 때 희소 양수 점수를 고려해야 한다.

### 대표 물성에서의 MLP 행동 선택 결과

질량 0.105 kg, 유효 강성 0.65 N/mm, 테이블 마찰 0.55를 대표 조건으로 사용한 예측 기대 J다. C0는 측정 없음(1,000조합), C1은 물성 3개(1조합), C2는 해당 Task의 최상위 물성 1개(100조합)를 입력한다.

| Task | C0 기대 J | C1 기대 J | C2 기대 J | C2 측정 물성 |
|---|---:|---:|---:|---|
| Lift | 0.8291 | 0.9863 | 0.9737 | 질량 |
| Push | 0.7526 | 0.9034 | 0.8508 | 테이블 마찰 |
| Insertion | 0.6139 | 0.9499 | 0.8386 | 질량 |

위 기대 J는 오프라인 행동 최적화의 예측값이다. 최종 Push·Insertion 선택 행동의 추가 물리 검증 및 실물 C0/C1/C2 검증은 미실행이다.
보류 모델 평가 원본 · [Lift](lift_mlp_comparison_20261206T075350Z/evaluation.json) · [Push](unified_hurdle_20261208/artifacts/final_training.json) · [Insertion](insertion_slot098_20261218/final_training.json)
행동 선택 원본 · [Lift·Push](../deployment/lift_push_selector_unified_hurdle_20261208/reference_results.json) · [Insertion](insertion_slot098_20261218/selection_c012.json)

## 최종 상세 보고서

- [Lift·Push 공통 Hurdle 및 행동 선택](unified_hurdle_20261208/UNIFIED_HURDLE_MLP_AND_REALWORLD_HANDOFF_REPORT.md)
- [Insertion 최종 수집·Sobol·Hurdle 분석](insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md)
