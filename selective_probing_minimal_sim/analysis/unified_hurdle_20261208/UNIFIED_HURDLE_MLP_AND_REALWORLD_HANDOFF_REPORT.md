# 공통 Hurdle MLP 및 PiPER 실물 실험 인계

Lift·Push·Insertion의 공통 점수 예측 구조를 Model B(Hurdle)로 확정했다. Lift는 기존 체크포인트, Push는 고정 8 mm 수집으로 학습한 새 체크포인트를 사용한다. 신규 Push의 보류 RMSE와 순위 정확도는 개선됐고 평균 Top-1 Regret은 악화됐다. 공통 아키텍처를 적용한다는 사용자 결정에 따라 Hurdle을 채택했다.

## 1. 모델 구조와 데이터

| 분기 | 구조 | 활성화 | 학습 대상 | 손실 | 파라미터 |
|---|---|---|---|---|---:|
| Gate | 6→32→16→1 | tanh, tanh, sigmoid | 전체 행의 `1(J > 0)` | Binary BCE + L2 | 769 |
| Quality | 6→32→16→1 | tanh, tanh, sigmoid | `J > 0` 행의 연속 점수 `J` | Soft-label BCE + L2 | 769 |

두 분기는 가중치를 공유하지 않으며 Task별 가중치와 데이터도 독립적이다. 예측은 `J_hat = g × q`, 입력 gradient는 `q × ∇g + g × ∇q`다. Gate의 의미는 기존 null→0 정책을 적용한 **학습 점수가 양수일 가능성**이다. 이 출력에는 누락 점수 처리 정책이 반영되므로 물리적 성공률은 별도로 측정해야 한다.

| Task | 사용 데이터·모델 상태 | C2 물성 |
|---|---|---|
| Lift | 동결 Saltelli 1,024행으로 학습한 기존 Hurdle B 재사용 | 질량 `mass_kg` |
| Push | 고정 8 mm Saltelli 1,024행으로 신규 Hurdle B 학습 | 테이블 마찰계수 `mu_table` |
| Insertion | 공통 구조 확정. Lift·Push 실물 실험 이후 전용 6입력·정규화와 독립 가중치를 연결할 계획 | 미선정 |

Push 원본에는 유효 J 772행과 null 252행이 있다. null 원인은 tetrahedron inversion 175행과 로봇–환경 접촉 77행이다. 원본 CSV·수집 manifest·파생 데이터의 해시를 확인했다. Push 입력 열, 물리 단위, 범위 및 min-max 정규화에는 기존 고정 8 mm 버전을 사용했다. null을 0으로 변환한 값은 기존 학습·분석용 배열에서만 사용했다. C2는 실제 시뮬레이션 점수의 기존 직접 Sobol 결과를 사용했다.

## 2. Push 학습 설정과 소요시간

기존 Lift Hurdle 구현을 불러와 Push B만 학습했다. 기존 Push M0와 같은 Saltelli 블록 분할로 개발 102블록 816행과 보류 26블록 208행을 나눴고, 208개의 보류 표본 ID와 원본·학습 점수를 전부 대조했다. 개발 블록에서만 두 학습률을 3-fold로 검토했다. 분기별 검증 BCE로 early stopping을 적용했고, 곱으로 예측한 개발 OOF RMSE로 학습률을 결정했다. 선택한 학습률에서 분기별 최적 epoch의 fold 중앙값을 두 재학습에 적용했다.

| 학습률 | 개발 OOF RMSE | Gate 최적 epoch 3개 | Quality 최적 epoch 3개 |
|---:|---:|---|---|
| 0.001 | 0.171581 | 1230, 850, 650 | 700, 620, 840 |
| 0.003 | 0.171961 | 310, 250, 190 | 230, 220, 440 |

선정 설정은 **학습률 0.001, Gate 850 epoch, Quality 700 epoch**다. Batch 64, Adam β₁=0.9·β₂=0.999·ε=1e−8, L2=0.0001, 최대 2,000 epoch, 검증 간격 10 epoch, patience 150 epoch, 최소 개선 1e−8을 사용했다. 초기화 seed는 20262124, 셔플 seed는 20262125, 블록 분할 seed는 20261124다. 가중치는 선형층별 평균 0, 표준편차 sqrt(2 / (fan_in + fan_out))인 정규분포에서 초기화했다. Bias는 0으로 초기화했다.

성공한 실행은 교차검증 12.15초, 개발 재학습 3.30초, 전체 재학습 4.11초, 전체 19.56초였다. 최초 실행의 보류 후보 집합 개수 검사가 실제 Saltelli 구조를 잘못 가정해 중단됐다. 같은 두 학습률과 같은 분할·seed로 재실행했고, 검증된 각 블록당 1개 집합을 사용했다.

## 3. 동일 보류 데이터에서 기존 Push M0와 비교

M0는 당시 개발 학습본이 저장한 보류 예측을 재사용했다. 최종 전체 학습 체크포인트는 아래 행동 선택에서 사용했다. 비교를 위한 M0 재학습은 없었다.

| 지표 | Push M0 | Push Hurdle B | B − M0 |
|---|---:|---:|---:|
| R² | 0.21555 | 0.40475 | +0.18920 |
| MAE | 0.13084 | 0.10171 | -0.02913 |
| RMSE | 0.21345 | 0.18594 | -0.02751 |
| 평균 Top-1 Regret | 0.02600 | 0.03680 | +0.01080 |
| 순위 정확도 | 63.64% | 77.69% | +14.05 pp |
| Top-1 최적 후보 선택 비율 | 69.23% | 73.08% | +3.85 pp |
| 학습 파라미터 | 2,561 | 1,538 | -1,023 |

순위 비교는 보류 Saltelli 블록의 A 행과 **행동변수 열을 하나씩 바꾼 AB 세 행**에서 수행했다. 그룹마다 세 물성이 정확히 같고 행동이 서로 다른 후보가 네 개씩 있다. 총 26집합 및 104후보이며, 9개 집합에는 원본 null이 포함됐다. 실제 학습용 점수의 동률 35쌍을 제외한 121쌍으로 순위 정확도를 계산했다. Top-1 Regret은 각 집합의 실제 최고점에서 모델이 가장 높게 평가한 후보의 실제 점수를 뺀 값이다. Hurdle은 최적 후보를 고른 집합 비율이 상승했지만, 빗나간 집합의 손실을 포함한 평균 regret은 증가했다. 이 측정은 저장된 후보를 사용하며 연속 최적화로 선택한 행동의 실제 점수는 별도로 측정해야 한다.

## 4. 최종 모델과 체크포인트

| Task | 모델 버전 | 체크포인트 | 전체 학습 행 R² / MAE / RMSE |
|---|---|---|---:|
| Lift | `lift_hurdle_final_20261206T081004Z` | [lift_hurdle_final.npz](../../validation/lift_hurdle_push_20261206T081004Z/lift/lift_hurdle_final.npz) | 0.96028 / 0.03377 / 0.09331 |
| Push | `push_hurdle_compensation8_20261208` | [push_hurdle_final.npz](artifacts/push_hurdle_final.npz) | 0.68738 / 0.07935 / 0.14350 |

표의 지표는 전체 학습 행의 적합 성능이다. Push의 보류 성능은 3절에 제시했다.

- Lift SHA-256 `de9cbb48ffaf806fd763a15c8c8bb24ccdf2f3b85c28589a476e8120dc43e56f`
- Push SHA-256 `d86403c65fccf6553cddcf74caaa4c7589139a9ae389e95a9d888f995e017434`

## 5. C0/C1/C2 행동 선택 결과

물성 조합은 C0 1,000개, C1 1개, C2 100개다. 미측정 축에는 양 끝을 포함한 등간격 10점·동일 가중치를 사용한다. 시작점 8개, 50번 갱신, 학습률 0.03, seed 20261124와 행동 범위 투영을 적용했다. Hurdle은 각 물성에서 먼저 `g × q`를 구하고 이를 평균한다.

Lift 행동은 (정상력 합 N, 파지 높이 H, 가속도 m/s²), Push 행동은 (명령 속도 m/s, 접촉 높이 H, offset W) 순서다. 물성 입력 단위는 질량 kg, 강성 N/mm, 마찰 무차원이다. J는 시뮬레이션으로 학습한 모델의 예측 기대값이다.

| Task | 조건 | 측정 물성 입력 | 선택 행동 | 예측 기대 J | 최적화 [ms] |
|---|---|---|---|---:|---:|
| Lift | C0 | 없음 | (4.57815, 0.62383, 0.05000) | 0.829072 | 728.5 |
| Lift | C1 | mass_kg=0.105, keff_N_mm=0.65, mu_table=0.55 | (5.11446, 0.91210, 0.05000) | 0.986310 | 6.9 |
| Lift | C2 | mass_kg=0.105 | (3.20449, 0.73307, 0.05000) | 0.973676 | 57.1 |
| Push | C0 | 없음 | (0.05000, 0.57795, -0.15000) | 0.752604 | 736.6 |
| Push | C1 | mass_kg=0.105, keff_N_mm=0.65, mu_table=0.55 | (0.05000, 0.55000, -0.15000) | 0.903382 | 6.9 |
| Push | C2 | mu_table=0.55 | (0.05000, 0.55427, -0.15000) | 0.850841 | 57.0 |

| Push | M0 행동 | Hurdle B 행동 | Δ 높이 [H] | M0 기대 J | B 기대 J | M0 / B 최적화 [ms] |
|---|---|---|---:|---:|---:|---:|
| C0 | (0.05000, 0.67729, -0.15000) | (0.05000, 0.57795, -0.15000) | -0.09934 | 0.660253 | 0.752604 | 881.7 / 736.6 |
| C1 | (0.05000, 0.71665, -0.15000) | (0.05000, 0.55000, -0.15000) | -0.16665 | 0.847242 | 0.903382 | 5.6 / 6.9 |
| C2 | (0.05000, 0.72823, -0.15000) | (0.05000, 0.55427, -0.15000) | -0.17396 | 0.735278 | 0.850841 | 75.6 / 57.0 |

두 Push 모델 모두 세 예시에서 명령 속도 및 offset의 하한을 선택했다. Hurdle의 접촉 높이는 세 조건 모두 낮아졌고 C1에서는 높이 하한에 도달했다. 기대 J는 각각의 모델이 선택한 행동에 대해 계산한 값이며 실제 J의 개선을 입증하지 않는다. 시간은 동일 격자·seed 및 BLAS 1스레드에서 조건별 1회 측정한 최적화 시간이다. 노트북의 지연시간은 별도 측정해야 한다.

## 6. 노트북 이전 및 실물 연동

- 새 아카이브 `/home/rllab/selective_probing_minimal_sim/deployment/lift_push_selector_unified_hurdle_20261208.tar.gz`
- 외부 체크섬 `/home/rllab/selective_probing_minimal_sim/deployment/lift_push_selector_unified_hurdle_20261208.tar.gz.sha256`
- 실물 인계 `/home/rllab/selective_probing_minimal_sim/docs/LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md`
- [패키지 README](../../deployment/lift_push_selector_unified_hurdle_20261208/README.md) · [버전·해시·C2·데이터 출처](../../deployment/lift_push_selector_unified_hurdle_20261208/bundle_info.json) · [실제 기준 실행 여섯 건](../../deployment/lift_push_selector_unified_hurdle_20261208/reference_results.json)

별도 디렉터리에 압축을 풀어 Python 3.12.3과 NumPy 2.5.3의 격리 환경에서 검증했다. MuJoCo·ROS 모듈 없이 여섯 조합을 실행했고, 모델 해시·격자·물성 입력·행동 범위를 확인했다. Lift의 행동과 예측은 이전 패키지의 기록과 일치했다. B는 패키지의 기본 Push 모델이며 M0는 이전 패키지의 비교용 체크포인트로 보존돼 있다.

```bash
sha256sum -c lift_push_selector_unified_hurdle_20261208.tar.gz.sha256
tar -xzf lift_push_selector_unified_hurdle_20261208.tar.gz
cd lift_push_selector_unified_hurdle_20261208
sha256sum -c SHA256SUMS
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -B run_selector.py --task push --condition C2 --estimates '{"mu_table":0.55}' --json
```

인계 문서에 동결 물성·행동 범위, 초기 정렬·접근, Task별 J 계산과 평가 구간, CLI·Python API 및 실물 좌표계·단위 확인 절차를 정리했다. Push의 8 mm는 최초 접촉 뒤 70 mm 전진 명령에 비례해 적용되는 시뮬레이션 위치 보정이며, 후퇴는 마지막 명령 높이에서 시작한다. 하드웨어에서 같은 보정이 필요한지는 별도로 확인한다.

## 7. 적용 한계와 산출물

- Push 보류 평가는 동일한 8 mm 수집 설계 내부의 블록 보류다. 새 Hurdle이 제안한 연속 행동에 대한 시뮬레이션 점수와 실물 점수는 이번 작업에서 측정하지 않았다.
- 실제 센서로 추정한 질량·강성·마찰의 단위와 적용 범위, 양쪽 패드 정상력 합의 보정, base·table·TCP 좌표 변환, 로봇의 속도·힘 한계를 실물 제어 계층에서 확인해야 한다.
- Insertion은 Lift·Push 실물 실험 이후 같은 Hurdle 학습 코드를 Task 전용 입력에 연결할 예정이다. 현재 Insertion 학습본과 C2 선정은 없다.
- [공통 코드를 사용하는 Push 학습 진입점](train_push_hurdle.py) · [학습 설정·분할·CV](artifacts/selection.json) · [학습 메타데이터](artifacts/final_training.json) · [보류 성능·순위](artifacts/comparison.json) · [보류 예측 NPZ](artifacts/predictions.npz)
- [이전 패키지 빌더](../../deployment/build_unified_hurdle_20261208.py) · [동일 환경에서 실행한 M0 기준](artifacts/m0_selector_reference.json) · [8 mm Push 수집 보고서](../push_compensation8_20261208/artifacts/PUSH_COMPENSATION8_REPORT.md)
