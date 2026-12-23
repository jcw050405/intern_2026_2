# Task-aware Selective Probing for Deformable Object Manipulation

POSTECH 종합설계의 코드, 동결 실험 버전, 학습 모델과 연구 기록을 2026년 12월 23일 기준으로 보존했다. 연구를 다시 시작할 때 [12월 19일 최종 세 Task 요약](selective_probing_minimal_sim/analysis/FINAL_THREE_TASK_SUMMARY_20261219.md) 및 [12월 21일 최종 시각화](selective_probing_minimal_sim/analysis/final_presentation_visualization_20261221/FINAL_VISUALIZATION_REPORT.md)부터 읽는다.

## 1. 연구 배경 및 목적

변형 물체를 조작할 때 질량·유효 강성·마찰을 모두 측정하면 탐색 동작과 시간이 증가한다. Task별 점수에 크게 영향을 주는 물성을 직접 Sobol 분석으로 선택하고, 제한된 관측을 조건으로 기대 성능이 높은 행동을 최적화하는 것이 목표다. PiPER와 MuJoCo 변형 물체를 이용하여 Lift, Push, Insertion을 비교한다. 현 결과는 시뮬레이션 및 오프라인 추론이며 실물 물성 추정, 로봇 제어 및 실물 평가가 후속 단계다.

연구 순서는 시편 모델·재료 보정 → Saltelli 물성/행동 설계 → 시뮬레이션 및 점수 관측 → 직접 Sobol → Hurdle MLP → C0/C1/C2 기대 점수 최대화 → 보류 평가와 독립 실행 평가이다.

## 2. 전체 구조

아래는 selective_probing_minimal_sim/ 기준이다.

| 위치 | 역할 |
|---|---|
| minimal_scene/ | MuJoCo 장면, 물리·제어·접촉·IK·강성 보정, 데이터 수집, 점수, 재생 코드 및 테스트 |
| robot_models/mujoco_menagerie/agilex_piper/ | PiPER MJCF와 OBJ/STL 필수 에셋, MIT 라이선스 |
| data_collection/ | 설계, 동결 소스, 설정·실험 결과, 과거 및 최종 Push/Insertion |
| analysis/ | Sobol, MLP, 행동 선택, PCA·시각화 및 최종 보고 |
| validation/ | 물리 검증·파일럿·독립 C0/C1/C2 평가 |
| benchmarks/ | CPU/GPU 검증 스크립트 및 기록 |
| deployment/ | Lift·Push 오프라인 선택기 및 이전 버전 |
| overnight/insertion_20261217/ | 최종 Insertion 수집·복구·후처리·선택기 |
| docs/ | 설계, 결정, 연구 인수인계, 실험 이력 |
| report_materials/final_report_materials_20261220T135605Z/ | 최종 보고서 근거 자료, 데이터 표와 출처 |
| history/ (저장소 루트) | 초기 장면, 이전 압축파일의 소스, 연구 및 인계 문서 |

과거 Grasp/Drag는 개발 기록이다. 11월 수집과 12월 6일 Push, 12월 8일 Push 및 12월 18일 Insertion을 구별한다. 최종 범위의 기준은 각 동결 소스, design/manifest.json 및 원본 입력이다.

## 3. 환경 설치 및 기본 실행

실험 데스크톱은 Ubuntu, Python 3.12.3, MuJoCo 3.13.0 CPU 및 NumPy 2.5.3을 사용했다. Saltelli 생성은 SciPy 1.16.3, 시각화는 Matplotlib 3.11.2를 별도 패키지 경로에 설치한 기록이 있다. 실제 PiPER 연동은 별도 Ubuntu ROS 2 Jazzy/CAN 환경의 연구 인계 범위다.

~~~bash
git clone https://github.com/jcw050405/intern_2026_2.git
cd intern_2026_2
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd selective_probing_minimal_sim
python -B minimal_scene/smoke.py
python -m mujoco.viewer --mjcf=minimal_scene/model/scene.xml
~~~

최소 장면과 PiPER 최종 수집은 구별한다. 공통 코드의 단일 Task 예시이며 최종 범위는 반드시 동결 버전을 참조한다. 출력은 새 폴더로 지정한다.

~~~bash
python -B minimal_scene/lift_task.py --output /tmp/probing_lift_test
python -B minimal_scene/push_task.py --output /tmp/probing_push_test
python -B minimal_scene/insertion_task.py --output /tmp/probing_insertion_test --dt 0.00025
~~~

원본 스크립트 및 생성 XML에 데스크톱 절대 경로가 남아 있다. 재실행할 때 별도의 실행용 복제본에서 경로를 맞춘다. 실험 당시의 중단 상태나 기존 결과 가드를 보존했다.

## 4. 물성 및 행동변수

45 mm 정육면체, 그리퍼 마찰 0.5. 세 공통 물성은 독립 균등분포의 mass_kg 0.010–0.200 kg, keff_N_mm 0.30–1.00 N/mm, mu_table 0.10–1.00. 강성은 가상 압축으로 보정한 목표 유효 강성이며 Young 탄성계수와 구별한다. 물성 3개 뒤에 행동 3개를 이어서 입력하고 (value-low)/(high-low)로 범위 정규화한다.

| Task | 행동 1 | 행동 2 | 행동 3 |
|---|---|---|---|
| Lift | 양측 정상력 합 grip_force_N 0.3–6 N | height_ratio 0.55–1.00 H | acceleration_m_s2 0.05–0.20 m/s² |
| Push | speed_m_s 0.05–2.00 m/s | height_ratio 0.55–0.90 H | lateral_offset_ratio −0.15–0.15 W |
| Insertion | grip_force_N 3–6 N | height_ratio 0.50–0.90 H | tilt_deg −15–15° |

H, W는 초기 시편의 높이와 폭이다. 시뮬레이션 접촉 정상력과 실제 PiPER effort·힘 변환은 별도로 보정한다.

## 5. Task 정의 및 Score Function

점수 J는 0–1이며 평가가 완료된 0점과 수치 무효/평가 미완료의 원본 null을 구분한다.

- **Lift** — 접근, 힘 기준 파지, +Z 상승 후 시편 최하단이 테이블 위 50 mm 이상인 시간을 첫 도달부터 4초 동안 관측한다. R_hold = clip(T_good/4,0,1). 닫힘축 최대 폭 압축률 ε에 대해 Q_shape = min(1,(1+exp(−0.08/0.03))/(1+exp(min(700,(max(0,ε)−0.08)/0.03)))). J = R_hold × Q_shape. 최종 Lift는 과거 10% 형상 여유가 제거된 버전이다.
- **Push** — 닫힌 그리퍼, 수평 EE, 접촉 후 +X 70 mm 목표, 진행에 비례해 고정 +8 mm 명령 상승을 적용한다. 해제 후 최종 XY 질량중심과 목표 XY 사이 오차 e를 mm로 계산한다. J = (1+exp(−5/2))/(1+exp(min(700,(e−5)/2))). 낙하 시 0.
- **Insertion** — 접근·파지·78 mm EE 상승·운반·기울기·X 정렬·명목 world −Z 하강의 0.6배·J6 복귀·해제. 최종 슬롯 0.98W=44.10 mm, timestep 0.25 ms. 양끝 초기 바닥 모서리 정점의 슬롯 입구 대비 깊이 중 최소 d를 사용하며 J = clip(d/0.015,0,1) × Q_shape. Insertion의 형상 항은 δ=max(0,ε−0.10)을 Lift 식의 max(0,ε)에 대신 사용한다. 완전히 슬롯 밖이면 0.

세부 관측 및 궤적은 [Lift·Push 인계](selective_probing_minimal_sim/docs/LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md), [Insertion 최종 보고](selective_probing_minimal_sim/analysis/insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md), 각 동결 research_spec.py/research_tasks.py를 기준으로 한다.

## 6. Saltelli Sampling 및 Sobol Sensitivity Analysis

minimal_scene/saltelli_design.py는 SciPy qmc.Sobol(d=12, scramble=True, bits=30, seed)에서 N=128개 표본의 A/B 6차원 행렬을 생성한다. AB_i는 A의 i번째 열을 B로 교체한다. 블록 순서 A, AB_0…AB_5, B. 2차 지수 제외, N(D+2)=1,024행/Task, 총 3,072행. 각 Task의 seed, 정규화 좌표와 실제 범위는 최종 design/manifest.json 참조.

~~~bash
# 예전 공통 설계 생성기. 최종 수집 재현 시 해당 버전의 동결 소스 사용.
python -B minimal_scene/saltelli_design.py --output /tmp/probing_design --seed 20261103 --packages /tmp
python -B minimal_scene/collect_parallel.py --output /tmp/probing_collection --original-design /tmp/probing_design
~~~

직접 Sobol은 실제 시뮬레이션 점수의 전체 평균 중심화 후 A,B,AB를 사용한다. 승인받은 null을 파생 점수에서만 0으로 부여했다. 불완전 블록을 제거하여 일반 Sobol로 계산하지 않는다.

- V = var(concat(A,B))
- S1_i = mean(B × (AB_i−A))/V
- ST_i = 0.5 × mean((A−AB_i)^2)/V
- 완전한 128블록 단위 20,000회 복원 추출, seed 20261116, 2.5/97.5 백분위 95% CI.
- C2는 세 물성의 ST 최대 물성으로 선택한다.

구현은 analysis/lift_revision_resaltelli_20261122T105958Z/analyze_sobol.py의 estimates 및 각 최종 분석 코드에 있다.

## 7. 데이터 수집과 최종 버전

| Task | 시뮬레이션 루트 기준 최종 경로 |
|---|---|
| Lift | analysis/lift_push_final_20261122T112342Z/lift_main/ |
| Push | data_collection/push_saltelli_compensation8_20261208/ |
| Insertion | data_collection/insertion_saltelli_slot098_20261217/ |

각 경로의 design/, base_config.json, collection_manifest.json, source_frozen/, inputs/, results.csv 및 rows/를 함께 확인한다. 수집은 물성 보정, 초기 파일럿 평가, 정식 표본 실행, 물리 실패·수치 무효 판정, 점수 및 재현 프레임 저장 순이다. Lift의 run.py 및 main_driver.py는 상위 분석 폴더에 있다. Push 8 mm는 동결 research_tasks.py, push_step_diagnostics.py, upward_reference.py 및 수집 설정을 사용한다. Insertion은 overnight/insertion_20261217/collect_insertion.py의 prepare → pilot → main 및 postprocess.py를 따른다. collect_parallel.py의 --run은 시뮬레이션을 실제로 실행하므로 새 출력 공간과 용량을 준비한다. 최종 결과가 이미 있는 역사적 경로에서는 가드와 기존 산출물이 적용된다.

## 8. Hurdle MLP, 모델 학습 및 평가

최종 공통 Model B는 Task마다 독립 Gate와 Quality를 각각 6→32→16→1, tanh/tanh/sigmoid로 구성한다. 각 769개, 총 1,538개 파라미터. Gate는 전체 파생 점수에서 1(J>0)를, Quality는 양수 J의 연속값을 BCE + L2로 학습한다. 예측은 g×q. M0 및 Model A는 역사적 비교 모델이다.

개발 816행(102블록), 보류 208행(26블록), 개발 3-fold CV. 설정을 선택한 후 최종 배포용 모델은 1,024행 전체를 다시 학습한다. Insertion 기록 기준 batch 64, Adam β1=.9, β2=.999, ε=1e−8, 학습률 후보 .001/.003, L2 .0001, 최대 2,000 epoch, 10 epoch마다 검증, patience 150. 분할 seed 20261124, 초기화 20262124, 셔플 20262125. Task별 확정 학습률·epoch는 실제 final_training.json 및 체크포인트 메타데이터를 참조한다.

| Task·단계 | 실제 스크립트·산출물 |
|---|---|
| Lift 비교 | analysis/lift_mlp_comparison_20261206T075350Z/models.py, train.py, evaluate.py, evaluation.json |
| Push 전처리·Sobol | analysis/push_compensation8_20261208/postprocess.py, artifacts/ |
| Push Hurdle 학습 | analysis/unified_hurdle_20261208/train_push_hurdle.py, artifacts/ |
| Insertion | overnight/insertion_20261217/postprocess.py, analysis/insertion_slot098_20261218/ |
| Lift·Push 배포 | deployment/lift_push_selector_unified_hurdle_20261208/models/ |

학습 스크립트는 해당 동결 데이터와 분할을 검증하며 기존 출력에 exclusive-create를 사용할 수 있다. 별도 복제본·출력 위치를 준비하고 실행한다. 평가 항목은 보류 R²/MAE/RMSE, 동일 물성 행동 후보의 Top-1 Regret, 비동률 쌍의 순위 정확도다. 독립 실행 평가와 오프라인 예측을 별도로 기록한다.

## 9. C0/C1/C2 계산

C0는 물성 관측 없음, C1은 물성 3개 모두 추정, C2는 직접 Sobol ST 최고 물성 1개만 추정한다. 미측정 물성마다 범위 양 끝 포함 등간격 10점을 조합하여 동일 가중치로 평균한다. C0 1,000 / C1 1 / C2 100 조합. 행동 공간에서 g×q의 평균을 최대화한다. 정규화 행동에서 초기점 8개, projected Adam ascent 50회, 학습률 .03, seed 20261124를 사용한다.

~~~bash
cd deployment/lift_push_selector_unified_hurdle_20261208
python -B verify_bundle.py --checksums-only
python -B run_selector.py --task lift --condition C0 --estimates '{}'
python -B run_selector.py --task lift --condition C1 --estimates '{"mass_kg":0.105,"keff_N_mm":0.65,"mu_table":0.55}'
python -B run_selector.py --task lift --condition C2 --estimates '{"mass_kg":0.105}'
python -B run_selector.py --task push --condition C2 --estimates '{"mu_table":0.55}'
cd ../..
python -B overnight/insertion_20261217/selector_insertion.py C2 --estimates '{"mass_kg":0.105}'
~~~

## 10. PCA, 시각화, Viewer 실행

12월 21일 최종 자료는 analysis/final_presentation_visualization_20261221/에 있다. support/make_pca_figures.py는 6입력의 승인 범위 [0,1] 정규화에서 PCA를 수행하고 원본 J를 색으로 표시한다. null은 별도 마커이며 입력 좌표는 유지한다. RBF Kernel PCA는 pairwise squared distance 중앙값의 역수를 gamma로 사용한다. make_feature_scatter.py 및 make_interaction_scatter.py는 분포·상호작용 그림을 생성한다.

minimal_scene/replay_episode.py와 analysis/final_presentation_visualization_20261221/support/presentation_viewer.py는 scene.xml, trajectory.npz, summary.json의 기록 상태를 Viewer에 재생한다. 대표 사례 목록 및 원본 명령은 support/selected_cases.json과 support/replay_all_cases.sh에 있다. 보존된 대표 궤적은 별도 경로 변환 도우미를 사용한다.

~~~bash
# 시뮬레이션 루트에서
python -B ../docs/replay_archived.py data_collection/push_saltelli_compensation8_20261208/episodes/push/push_0617
~~~

## 11. 최종 결과

| Task | 종료 | J=1 | 0<J<1 | J=0 | 원본 null | 유효 J |
|---|---:|---:|---:|---:|---:|---:|
| Lift | 1024 | 44 | 551 | 415 | 14 | 1010 |
| Push | 1024 | 0 | 772 | 0 | 252 | 772 |
| Insertion | 1024 | 22 | 6 | 868 | 128 | 896 |

| Task | C2 물성 | ST | 95% CI | 보류 R² | MAE | RMSE | Top-1 Regret | 순위 정확도 |
|---|---|---:|---|---:|---:|---:|---:|---:|
| Lift | 질량 | .5124 | [.3652,.6728] | .9065 | .0630 | .1428 | .0029 | 74.55% |
| Push | 테이블 마찰 | .8270 | [.5696,1.1770] | .4047 | .1017 | .1859 | .0368 | 77.69% |
| Insertion | 질량 | 1.0533 | [.2942,3.8507] | .8556 | .0112 | .0582 | .0000 | 100.00% |

대표 물성 (.105 kg, .65 N/mm, .55) 의 **모델 예측 기대 J**는 다음과 같다.

| Task | C0 | C1 | C2 |
|---|---:|---:|---:|
| Lift | .8291 | .9863 | .9737 |
| Push | .7526 | .9034 | .8508 |
| Insertion | .6139 | .9499 | .8386 |

Lift 별도 대응 평가는 294배정, 288종료, 6중단이며 본수집 3,072행과 구분한다. 최신 Push/Insertion 선택 행동의 새 물리 검증 및 실물 C0/C1/C2 검증은 미실행이다.

## 12. 한계 및 향후 연구 방향

사면체 반전, 환경 접촉, 해제 미확인으로 원본 null이 발생했다. Insertion 양수 28행/1024, 보류 양수 5행이며 순위 정확도 100%는 비동률 6쌍의 결과다. 물성 1·2위 ST 차이의 CI가 0을 포함하여 C2 불확실성이 있다. 유한 표본 지수의 음수 S1, 1 초과 ST를 그대로 보존한다. 실물에서는 힘과 물성 추정의 보정, 로봇 좌표/안전/실제 J 관측, sim-to-real 차이 및 독립 반복 평가를 수행한다. PiPER joint effort 기반 질량 추정은 빈 로봇 대비 payload 측정의 동일 자세/궤적 기준 차이 및 수직 Jacobian/중력 관계를 사용하여 보정과 검증을 분리한다. 실물 노력값·명령값 및 물리 단위를 구별한다.

대용량 원본 궤적 및 로그, 공개 권한 미확인 자료 등은 공개 백업에서 제외되었다. 모든 역사적 실행의 원본 재생이나 완료 검증에는 별도 원본 데이터가 필요하다.

## 13. 연구를 처음부터 재현하는 순서

1. 환경 설치, 최소 장면과 PiPER 모델 로딩.
2. 최종 보고서, 3 Task 동결 설정 및 design 비교.
3. 물성 보정, 새 파일럿, 승인된 범위의 정식 수집. 원본 점수·null을 보존.
4. Saltelli 블록과 Sobol 추정 및 C2 순위 확인.
5. 저장된 분할과 모델 평가 재검증, 필요시 새 출력 폴더에서 학습.
6. C0/C1/C2 추론, 예측과 독립 평가 비교.
7. PCA·분포·Viewer 대표 사례와 물리 실패 원인 확인.
8. 별도 PiPER 실물 계층의 센서 보정 및 실물 점수 검증.

상세 근거는 [연구 설계 변경 이력](selective_probing_minimal_sim/report_materials/final_report_materials_20261220T135605Z/08_RESEARCH_DESIGN_CHANGELOG.md) 및 [최종 통합 결과](selective_probing_minimal_sim/analysis/FINAL_THREE_TASK_SUMMARY_20261219.md)와 각 동결 소스·보고서이다.
