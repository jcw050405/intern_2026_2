# Lift Hurdle 최종 학습·MuJoCo 대응 평가 및 Push 속도 파일럿

## 1. Lift Model B 최종 학습

Gate와 Quality는 각각 6→32→16→1, 은닉 tanh·tanh, 출력 sigmoid의 독립 MLP다. 각각 769개, 합계 1,538개의 학습 파라미터를 갖는다. Gate는 파생 J>0의 이진 BCE, Quality는 양수 J의 연속 Soft-label BCE로 학습한다. 두 출력의 곱을 최종 예측으로 사용한다.

최종 학습은 기존 1,024행을 사용했고 Gate 1,024행, Quality 595행이었다. 기존 원본 null 14행을 파생 학습 점수 0으로 유지했다. LR 0.001, Gate 440 epoch, Quality 620 epoch, 고정 seed 20262124, 셔플 seed 20262125, 배치 64, Adam (.9, .999, ε 1e−8), 가중치 L2 0.0001을 이전 선정 그대로 적용했다. 가중치는 기존 fan-in/fan-out 방식의 정규분포, bias는 0으로 초기화했다. 교차검증 및 추가 설정 탐색은 없었다.

학습 총 2.43 s. 전체 학습행에 대한 R² 0.96028, MAE 0.03377, RMSE 0.09331였다. 모두 학습에 포함된 행의 적합도다. [Gate·Quality 체크포인트](lift/lift_hurdle_final.npz) · [학습 설정·해시](lift/final_training.json) · [정규화](lift/normalization.json)

## 2. Model B 행동 선택기

입력 순서는 질량 kg, 목표 강성 N/mm, 테이블 마찰, 파지 정상력 합 N, 높이 H 비율, 상승 가속도다. 물리→[0,1] min-max 정규화를 유지했다. 기존 endpoint 포함 등간격 10점과 등가중 평균, 시작점 8개, seed 20261124, 50회 Adam 갱신, lr 0.03 및 [0,1] 행동 투영, 방문한 점 중 최고 기대 J 반환을 재사용했다. C0는 1,000조합, C1은 전달된 세 물성 1조합, C2는 질량만 전달해 100조합을 사용했다.

각 물성 조합에서 Gate와 Quality 곱을 먼저 계산해 평균하고, 입력 미분은 이전에 검증한 곱의 미분법을 사용한다. 운영용 모델과 선택기는 보존했다. 아래 예시는 전체 체크포인트를 읽어 물리 입력 하나의 점수를 추론하고 C2 행동을 선택한다.

```bash
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python
L=validation/lift_hurdle_push_20261206T081004Z/lift
"$PY" -B "$L/final_model.py" predict --inputs '[[0.105,0.65,0.55,4.2,0.7,0.1]]'
OPENBLAS_NUM_THREADS=1 "$PY" -B "$L/final_model.py" select --condition C2 --estimates '{"mass_kg":0.105}'
```

### 조건별 선택 연산 시간

| 조건 | 기존 MLP 중앙값 (ms) | Model B 중앙값 (ms) | 측정한 대응 호출 수 |
|---|---:|---:|---:|
| C0 | 760.39 | 636.72 | 1 |
| C1 | 5.02 | 6.25 | 98 |
| C2 | 54.60 | 55.12 | 98 |

기존 모델의 보관된 행동을 같은 설정에서 재현하면서 두 선택기의 호출 시간을 계측했다. C0는 물성 입력이 없는 동일 선택 한 번을 98개 시나리오에 공유했고 C1·C2는 각각 98호출이다. 모델 로딩과 물리 실행은 이 시간에 포함하지 않는다.

## 3. Lift MuJoCo 대응 비교

계획 294회, 종료 288회, 상태 `attempts_finished`. 기존 98개 시나리오와 3가지 Oracle 조건에서 Model B 행동을 사용했다. 실제 물성·시나리오 seed 2026112401·초기 상태·물리와 평가 규칙을 기존 동결 소스로 고정했다. 기존 CSV의 평균 J는 C0 0.796535, C1 0.884081, C2 0.867523이었다. 기존 모델의 물리 회차는 재실행하지 않았다.

기존 평가에서 승인된 메시 반전 null은 분석용 0으로 처리하고, 원본 null 및 다른 실패 상태는 원자료와 결과표에서 보존한다. 기존 평균은 전체 기존 98행, Model B 평균은 완료된 96행을 사용한다. 대응 변화량과 개선·악화 비율은 두 모델에 점수가 있는 동일한 96쌍에서 계산했다. 절대 차이 1e−12 이하를 동률로 처리했다. 표준편차는 표본 표준편차다.

| 조건 | 기존 평균 J | 기존 SD | Model B 평균 J | B SD | 대응 평균 B−기존 | 개선 | 악화 | 동률 | 대응쌍 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C0 | 0.79654 | 0.24594 | 0.84872 | 0.24791 | 0.05322 | 87.5% | 8.3% | 4.2% | 96 |
| C1 | 0.88408 | 0.20875 | 0.87863 | 0.25769 | -0.00445 | 71.9% | 11.5% | 16.7% | 96 |
| C2 | 0.86752 | 0.21168 | 0.87320 | 0.25685 | 0.00698 | 80.2% | 17.7% | 2.1% | 96 |

세 조건이 모두 비교 가능한 동일 시나리오 95개에서 조건 간 차이를 계산했다. 회복 비율은 (C2−C0)/(C1−C0)이며 분모가 아주 작거나 0 이하이면 N/A다.

| 모델 | C2−C0 | C1−C2 | C1−C0 | 회복 비율 |
|---|---:|---:|---:|---:|
| 기존 MLP | 0.07100 | 0.01689 | 0.08789 | 80.8% |
| Model B | 0.02445 | 0.00543 | 0.02988 | 81.8% |

선택한 행동과 그 시나리오의 실제 물성에서 점수 모델을 다시 평가한 point 예측을 실제 J와 비교했다. 선택기 내부의 물성 평균 예측과 실제 J의 차이도 원시 결과에 기록한다.

| 모델 | 조건 | point 예측 MAE | RMSE | 편향 (예측−실제) | 물리 실패 상태 | 수치 실패 | 실측 J=0 |
|---|---|---:|---:|---:|---:|---:|---:|
| 기존 | C0 | 0.13150 | 0.18576 | 0.13150 | 13 | 3 | 3 |
| 기존 | C1 | 0.06036 | 0.09868 | 0.06034 | 14 | 0 | 2 |
| 기존 | C2 | 0.07019 | 0.09470 | 0.07019 | 14 | 0 | 2 |
| B | C0 | 0.05561 | 0.14302 | -0.00201 | 20 | 0 | 5 |
| B | C1 | 0.04719 | 0.15915 | 0.04008 | 22 | 0 | 5 |
| B | C2 | 0.05116 | 0.16032 | 0.03866 | 15 | 0 | 5 |

수치·물리 실패의 세부 원인 및 시나리오별 변화량은 아래 결과에 있다. 이번 데이터는 기존 시나리오의 대응 재평가이며 신규 미사용 시나리오 검증이 아니다. [조건별 요약](lift/lift_summary.json) · [시나리오×조건 대응 CSV](lift/lift_paired_rows.csv) · [시나리오별 조건 비교 CSV](lift/lift_scenario_comparisons.csv)

**중단된 회차 6개.** 첫 실행 세션이 도중에 종료돼 아래 회차의 물리 평가가 끝나지 않았다. 완료 봉인과 최종 궤적이 없는 중간 기록을 보존했다. 실험 입력이 미실행인 나머지 회차를 별도 프로세스에서 이어갔다. 중단된 회차는 점수나 물리·수치 실패로 집계하지 않았다. 재시도는 별도 사용자 승인 대기다.

`lift_S009_C1`, `lift_S009_C2`, `lift_S010_C0`, `lift_S010_C1`, `lift_S010_C2`, `lift_S012_C0`

**Lift 채택 판단 보류.** 완료된 대응쌍에서 C0는 +0.05322, C2는 +0.00698 개선됐고 C1은 −0.00445였다. C1은 개별 개선 비율이 71.9%였으나 S035의 J가 0.98206에서 0으로 떨어지는 사례가 있었다. 공통 95개 시나리오에서 C2/C0 간 절대 격차는 0.07100에서 0.02445로 줄었고, C2의 회복 비율은 80.8%에서 81.8%가 됐다. 중단 6회로 98개 시나리오의 대응 비교가 완결되지 않았고, 운영 선택기는 유지한다.

- [lift_01_mean_J](lift/figures/lift_01_mean_J.png)
- [lift_02_J_distributions](lift/figures/lift_02_J_distributions.png)
- [lift_03_paired_J_change](lift/figures/lift_03_paired_J_change.png)
- [lift_04_point_prediction_vs_actual](lift/figures/lift_04_point_prediction_vs_actual.png)
- [lift_05_selector_time](lift/figures/lift_05_selector_time.png)
- [lift_06_model_B_selected_actions](lift/figures/lift_06_model_B_selected_actions.png)
- [lift_07_model_B_training_loss](lift/figures/lift_07_model_B_training_loss.png)

## 4. Push 파일럿 6회

이전 스트레스 시험에 사용한 `push_0480`의 정확한 입력과 보정 파일을 재사용했다. 표의 속력과 방향 속도는 명령 Push 구간에서 매 물리 스텝을 관측했다. 해제 구간의 속도는 별도로 기록했다. 질량 156.9174 g, 목표 강성 0.629346 N/mm, 테이블 마찰 0.602404, 높이 0.767905 H, 오프셋 −0.018197 W는 표시용으로 반올림했다.

| 명령 (m/s) | 최대 EE 속력 (m/s) | +X 평균 (m/s) | 최종 오차 (mm) | Q_pos | J | 상태 |
|---:|---:|---:|---:|---:|---:|---|
| 0.05 | 0.0498 | 0.0481 | 3.015 | 0.78947 | 0.78947 | completed |
| 0.10 | 0.0999 | 0.0919 | 3.374 | 0.74959 | 0.74959 | completed |
| 0.20 | 0.2010 | 0.1662 | 3.719 | 0.70859 | 0.70859 | completed |
| 0.50 | 0.4570 | 0.2910 | 3.906 | 0.68546 | 0.68546 | completed |
| 1.00 | 0.6431 | 0.3342 | 3.425 | 0.74367 | 0.74367 | completed |
| 2.00 | 0.6559 | 0.2995 | 4.015 | 0.67166 | 0.67166 | completed |

| 명령 (m/s) | 물체 이동 XYZ (mm) | 낙하 / 계수 | 재접촉 | 최대 적용 침투 (mm) | 관측 최소 flex 체적비 |
|---:|---|---|---:|---:|---:|
| 0.05 | (66.996, 0.256, 0.013) | False / 1 | 5 | 0.327 | 0.906 |
| 0.10 | (66.876, 1.276, 0.027) | False / 1 | 7 | 0.326 | 0.876 |
| 0.20 | (66.967, 2.152, 0.017) | False / 1 | 7 | 0.451 | 0.840 |
| 0.50 | (66.542, 1.815, 0.020) | False / 1 | 5 | 0.692 | 0.620 |
| 1.00 | (67.357, 2.179, -0.011) | False / 1 | 4 | 0.880 | 0.489 |
| 2.00 | (67.213, 2.890, -0.013) | False / 1 | 7 | 0.819 | 0.495 |

시험 6회에서 유효 J 6회, 수치 실패 0회, 물리 실패 상태 0회를 기록했다. MuJoCo 경고는 0건이었다. 재접촉은 해제 단계에서만 기록됐고, 각 회차는 0.3 s 연속 비접촉 평가에 도달했다.
EE 위치·속도와 목표 위치의 기준은 기존 제어기가 명령하는 link6 원점이다. 각 스텝에서 목표·실제 위치, +X 속도·전체 속력, 물체 질량가중 이동 속도, 목표 추종 오차 및 시뮬레이션 팔 액추에이터 토크를 보존했다. Q_pos는 최종 목표 XY 오차의 위치 점수이며, 낙하 계수와 해제 평가를 거쳐 최종 J가 기록된다. [케이스별 결과](push/p1_results.json) · [수치 및 동일 초기상태 검증](push/verification.json)


상한 명령 2.00 m/s에서 실제 +X 평균은 0.2995 m/s였다. 명령 중 최대 위치 추종 오차는 61.24 mm, 해제 이후 최대 속력은 0.7645 m/s였다. 명령 단계 종료 시 물체는 +X로 5.12 mm 이동했다. 이 결과로는 명령 주행 속도와 실제 접촉 속도를 같은 변수로 해석하기 어렵다.
파일럿은 동일 대표 조건 1개에 대한 결과다. 본수집 전에는 연구 변수를 명령 속도로 해석하는 범위와 안정성·추종 유효성 기준을 명시할 것을 권고한다. 현재 결과만으로 전체 Saltelli 수집을 승인할 근거는 부족하다. 확정 범위 [0.05, 2.00] m/s를 유지하고 신규 1,024회 실행은 별도 사용자 승인에 따른다.

- [01_command_vs_actual_ee_speed](push/figures/01_command_vs_actual_ee_speed.png)
- [02_ee_speed_time_by_command](push/figures/02_ee_speed_time_by_command.png)
- [03_target_vs_actual_ee_position](push/figures/03_target_vs_actual_ee_position.png)
- [04_command_vs_final_J](push/figures/04_command_vs_final_J.png)
- [05_command_vs_final_target_error](push/figures/05_command_vs_final_target_error.png)

## 5. 복원된 기존 Viewer 실행

다음 명령은 기존 시각화 메시·카메라·타임라인을 사용하는 표준 `minimal_scene/replay_episode.py`를 호출한다. 좌상단은 J 구성항, 창 닫기는 다음 궤적이다.

```bash
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python
replay() { "$PY" -B minimal_scene/replay_episode.py "$@"; }
```

**Model B 개선 · S070**. old_C0 J=0.00000, new_C0 J=0.25893.

```bash
replay "validation/ab_independent_20261124T115800Z/episodes/lift/lift_S070_C0" \
  "validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S070_C0"
```

**Model B 악화 · S035**. old_C1 J=0.98206, new_C1 J=0.00000.

```bash
replay "validation/ab_independent_20261124T115800Z/episodes/lift/lift_S035_C1" \
  "validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S035_C1"
```

**Model B C2가 C0보다 높음 · S046**. old_C0 J=0.57616, new_C0 J=0.00000, old_C2 J=0.76126, new_C2 J=0.92816.

```bash
replay "validation/ab_independent_20261124T115800Z/episodes/lift/lift_S046_C0" \
  "validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S046_C0" \
  "validation/ab_independent_20261124T115800Z/episodes/lift/lift_S046_C2" \
  "validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S046_C2"
```

**관측 J=0 · S035**. old_C1 J=0.98206, new_C1 J=0.00000.

```bash
replay "validation/ab_independent_20261124T115800Z/episodes/lift/lift_S035_C1" \
  "validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S035_C1"
```

Push는 기존 점수 소스 해시 목록의 오타를 실행 중에만 보완한다. 아래 래퍼가 실제 점수 소스를 확인한 뒤 `minimal_scene/replay_episode.py`를 실행한다. 원본 Viewer 코드, 그래픽 경로, 속도, 외형과 파일럿 기록은 그대로다.

```bash
replay_push() { "$PY" -B "validation/lift_hurdle_push_20261206T081004Z/push/replay_p1.py" "$@"; }
```

**Push 개별 재생**

```bash
replay_push "validation/lift_hurdle_push_20261206T081004Z/push/push_0p05"
replay_push "validation/lift_hurdle_push_20261206T081004Z/push/push_0p10"
replay_push "validation/lift_hurdle_push_20261206T081004Z/push/push_0p20"
replay_push "validation/lift_hurdle_push_20261206T081004Z/push/push_0p50"
replay_push "validation/lift_hurdle_push_20261206T081004Z/push/push_1p00"
replay_push "validation/lift_hurdle_push_20261206T081004Z/push/push_2p00"
```

**Push 순차 재생**

```bash
replay_push "validation/lift_hurdle_push_20261206T081004Z/push/push_0p05" "validation/lift_hurdle_push_20261206T081004Z/push/push_0p10" "validation/lift_hurdle_push_20261206T081004Z/push/push_0p20" "validation/lift_hurdle_push_20261206T081004Z/push/push_0p50" "validation/lift_hurdle_push_20261206T081004Z/push/push_1p00" "validation/lift_hurdle_push_20261206T081004Z/push/push_2p00"
```

## 6. 생성 및 수정 파일

- `lift/`에 최종 체크포인트·정규화·학습 곡선·최종 학습 및 선택기 코드, 기존 실행에서 복사한 동결 소스·보정, 294행 설계, 대응 실행의 episodes·로그·봉인과 분석 CSV·JSON·그림을 저장했다.
- `push/`에 파일럿 입력·계측·러너, 스텝별 압축 CSV, 각 회차 trajectory·결과·분석 CSV/JSON, 그림을 저장했다.
- 원본 데이터, 기존 및 비교용 체크포인트, 기존 평가, Sobol 결과, Viewer 코드와 운영 선택기는 보존했다. 연구 결정·기술 현황 문서는 이번 결과 상태만 갱신했다.

## 7. 다음 작업

- Lift Model B 운영용 최종 채택 및 배포 범위 결정.
- Push 동작 유효성 기준과 신규 Saltelli 1,024회 수집 승인 여부 결정.
