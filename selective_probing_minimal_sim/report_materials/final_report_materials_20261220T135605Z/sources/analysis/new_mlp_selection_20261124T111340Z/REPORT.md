# 새 Saltelli 데이터 MLP 학습 및 행동 선택 오프라인 검증

상태: 데이터 준비·Task별 학습·블록 분리 예측 검증·기존 선택기 연결·6개 사례 오프라인 검증 완료. 신규 MuJoCo/ROS/Insertion 실행 없음. 기존 연구설계·물리·점수식·기존 모델/분석 파일 변경 없음.

## 데이터와 버전

입력 원자료: `/home/rllab/selective_probing_minimal_sim/analysis/lift_push_final_20261122T112342Z/{lift,push}_main/`. 점수 파생 자료와 C2 근거: `/home/rllab/selective_probing_minimal_sim/analysis/lift_push_resume_20261123T061755Z`. 기존 A/B 데이터와 혼합하지 않았다.

|Task|행/기저 블록|설계 seed|유효 J=0|유효 J=1|유효 부분 점수|원본 null|파생 J=0|
|---|---:|---:|---:|---:|---:|---:|---:|
|Lift|1024 / 128|2026112203|415|44|551|14|429|
|Push|1024 / 128|2026112204|0|0|815|209|209|

Lift는 F=[0.3,6.0] N, 높이=[0.55,1] H, 가속도=[0.05,0.20] m/s², 압축 페널티 margin=0 버전이다. 이전 Lift의 F≤3 N·margin=10% 모델/독립 평가는 같은 버전의 평가 근거로 사용하지 않았다. Push의 범위·물리·점수는 유지됐다.

물성은 질량 [0.010,0.200] kg, 목표 k_eff [0.3,1.0] N/mm, μ_table [0.1,1.0]. Push 행동은 속도 [0.01,0.05] m/s, 높이 [0.55,0.90] H, offset [-0.15,0.15] W. 질량의 저장·API 단위는 kg이며 강성은 설계 목표 좌표다.

Lift null14개는 메시 반전이다. Push null209개는 메시 반전91·robot_environment_contact82·release_not_observed36이다. 명시적으로 승인된 유형만 파생 목표값 0으로 처리했으며 원래 J/null/status/error/failure_reason과 블록·A/AB/B·seed를 보존했다. 유효 J는 그대로 사용했다. 결과는 실행 오류 벌점을 포함한 파생 목표 J에 대한 회귀다.

## 학습 및 검증

학습 구현은 `/home/rllab/selective_probing_minimal_sim/analysis/a1_a4_20261117T103914Z/mlp.py` 및 `run.py::train`을 재사용했다. 6→64→32→1, hidden tanh, 연속 회귀 sigmoid 출력, MSE+L2(0.0001), mini-batch Adam, batch=64. 구조를 유지하고 lr=0.003/0.001 두 후보만 비교했다. 최대2000 epoch, patience150, 10 epoch마다 개발 오차 평가.

입력은 각 승인 범위로 (x-low)/(high-low) 정규화했다. seed=20261124로 128개 기저 블록을 분할: 개발102블록/816행, 보류26블록/208행. 개발 블록 내부 3-fold RMSE로 학습률 선택, 선택 후보의 fold별 최적 epoch 중앙값으로 재학습했다. 보류 데이터는 선택에 사용하지 않았다. 기저 블록 내부 A/AB/B는 항상 같은 split에 있다. 유한 Sobol 설계의 블록 간 의존성까지 제거한 독립 실험은 아니다.

검증용 모델(`*_validation_model.npz`)은 816행 학습, 최종 선택용 모델(`*_model.npz`)은 같은 설정으로 1024행 재학습했다. 아래 보류 성능은 검증용 모델의 결과이며 최종 모델의 독립 성능을 뜻하지 않는다. 검증 모델 seed=20262124, 최종 모델 seed=20263124.

|Task|선택 lr|epoch|inner pooled RMSE|보류 MAE|보류 RMSE|보류 R²|
|---|---:|---:|---:|---:|---:|---:|
|lift|0.003|440|0.122247|0.083914|0.169244|0.868589|
|push|0.001|1650|0.200082|0.110227|0.178857|0.778661|

|Task/보류 부분집합|n|MAE|RMSE|R²|
|---|---:|---:|---:|---:|
|lift / 원래 유효 J=0|83|0.066797|0.166226|—|
|lift / 원래 null→0|5|0.007971|0.009890|—|
|lift / 원래 0<J<1|108|0.105078|0.181408|-0.138443|
|lift / 원래 J=1|12|0.043475|0.095673|—|
|push / 원래 유효 J=0|0|—|—|—|
|push / 원래 null→0|49|0.072931|0.106074|—|
|push / 원래 0<J<1|159|0.121720|0.195910|0.177671|
|push / 원래 J=1|0|—|—|—|

상수 부분집합의 R²는 정의되지 않아 —로 표시했다. 전체 R²가 높아도 연속 부분 점수 정밀도가 충분하다고 볼 수 없다. Lift 부분 점수 R²는 음수이며 해당 부분집합의 평균 예측보다 제곱오차가 크다. Push 유효 부분 점수 R²도 약0.178이다. 단일 보류 split이고 실제 독립 시뮬레이션 평가를 추가하지 않았다.

### 과대예측 진단

아래는 보류 검증용 모델의 특정 6차원 입력 예측이며 C0/C2의 주변화 기대값이 아니다.

|Task/표본|예측|실제 원본 J|오차|원본 상태/원인|
|---|---:|---:|---:|---|
|lift/lift_0615|0.783816|0.0|0.783816|completed_physical_failure; bilateral_contact_lost_rise|
|lift/lift_0377|0.729750|0.0|0.729750|completed_physical_failure; bilateral_contact_lost_rise|
|push/push_0091|0.908369|0.14581074573789782|0.762558|completed; |
|push/push_0359|0.743457|0.04662349336810127|0.696833|completed; |

Push 보류 표본의 높은 속도 영역(0.03667~0.05 m/s)은 n=70, 평균 예측−J=+0.06690이며 낮은 속도 영역은 n=70, −0.00152다. 높은 접촉 높이 영역(0.78333~0.90 H)은 n=64, bias=+0.07573이고 낮은 영역은 n=56, −0.02214다. 이 값은 null→0 목표를 포함한 서술 통계이며 입력 6개가 함께 변하고 블록 의존성이 있으므로 원인·일반적 우위로 단정하지 않는다. 전체 영역별 값과 대표 사례의 물성·행동·원래 실패 정보는 `prediction_diagnostics.json`에 저장했다. 새 모델로 기존 행동 순위 문제가 해결됐다는 근거는 없다.

## 기존 선택기 연결과 C2

`selector_adapter.py`는 해시를 확인한 `/home/rllab/selective_probing_minimal_sim/analysis/b1_b5_20261117T112513Z/selector.py`를 그대로 호출한다. 런타임 설정으로 새 아티팩트 경로와 승인된 Lift 정규화 범위만 연결한다. C2는 새 Sobol 결과의 물성 ST 점추정 1위만 사용한다: Lift=질량, Push=테이블 마찰. 기존 모델과 선택기는 덮어쓰지 않았다.

Lift 질량−차순위 ST 차이 95% CI=[0.2140,0.5805]. Push 마찰−질량 ST 차이 95% CI=[−0.07576,0.36383]이므로 Push 마찰은 통계적으로 확실한 1위가 아닌 점추정 선택이다. 기존 Push C2=질량과 구분하며 Sobol을 재계산하지 않았다.

C0/C1/C2 모두 같은 최종 Task 모델·행동 영역·초기점 규칙·seed를 사용한다. 미측정 축은 양 끝점 포함10개 균등격자이며 C0=1000조합, C1=1조합, C2=100조합. 등가중 이산 평균은 연속 균등분포 적분의 근사다. 8 starts, 50 Adam ascent updates, lr=0.03, 매 업데이트 후 [0,1] projection. 시작점마다 0~50단계에서 방문한 최고값을 보존하고 전체 최고를 반환한다. 모델 가중치는 read-only로 고정하며 행동에 대해서만 미분한다.

### 실제 실행한 6개 오프라인 사례

C1 모의 추정값은 m=0.105 kg(105 g), k_eff=0.65 N/mm, μ=0.55. C2는 Lift에서 m=0.105 kg만, Push에서 μ=0.55만 전달했다. C0는 추정값을 전혀 전달하지 않았다. 실제 센서나 probing 추정 결과가 아니다.

|Task/조건|알려진 모의 물성|물리 행동 3개|예측 기대 J|
|---|---|---|---:|
|lift/C0|없음|F=4.323865 N, h=0.550000 H, a=0.200000 m/s²|0.921426|
|lift/C1|{'mass_kg': 0.105, 'keff_N_mm': 0.65, 'mu_table': 0.55}|F=3.618062 N, h=0.715848 H, a=0.200000 m/s²|0.998862|
|lift/C2|{'mass_kg': 0.105}|F=3.314197 N, h=0.550000 H, a=0.200000 m/s²|0.997474|
|push/C0|없음|v=0.049280 m/s, h=0.658041 H, offset=0.017703 W|0.909515|
|push/C1|{'mass_kg': 0.105, 'keff_N_mm': 0.65, 'mu_table': 0.55}|v=0.050000 m/s, h=0.660293 H, offset=0.019687 W|0.988861|
|push/C2|{'mu_table': 0.55}|v=0.050000 m/s, h=0.655728 H, offset=0.020987 W|0.967403|

6개 모두 범위·미분·평균 목적함수·8개 동일 초기점/예산·최고 방문값 반환을 확인했다. C0 반복 호출은 동일 결과였고, C0/C2에 허용되지 않는 추가 물성을 넣으면 거부했다. C1은 세 모의 추정값, C2는 선택 물성만 격자에 고정됐다. 가중치 배열의 전후 해시는 같고 쓰기 금지 상태였다. 62개 보호 입력/기존 산출물 파일 해시가 유지됐다.

Lift 3조건 모두 가속도 상한, C0/C2는 높이 하한을 선택했다. Push C1/C2는 속도 상한을 선택했다. 경계 선택은 MLP 내부 목적함수 최적화 결과이며 실제로 적절한 행동이거나 전역 최적이라는 증거가 아니다. C0/C2 예측 기대 J는 미측정 물성 평균이고 C1은 특정 모의 물성 예측이다. 서로 같은 특정 시나리오의 실제 J처럼 비교하지 않는다.

원래의 Task 점수와 선택된 새 행동에 대한 실제 실행값은 이번에 얻지 않았다. 따라서 C0/C1/C2의 실제 평균 J·행동 순위·개선 효과는 미확인이다. 기존 독립 평가의 Lift는 버전이 다르고, Push도 새 선택 행동의 실제 점수를 제공하지 않으므로 새 정책 검증으로 대체하지 않았다.

## 산출물 및 호출

- `workflow.py`: 버전/원본 대응 및 구조 확인, 기존 A 학습 재사용. 기존 준비/구버전 null 변환/Sobol 함수는 호출하지 않는다.
- `*_data.csv/.npz`, `input_provenance.json`, `protected_inputs.json`: 실제 단위 입력, 파생 목표 및 원래 상태·해시.
- `*_model.npz`, `*_validation_model.npz`, `*_normalization.json`, `run_config.json`, `*_development.json`, `*_splits.json`, `*_refit_history.json`: 모델·전처리·선택 설정·학습 이력.
- `*_metrics.json`, `*_heldout_predictions.csv`, `prediction_diagnostics.json`, `heldout_predictions.png`: 실제 보류 예측과 오차 진단. 기존 A에서 재사용한 metrics의 공통 limitations 중 Push 문구는 Push에만 해당하고, Lift null 정책은 본 보고서/입력 provenance를 따른다.
- `selector_adapter.py`: 새 버전 선택 API/CLI. `selection_examples.json`, `optimization_per_start.csv`: 정규화/실제 단위 행동·seed·기대 J·전체 trace 및 시작점별 초기/최종/최고 목적값.
- `test_workflow.py`, `test_adapter.py`, `training_verification.json`, `offline_verification.json`, `artifact_manifest.json`: 실행 검증과 최종 파일 해시.

실행 예시(MLP 최적화만 수행):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B \
  /home/rllab/selective_probing_minimal_sim/analysis/new_mlp_selection_20261124T111340Z/selector_adapter.py \
  --task push --condition C2 --estimates '{"mu_table":0.55}' --seed 20261124
```

Python API: 이 디렉터리를 모듈 탐색 경로에 넣은 뒤 `from selector_adapter import ActionSelector`; `ActionSelector("push").select("C2", {"mu_table": 0.55}, seed=20261124)`.

환경: Python 3.12.3, NumPy 2.5.3, 실행기 `/home/rllab/selective_probing_sim/.venv/bin/python`. 학습/검증 모두 BLAS·OMP=1 thread, Python -B 사용. 재현 스크립트는 기존 산출물이 있으면 덮어쓰지 않고 중단한다.

## 남은 확인 사항

연속 점수·실패 전이 영역의 오차와 과대예측이 남는다. 새 정책의 실제 성능, Push 행동 순위 개선, 경계 행동의 적절성, 실제 probing 오차 및 PiPER 힘 보정/제어 연동은 미검증이다. 이번 범위를 넘어서는 재학습·실험·설계 변경은 진행하지 않았다.
