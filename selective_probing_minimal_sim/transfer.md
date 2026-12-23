# Insertion 개발을 위한 Codex 지식 인계

기준일: 2026-12-17. 프로젝트: `/home/rllab/selective_probing_minimal_sim/`.
이 문서는 현재 대화의 결정과 실제 파일을 대조한 인계다. 승인 설계·현재 구현·실험 결과·미확인 사항을 구분한다.

## 1. 최신 사용자 의도와 실행 권한

사용자는 긴 대화를 새 Codex 대화로 옮겨 **Insertion 개발을 시작하려 한다.** 이번 요청은 인계 문서 작성이다. 구체적인 코드 수정, 새 MuJoCo 실험, 기존 collection 재개까지 승인한 요청은 아니다.

- 최신 사용자 지시가 과거 문서보다 우선한다. AGENTS.md와 11월 인계의 “Lift/Push 우선·Insertion 보존”은 당시 작업 범위다. 사용자가 이제 Insertion을 개발 대상으로 지정할 수 있다. 12월8일 문서의 “Lift/Push 실물 실험 이후 Insertion”이라는 순서를 절대적인 진행 차단 조건으로 삼지 않는다.
- **기존 Insertion 대기350행을 자동 재개하지 않는다.** 과거 collection·파일럿 승인을 새 세션의 실행 승인으로 해석하지 않는다.
- 원본 입력·J·null·오류·trajectory·summary·receipt·설계/seed·동결 소스는 보존한다. 새 버전은 별도 디렉터리에 저장하고 버전이 다른 데이터를 임의로 합치지 않는다.
- Lift/Push에서 승인된 파생 null→0 정책을 **Insertion에 자동 확대하지 않는다.** Insertion 오류별 점수 정책은 별도로 확인한다.
- 최신 Lift/Push 코드·모델·데이터·배포본을 보존한다. 공통 모듈 수정 시 다른 Task에 미치는 영향을 확인한다.
- 불필요한 대규모 검사·문서 생성·재학습은 피한다. 시뮬레이션 데스크톱에서 실제 PiPER/CAN/ROS 명령은 승인되지 않았다.
- 사용자는 한국어로 간결한 보고를 선호한다. 읽을 수 있는 파일의 출력을 사용자에게 다시 입력시키지 않는다. 실제 잔여 사용량을 확인할 수 없다면 한도·리셋 시각을 추측하지 않는다.

## 2. 환경과 문서 읽기 순서

- Ubuntu 시뮬레이션 데스크톱 `rllab-pc`. 실제 PiPER와 ROS 2 Jazzy는 다른 Ubuntu 노트북에 있다.
- 실행기: `/home/rllab/selective_probing_sim/.venv/bin/python`.
- 이번 확인: Python3.12.3, NumPy2.5.3, MuJoCo3.13.0. 다음 세션에서는 실제 설치 상태를 다시 확인한다.
- 프로젝트 루트에 `.git`은 없다. 임의로 git init/reset하지 않는다. 중첩 저장소와 미커밋 작업을 보존한다.
- 이번 확인의 디스크 여유는 약149GiB다. 과거341GiB 사용량 조사를 현재 상태로 간주하지 말고 `df -h .`로 확인한다.

읽기 순서:

1. `AGENTS.md`
2. 이 `transfer.md`
3. `docs/CHAT_HANDOFF_20261116.md` — 중단·원자료 보존 맥락. Lift/Push 진행 상태는 오래됐다.
4. `docs/RESEARCH_DECISIONS.md` — Insertion의 날짜별 승인과 제한적 예외.
5. `docs/SIMULATION_TECHNICAL_STATUS.md` — 상단12월 항목과 Insertion 이력.
6. `docs/LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md`
7. `analysis/unified_hurdle_20261208/UNIFIED_HURDLE_MLP_AND_REALWORLD_HANDOFF_REPORT.md`

11월 문서의 “Push Sobol 없음”, “MLP 미구현”은 후속 결과로 대체됐다. 문서 날짜·상태와 실제 산출물을 대조한다. 원문은 필요할 때만 `docs/source/`에서 확인한다.

## 3. 연구 파이프라인과 최신 모델

물성 θ=(질량, 목표 유효 강성, 테이블 마찰)와 Task별 행동3개를 합한6입력으로 점수 `J_hat=f_task(θ,u)`를 예측한다. 최적 행동 자체를 정답으로 학습한 policy가 아니다.

- 같은 구조화 `(θ,u,J)` 데이터를 **직접 Sobol과 MLP 학습에 공동 사용**한다. Sobol은 실제 시뮬레이션 점수 기반이며 MLP 예측·PCA 중요도와 구분한다.
- C0: 측정정보 없음. 미측정 축마다 양끝 포함10점,1000조합 평균.
- C1: 외부 추정 물성3개,1조합.
- C2: 물성3개 중 직접 Sobol **ST 점추정1위 하나만** 추정값으로 고정, 나머지100조합 평균. 행동변수는 측정 대상으로 선정하지 않는다.
- 공통 최적화: 행동[0,1] 정규화,8시작점,Adam ascent lr0.03,50회 갱신,매번 범위 투영,시작점별 최고 방문점 중 전체 최고 반환. 선택 seed20261124. 모델 가중치는 고정한다.
- Oracle 평가에서는 참물성을 오차 없는 가상 추정값으로 제공했다. 실제 probing 성능이 아니다. C0/C2 선택기에 미측정 참값을 누출하지 않는다.

최신 공통 구조는 **Model B(Hurdle)** 다. Gate와 Quality 각각 `6→32→16→1`, 은닉 tanh·tanh, 출력 sigmoid이며 독립 가중치다. 최종 예측은 `g×q`, 입력 미분은 `q∇g+g∇q`다. Gate는 파생 `1(J>0)`에 BCE, Quality는 양수 행의 연속J에 soft-label BCE로 학습한다. Gate를 물리적 성공률로 표현하지 않는다.

| Task | 최신 확인 상태 | C2 |
|---|---|---|
| Lift | 기존1024행으로12월6일 최종 Hurdle B 학습,12월8일 재사용 | 질량 |
| Push | 수평EE·고정8mm 상향 보정1024행으로12월8일 새 Hurdle B 학습 | 테이블 마찰 |
| Insertion | 공통 Hurdle 구조 적용 방향 확정. **모델 학습본·완료된 최종 Sobol·C2 없음** | 미선정 |

Insertion은 전용 입력·범위·점수·오류 정책·데이터를 확보하고 독립 가중치로 학습해야 한다. Lift/Push의 가중치나 C2를 그대로 가져오는 것은 승인된 방법이 아니다.

## 4. Insertion의 현재 코드·설정

아래는 활성 코드 및 보존된 본수집 설정에서 확인한 값이다. 새 범위 제안과 구분한다.

| 항목 | 현재 정의 |
|---|---|
| 물성 | m=[0.010,0.200]kg, 목표 k_eff=[0.3,1.0]N/mm, μ_table=[0.1,1.0], 독립 균등 |
| 행동1 | `grip_force_N`=[3,6]N, 양측 패드 접촉 정상력 합 |
| 행동2 | `height_ratio`=[0.50,0.90]H |
| 행동3 | `tilt_deg`=[−15,+15]도. 실행 시 rad 변환 |
| 기본 형상 | `squishy`:45×45×45mm. 인형50×60×50mm는 직육면체 외접상자 근사 |
| 그리퍼 마찰 | 0.5 고정. 테이블 μ와 별개 |
| 초기 | arm6개0rad, 열린 그리퍼, `home_contact_frames` |
| 배치 | 초기 기준높이0.8H, Insertion working clearance80mm. 개별 저장 설정을 우선 |
| 파지 후 상대 상승 | EE +78mm |
| 슬롯 | 유효폭0.95W=42.75mm(45mm 시편),길이28mm,cavity depth20mm |
| 평가 깊이 | 15mm |
| 하강 | 기존 nominal signed world−Z 경로의0.6배. 별도 연구 행동변수 아님 |
| 수집 timestep | 0.00025s. `collect_saltelli.TIMESTEPS`에서 Task별로 적용 |

**공통 base config의 timestep=0.0005만 보고 Insertion 본수집 timestep이라고 쓰면 안 된다.** 실제 저장 `insertion_0000/configuration.json`은0.00025s다.

관절·경로:

- Joint1/4의 **명령**은0rad 고정. 실제 servo 각도가 항상 정확히0이라는 뜻은 아니다.
- Joint2/3/5로 평면 위치·초기 pitch를 제어하고 Joint6으로 좌우 기울기를 만든다. 승인 당시 정의는 world X 기준 좌우 기울기이며 +각도에서 물체 위쪽이−Y로 기운다. 실제 회전축은 관절 FK로 확인한다.
- 접근→닫기/힘 안정화→78mm 상승→운반→기울기→정렬→삽입→Joint6 0복귀→해제→평가 순서다.
- tilt_return은 삽입 완료 Joint2/3/5 명령을 유지하고 Joint6을0으로 복귀시킨다. 구현 존재와 실제 회차의 완료는 별개다.
- Insertion의 파지/운반 중 접촉 상실 조기중단은 비활성이다. 초기 명목 형상 경로를 계속할 수 있다. 접촉 관측·servo는 남고 로봇 충돌·수치·관절 제한은 유지한다.
- Insert 구간의 EE–슬롯 기하 사전 차단은 해제됐으나 실제 충돌·수치 검사까지 제거한 것은 아니다. 운반 중 물체–fixture 조기 접촉 중단도 확인한다.

점수의 실제 구현:

```text
초기 bottom 층의 world X 최소/최대 끝 vertex ID 집합을 고정한다.
d_left  = mouth_z − max(z_left_fixed_IDs)
d_right = mouth_z − max(z_right_fixed_IDs)
d_eff = min(d_left,d_right)
δ = max(0, ε_max − 0.10)
Q_shape = min(1,(1+exp(−0.08/0.03)) /
                 (1+exp(min(700,(δ−0.08)/0.03))))
J = clip(d_eff/0.015,0,1) × Q_shape
fully_out이면 J=0. 평가 불가·수치 무효 등은 원본null 보존.
```

**Lift에만 적용한10% 압축 margin 제거를 Insertion에 복사하지 않는다. Insertion에는0.10이 남는다.** 현재 깊이 버전은 `fixed_initial_end_edges_min_depth_v1`이다. 과거 `inside_leading_depth_m`는 진단/이력이고 현재J에 쓰는 깊이와 다르다. fully_out은 cavity와의 보수적 분리평면/AABB 판정이다. 실제 전체 접촉면의 적합 여부를 증명하는 판정으로 확대 해석하지 않는다. 해제 후0.3초 연속 비접촉과 재접촉 처리는 실코드에서 확인한다.

미확인점: `insertion_end_vertex_ids` 주석은 예전 “tilt about y”를 포함한다. 실제 고정 끝점 선택은 초기world X이고 현재 조작은 Joint6 좌우 기울기다. 이 끝점·현재 기울기·슬롯·원하는 Task 성공 정의의 정합성은 개발 초기에 검토한다. 현재 버그라고 단정하거나 승인 없이 정의를 바꾸지는 않는다.

## 5. Insertion 데이터와 알려진 결과

### 중단된 Saltelli 본수집 — 이번 실제 파일 재확인

경로: `data_collection/saltelli_main_20261115T052708Z/`.

- Insertion D6/N128,1024행,seed20261105. 열 순서: `mass_kg,keff_N_mm,mu_table,grip_force_N,height_ratio,tilt_deg`.
- runtime/progress=`stopped_by_request`, `STOP_REQUESTED.json` 존재.
- **674 finished /350 pending,590유효/84null**.
- 유효 점수: **J0=587,부분3,J1=0**.
- null: numerical_invalid71,release_not_observed12,early_fixture_contact_transport1. 수치 무효71건의 상세 오류는 개별 원본에서 확인하고 추측으로 유형을 바꾸지 않는다.
- 이번 확인에서 Insertion trajectory와 summary는 각각674개 존재했다.
- 구조와 점수가 불완전하다. 현재674행에서 공식 Sobol이 완료됐다고 하거나, 중단에 의존한 부분 데이터를 임의로 잘라 정식 결론을 내리지 않는다. 설계를 바꾼 뒤 남은350행만 이어서 실행해 기존과 합치는 것도 금지한다.

주요 파일: `design/{manifest.json,samples.jsonl,insertion.npz}`, `base_config.json`, `source_frozen/`, `results.csv`, `rows/insertion_*.json`, `worker_results/insertion_*.json`, `episodes/insertion/insertion_*/`.

### 별도 조건 탐색 — 본수집/전체prior 성공률과 혼합 금지

| 경로 | 의미 |
|---|---|
| `validation/insertion_property_probability_search_20261114T035712Z/` | 고정행동6N/0.50H/−15°/하강0.6에서 제한된 고질량·저강성·고마찰 영역 탐색. 독립 확인40회는J1=22,부분5,null13. 전체40회 분모55%,Wilson95%약39.8–69.3%. 영역은m164.375–200g,k0.4–0.5125N/mm,μ0.83125–1.0. 정식 전체범위 성능이 아님 |
| `validation/insertion_action_search_20261114T135757Z/` | 공통6물성에서 최초36회 행동 후보 비교 |
| `validation/insertion_action_height_extension_20261114T144314Z/` | 위 탐색에18회 추가,누적54회. 높이1.00–1.20H는 검증 전용 예외이며 정식범위가 아님. 당시 누적J1=0,J0=32,부분1,null21 |
| `validation/insertion_fixed_stiffness15_20261115T044852Z/` | m180g/μ0.9, k=.4/.3/.2/.1/.05와3행동의15회. J1=1,J0=3,null11. `K1_A1`=6N/.50H/−15°,k=.4에서J1. 낮은k 탐색 예외를 정식prior로 승격하지 않음 |
| `validation/insertion_adaptive_path_search_20261112T135351Z/` | 당시 기하·동작 탐색. selected_results 등 보존. 최신 정식 설정과 같다고 가정하지 않음 |
| `validation/insertion_joint_roles_20261112T072041Z/`, `insertion_insert_precheck_off_20261112T074402Z/`, `insertion_joint6_return_20261112T080435Z/`, `insertion_joint6_return_extremes20_20261112T084512Z/` | 관절 역할·Insert gate·Joint6 복귀 변경의 당시 근거. 함수 구현과 실제 물리 완료를 구분 |

**물성 확률 탐색에는 오래된 집계가 남는다.** `final_summary.json`의 `goal_found=false`와 달리 후속 `user_goal_result.json`, `report_summary.json`은 위 확인40회에서 빈도 목표 달성을 기록한다. 오류율 관련 보조목표는 미달이다. 이때도 정식 연구범위를 바꾸거나 본수집을 시작하지 않았다. 오래된 집계1개만 읽고 “Insertion 성공 예가 전혀 없다”고 결론 내리지 않는다.

J1이나 경고 없음만으로 정상 파지·운반·삽입을 증명하지 않는다. 실제 물체 위치,접촉,변형,outside/fully_out,파지 유지,Joint6 복귀,해제를 확인한다. 현재 문제를 힘 부족·강성·IK 중 하나로 근거 없이 단정하지 않는다.

## 6. 실제 코드 탐색 입구

| 코드 | 역할 |
|---|---|
| `minimal_scene/research_tasks.py` | 현재 collection의 공통 Task runner. Insertion 분기,advance/move,평가,물리실패 관측 |
| `minimal_scene/research_spec.py` | 범위,슬롯비,하강비율,형상·삽입 점수 |
| `minimal_scene/insertion_joint_ik.py` | Joint1/4 고정,Joint2/3/5와Joint6 제한IK·복귀 |
| `minimal_scene/insertion_geometry.py`, `insertion_observation.py` | 고정 끝점 깊이,실제Flex 관측,접촉·회전 |
| `minimal_scene/insertion_scene.py`, `initial_layout.py`, `build_piper_scene.py` | 슬롯·물체·초기배치 |
| `minimal_scene/grasp_insertion_geometry.py` | 과거 이름을 포함한 기하·경로·충돌gate. 실제 호출부터 확인 |
| `minimal_scene/insertion_search_analysis.py` | 읽기 전용 탐색 진단. 점수·파지 확립·물리적 운반 경로를 구분 |
| `minimal_scene/config/research_b3_b5.json` | 공통 템플릿. 저장된 개별 config를 우선 |
| `minimal_scene/collect_saltelli.py`, `collect_parallel.py` | EpisodeExecutor,보정cache,병렬할당,receipt,잠금,입력검증,디스크guard |
| `minimal_scene/collection_control.py`, `collection_monitor.py` | start/resume/stop/status 등. 첫 조사에서 자동 start/resume/replay 금지 |
| `minimal_scene/test_insertion_*.py` | 기존 검사. 순수기하/운동학과 물리episode를 구동하는 검사를 구분하고 실행 |

`insertion_task.py`, `grasp_insertion_task.py`, 예전config는 과거 개발 코드도 포함한다. 이름만 보고 현재 본수집 입구로 선택하지 않는다. 현재 collection 경로는 EpisodeExecutor→`research_tasks.py`다.

Viewer 기본은 `minimal_scene/replay_episode.py`다. 저장 scene/trajectory 재생과 신규episode를 구분한다. 원래 MuJoCo passive Viewer에 Task·시간·J/직접구성항 등을 표시하는 원칙을 유지하며 다른 간이Viewer로 임의 교체하지 않는다.

```bash
# 저장된 낮은 강성 탐색의 J1 사례. 이번 인계 작업에서는 실행하지 않았다.
/home/rllab/selective_probing_sim/.venv/bin/python -B \
  /home/rllab/selective_probing_minimal_sim/minimal_scene/replay_episode.py \
  /home/rllab/selective_probing_minimal_sim/validation/insertion_fixed_stiffness15_20261115T044852Z/episodes/insertion/K1_A1
```

## 7. Lift/Push를 구버전으로 되돌리지 않기 위한 위치 안내

- 최신 모델 보고서: `analysis/unified_hurdle_20261208/UNIFIED_HURDLE_MLP_AND_REALWORLD_HANDOFF_REPORT.md`.
- Lift 최종B: `validation/lift_hurdle_push_20261206T081004Z/lift/lift_hurdle_final.npz`. 같은 폴더에 `final_model.py`, `final_training.json`, `normalization.json`.
- Push 최종B: `analysis/unified_hurdle_20261208/artifacts/push_hurdle_final.npz`. 학습 재사용 입구는 `analysis/unified_hurdle_20261208/train_push_hurdle.py`. 재사용 전 쓰기 경로와 부작용을 확인한다.
- 최신 Push 원본: `data_collection/push_saltelli_compensation8_20261208/`. 1024종료,772유효/252null(반전175,환경접촉77). 속도.05–2m/s,높이.55–.90H,offset±.15W. 수평목표·고정8mm 상향 보정의 별도 버전이다.
- 최신 Push 직접 Sobol: `analysis/push_compensation8_20261208/artifacts/sobol_summary.json`. 물성ST: μ=.82703,m=.35320,k=.21224. μ−m차이95%구간[.17700,.81475].
- Lift 직접 Sobol: `analysis/final_lift_push_20261206T111110Z/analysis/sobol_summary.json`의Lift. ST: 힘.58555,m.51240,높이.17686,k.11920,가속도.00192,μ.00049. C2=질량.
- 최신 전달본: `deployment/lift_push_selector_unified_hurdle_20261208.tar.gz`와`.sha256`. Python/NumPy 오프라인 추론용이며 ROS/PiPER 구동은 별도다.
- `analysis/new_mlp_selection_20261124T111340Z/`는6→64→32→1 단일 회귀의 구버전이며 현재 Hurdle 최신본이 아니다.
- `validation/ab_independent_20261124T115800Z/`의588회는 당시11월 모델의 Oracle 평가다. 최신8mm Push Hurdle의 실제 성능 평가로 사용하지 않는다.
- Lift Hurdle의12월6일 대응 평가는294배정 중288종료/6중단. 최신 Push Hurdle은 보류 점예측·저장 후보 순위 비교·C0/C1/C2 선택 계산까지 수행했고, 선택한 연속 행동의 신규 MuJoCo 평가는 미실행이다.
- Push 동일208보류행 M0→B: MAE .13084→.10171,RMSE .21345→.18594,R² .21555→.40475. 평균Top-1 Regret은.02600→.03680으로 악화됐다. 오차 개선을 실제 행동 성능 개선과 동일시하지 않는다.
- 비선형 PCA: `analysis/desktop_redesign_20261206T043651Z/`의RBF Kernel PCA. MLP 분석이나 최신8mm 자료의PCA가 아니다. Kernel PCA/clustering/출력clip 방식 추가 검토는 중지 상태이므로 자동 재개하지 않는다.
- Push9회 격자: `validation/push_trajectory_correction_20261207/episodes/grid_v*_h*`. 수평 자세 수정 후·상향 궤적 보정 전의 별도 검증이다.

공통 `minimal_scene/research_spec.py`의 Push 범위에는 구0.01–0.05m/s가 남지만 최신 Push는 별도 동결 소스에서0.05–2.00m/s를 쓴다. 활성 공통 코드만 보고 최신 Push 설정이라고 단정하지 않는다. Insertion 개발을 이유로 최신 Push를 임의로 공통 파일에 통합하지 않는다.

## 8. 새 대화의 첫 작업

1. 문서·현재 구현·원본을 대조해 Insertion 범위,관절역할,깊이,실패/해제 처리,저장 상태를 읽기 전용으로 확인한다.
2. 중단된674행과 별도 조건 탐색을 섞지 않는다. 대표 J0/부분/J1/null 몇 건을 골라 실제 물체 운동과 점수 의미를 추적한다. 접촉 로그 전체를 무차별 재검증하지 않는다.
3. 경로/기하·점수/수치무효/파지·해제/탐색범위 중 무엇을 먼저 고쳐야 하는지 증거와 미확인을 구분하고 가장 작은 수정안을 제시한다.
4. 구체적인 수정·파일럿·수집 범위가 아직 지정되지 않았다면 필요한 연구 결정만 사용자에게 확인한다. 대기행 자동 재개는 하지 않는다.
5. 구현 승인 후 별도 버전·저장경로·seed·소스를 명시하고 소규모 검증부터 진행한다. 향후 Sobol/MLP는 완전한 표본 구조,승인된 오류 정책,블록 분리를 지킨다.

파일 전송은 복잡한 SSH 파이프라인보다 필요한 파일/압축을 사용자에게 주어 메일로 옮기는 방식을 선호한다. 실물 노트북의 진행 상태·센서 보정·TCP 정의를 데스크톱 자료만으로 완료됐다고 주장하지 않는다.

## 9. 이번 인계 작업의 범위

새로 작성한 파일은 `transfer.md` 하나다. 연구 코드·모델·원본 데이터를 변경하지 않았고 MuJoCo episode,collection 재개,MLP 학습,Sobol 재계산,Viewer 실행,PiPER 제어를 수행하지 않았다.
이 문서는 선택한 코드·결과를 확인한 지식 인계이며 모든 과거 실험의 물리적 타당성을 재검증했다는 의미가 아니다.
