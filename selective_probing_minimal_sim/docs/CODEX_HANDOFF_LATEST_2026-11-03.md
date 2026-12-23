# Codex 최신 인수인계 — 2026-11-03

> 프로젝트: `/home/rllab/selective_probing_minimal_sim/` · Ubuntu 시뮬레이션 데스크톱 `rllab-pc`.
> **다음 작업은 IK 수정이 아니라 대표 실행과 Saltelli 파일럿의 전체 조건을 읽기 전용으로 비교 감사하는 것이다.** 코드·설정 수정, 재실행, 수집 재개를 먼저 하지 말 것.
> 본 문서는 최신 사용자 명시 결정과 실제 로컬 코드·저장 기록을 연결한다. 작성 시 읽기·정적 분석·저장 배열 확인만 했으며 시뮬레이션·테스트·Viewer를 실행하지 않았다. 기존 파일은 수정하지 않았다. 아래 상대경로는 프로젝트 루트 기준이다.

## 1. 연구 목적과 승인된 연구설계의 핵심

**Task-aware Selective Probing for Deformable Object Manipulation**: Task별로 중요한 물성을 직접 Sobol total-order 분석으로 찾고, 그 물성 하나를 측정하는 C2가 C0보다 나으며 C1에 가까운 조작 성능과 적은 probing 비용을 얻는지 검증한다. 가설은 아직 입증되지 않았다.

- Task: **Lift / Push / Insertion**. 옛 Grasp/Drag는 개발 이력이며 현재 연구 Task를 대체하지 않는다.
- 입력은 Task마다 물성 3개 + 행동 3개 = **D=6**. 각 물성은 독립 균등분포: **m=10–200g, k_eff=0.4–1.0N/mm, μ_table,eff=0.1–1.0**. 그리퍼 마찰은 통제값 **0.5**.
- Task별 **Mini-batch MLP**가 J를 예측한다. 같은 3,072행을 직접 Sobol 분석과 예측 모델 학습에 공동 사용한다. C2의 top-1은 **물성 3개 중** 선택한다.
- C0/C1/C2는 측정 물성 정보 0/3/1개. 미측정 참물성의 행동 선택 유출 금지. 기존 승인: C0/C1/C2에서 각각 1000/1/100개 물성 조합의 평균 예측점수로 행동 선택, 동일 행동 허용영역·최적화 설정 사용. C1도 실제 추정값을 사용하며 oracle이 아니다.
- 승인 최적화: Multi-start Gradient Ascent(기존 승인 세부: Adam, [0,1] 정규화, 시작점 8개, lr=0.03, 시작점당 최대 50회). **아직 구현·실행된 것으로 간주하지 말 것.** C0/C2 행동 선택용 물성 조합/격자와 Saltelli 표본은 별개다.
- 초기 예산: 학습·Sobol **3072** + 개발 검증 **441** + 독립 평가 **882** = **4395**. 독립 평가는 Task별 98개 시나리오를 C0/C1/C2에 공통 적용하는 기존 승인 참조. 현재 실행은 파일럿 3회뿐이며 학습·441·882는 수행하지 않았다.
- 대규모 수집은 **Headless**, Viewer는 대표 기록 확인만 한다. Lift의 미세 상대 미끄러짐·근소 높이 미달을 추가 개선하지 않는다. 심한 변형도 성공하도록 만들기 위한 추가 물리 모델 개선을 사용자가 원하지 않는다.

## 2. 반드시 읽을 기존 문서와 우선순위

**최신 사용자 명시 결정(특히 본 문서의 범위) → 유지되는 기존 승인 → 승인 대기 제안 → 역사 자료** 순이다. 실제 구현은 현재 코드·당시 provenance/설정·원시 기록으로 확인한다. 파일명 ‘최종’이나 최신 mtime만으로 승인·구현 완료를 판단하지 않는다.

| 실제 존재 확인한 문서 | 우선 읽을 내용 / 해석상 주의 |
|---|---|
| `AGENTS.md` | 데스크톱/실물 장비 분리, 승인·원본 보존·정보 장벽. 첫 행동 원칙 |
| `docs/RESEARCH_DECISIONS.md` | `Explicit user decisions 2026-11-02 / B3–B5…`, 총 정상력 정의와 기존 연구 승인. 앞부분 및 마지막 ‘softer stiffness prior’의 **0.01 하한은 최신 0.4 결정으로 대체됨** |
| `docs/SIMULATION_TECHNICAL_STATUS.md` | 뒤쪽 `2026-11-03 bounded physical-operation follow-up`, `softer-material representatives`, `failure-aware evaluation…` 절. **Saltelli 파일럿까지 갱신된 문서는 아님** |
| `docs/PROVENANCE_AND_OPEN_ITEMS.md` | 출처·장비·실물 자료 공백. 과거 ‘미승인/미구현’ 표시는 뒤의 최신 승인·구현과 구분 |
| `docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md` | B.1 기준 문서 맵, C 목차, D 승인표, E 구현 차이, F 로그 검증 범위, G 공백. 10월 27일 당시 감사이며 11월 최신값을 덮어쓰지 못함 |
| `docs/PHYSICS_VALIDATION_2026-10-17.md` | 측정 시점·좌표·충돌 반경·관통과 timestep 이력 |
| `docs/LIFT_MINIMAL_STATUS_2026-10-21.md` | 최소 실행기·높이 유지 실패 이력. 당시 J=null/개발 조건 표시는 당시 상태 |
| `docs/PUSH_MINIMAL_STATUS_2026-10-21.md` | 실제 접촉/해제·물체 이동과 로봇 명령 구분·기록 이력 |
| `docs/GRASP_INSERTION_STATUS_2026-10-22.md` | 파지 기반 Insertion의 기하·관통 이력. **pre-compression 행동변수와 27mm 개발 슬롯은 현재 승인값이 아님** |

**위 지정 9개 파일은 모두 존재하며 없는 파일은 없었다.** 더 상세한 원문은 실제 존재하는 `docs/source/연구계획_최종통합_2026-10-07.md`의 현재 본문 A1–A7 및 `docs/source/MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07.md`를 참조하되 역사 부록과 구분한다.

최신 Saltelli 범위·Insertion 높이가 기존 승인 장부에 모두 반영되지는 않았다. 실제 `minimal_scene/research_spec.py`, 수집 `design/manifest.json`과 이번 사용자 결정을 함께 읽을 것. 오래된 **0.01–1.0 또는 0.1–1.0N/mm, Insertion 0.70H–0.85H, 4572회** 표기는 현재 기준이 아니다.

## 3. 실제 주요 코드·설정·환경

- Python: `/home/rllab/selective_probing_sim/.venv/bin/python`. 설치 메타데이터 확인: **MuJoCo 3.13.0, NumPy 2.5.3**. CPU 기준이며 Isaac/GPU 전환 작업이 아니다.
- 루트에는 `.git`이 없다. `robot_models/mujoco_menagerie/`는 별도 Git이며 이번 읽기 조회에서 status는 비어 있었다. 루트 코드가 Git clean이라고 말하지 말고 `source_before/`, `source_after/`, `source_frozen/`, `changes.patch`와 해시를 활용한다.

| 파일 | 현재 역할 / 찾을 함수 |
|---|---|
| `minimal_scene/research_tasks.py` | 현재 공통 실행기 `run`, `scene_settings`, `advance`, 실패 관측/점수·수치 오류 기록. 수집기는 이 파일을 직접 호출 |
| `minimal_scene/research_spec.py` | `PROPERTY_BOUNDS`, `ACTION_BOUNDS`, 승인 점수, `NormalForceServo`, `LiftHeightTracker`, `ContactReleaseTracker` |
| `minimal_scene/config/research_b3_b5.json` | 기본값이지 저장된 각 실행의 최종 설정이 아님. 기본 mass=null은 object profile 질량을 사용; calibration=null이므로 그대로 실행하지 말 것 |
| `minimal_scene/build_piper_scene.py` | `build_scene`: PiPER MJCF에 table + `<flexcomp type="grid" dim="3">` 추가. 실제 격자 생성은 MuJoCo 컴파일 기능 |
| `minimal_scene/config/development.json`, `push_scene_development.json` | 상속되는 재료·격자·책상·gripper kp 등의 개발 고정값. override 경로를 정적으로 추적할 것 |
| `minimal_scene/material_calibration.py` | `calibrate`, `compression_trial`: 목표 k_eff를 가상 힘–실제 변위 곡선으로 Young(Pa)에 대응 |
| `minimal_scene/grasp_development.py:30–53` | **현재 Lift가 재사용하는** `solve_vertical_pose`; 이름은 legacy이나 함수는 활성 경로 |
| `minimal_scene/push_development.py:27–50` | **현재 Push가 재사용하는** `solve_offset` |
| `minimal_scene/grasp_insertion_geometry.py` | `solve_pose`, `pose_segment`, `grasp_target`, `joint_tilt_segment`, `collision_gate`; 실제 geometry 기반 경로/간섭 확인 |
| `minimal_scene/insertion_scene.py`, `insertion_geometry.py` | 슬롯 생성·유한 aperture 기준 깊이 측정 |
| `minimal_scene/sim_observation.py`, `push_observation.py`, `insertion_observation.py` | 관절·패드·정점·변형·접촉력·관통·접촉 분류, 상태/힘의 시점 분리 |
| `minimal_scene/episode_log.py` | 새 episode 경로만 허용, CSV/JSON/NPZ와 원시 기록 보존 |
| `minimal_scene/saltelli_design.py`, `collect_saltelli.py` | 고정 표본 생성 / 보정 캐시·파일럿 gate·순차 headless 수집·재개 |
| `minimal_scene/replay_episode.py`, `viewer_lifecycle.py` | 저장 상태 재생, Viewer 종료 시 render thread/프로세스 수명 처리 |
| `robot_models/mujoco_menagerie/agilex_piper/piper.xml`, `assets/` | 외부 Menagerie PiPER 원본. robot body `gravcomp=1`, position actuators. 중복 중력 보상은 과거 진단에서 폐기됨 |

`lift_task.py`, `push_task.py`, `grasp_insertion_task.py`의 공개 CLI는 현재 연구 실행기로 연결된다. 다른 legacy `run_*` 함수나 `insertion_task.py`를 현재 수집 경로와 혼동하지 말 것. 과거 Drag를 복구하지 않는다.

## 4. 세 Task 최신 구현과 대표 실행 결과

대표 기준 루트 **R = `validation/failure_evaluation_20261103T201659/`**. 각 Task 하위 폴더에 실제 설정·모델·관측·오류가 저장되어 있다. 모두 45mm 큐브, μ_table=1.0, μ_grip=0.5였다.

| Task / R 아래 경로 | 질량 / 목표→보정 k_eff(N/mm) / dt | 행동값 | 실제 종료·점수 |
|---|---|---|---|
| Lift `lift/` | 80g / 0.5→0.500584508 / 0.5ms | 총 정상력2N,0.55H,가속도0.1m/s² | completed,12.161s,J=R_hold=0.974500. 최종 충돌 표면 높이51.9108mm; 근소 미달은 점수에 남음 |
| Push `push/` | 132.75g / 0.5→0.513665919 / 0.5ms | 20mm/s,0.55H,offset+0.1W | **numerical_invalid**,3.770s push 중 요소 반전,J=null. min volume ratio≈−0.00071164 |
| Insertion `insertion/` | 80g / 0.5→0.500584508 / 0.25ms | 총 정상력3N,0.80H,tilt+5° | completed,15.21075s,J=0.0201600. 해제+.3s 깊이0.302400mm,**15mm 실패**. 최대 관통≈0.489mm |

완주한 Push의 추가 비교 기준은 **`validation/physical_operation_20261103T145607/push_release/`**이다(J≈0.241125,실제 Δx≈62.52mm,μ_table=0.5). 이 실행을 위 R/Push(μ_table=1.0,수치 중단)와 ‘같은 조건의 성공/실패’로 혼동하지 말 것.

물리 실패 후 안전한 평가 지속은 `research_tasks.py:30–43,181–245,382–406` 참조. 접촉 상실 검출은 남아 있고 이후 운반을 멈춘다. Lift는 관측 창, Insertion은 제자리 해제+.3s, Push는 확인된 무접촉+.3s를 통해 **관측값으로 원래 점수**를 계산한다. 위험 충돌·차단 경로·해제 시점 미확인·IK 실행 오류는 무조건 진행/0점 처리하지 않는다. NaN/Inf·요소 반전 등은 numerical_invalid로 별도 보존한다.

## 5. 현재 물성·행동·제어·점수 적용

### 최신 승인 행동과 고정 목표

| Task | 행동 3개(코드 단위) | 고정 목표·평가 |
|---|---|---|
| Lift | `grip_force_N`0.3–2.0N,`height_ratio`0.3–0.7H,`acceleration_m_s2`0.05–0.20m/s² | 물체 바닥50mm,최초 도달부터4s;J=R_hold×Q_shape |
| Push | `speed_m_s`0.01–0.05m/s,`height_ratio`0.2–0.8H,`lateral_offset_ratio`−0.15–+0.15W | 물체 중심 목표70mm,실제 접촉 해제+.3s. 명령 밀기 거리는 행동변수 아님 |
| Insertion | `grip_force_N`0.3–3.0N,`height_ratio`**0.50–0.90H**,`tilt_deg`−10–+10° | 깊이15mm,속도10mm/s,슬롯 폭0.9W,실제 해제+.3s |

- **파지력은 양쪽 손가락 접촉 정상력의 합[N]**. `actuator_force`나 실제 PiPER effort와 동일하지 않다. position actuator를 유지하고 `NormalForceServo`가 정상력 오차를 간격 속도로 바꾸어 `gap/2`를 명령한다. 상승·운반 중도 계속 작동하며 의도적 해제/안전 실패 관측에서는 중지한다. 파지 정착은 양쪽 힘 양수·합 오차±5%를100ms 유지(최대3s); 연구 성공 기준이 아닌 제어 단계 조건이다.
- 질량은 flex 총질량[kg]. k_eff[N/mm]는 **Young(Pa)에 직접 대입하지 않는다**. 기존 보정은 무중력 y압축,2mm/s,실제2–10% 압축 구간 기울기,목표±5% 허용이며 실물 보정이 아니다. 목표/측정 k_eff와 Young을 모두 보존한다.
- 현재 scene은 4×4×4 격자(64 vertices),반경0.3mm,기본 Poisson0.2·탄성 damping0.01s. 표/패드와 슬롯에 연구 contact override `solref=[0.004,1]`가 적용된다. 가상 강성 보정용 접촉 프로토콜은 별도이며 기록을 그대로 확인할 것.
- PiPER 원본에는 이미 gravcomp=1. `push_scene_development.json`에는 기존 gripper position kp=2000N/m override가 있다(원본 XML의 kp40과 구분). 이를 최근에 새로 임의 증가했다고 단정하지 말고 **각 실제 scene/model/소스 버전**을 비교한다. 생성 scene의 integrator는 discrete,기본 impratio10;100 비교는 과거 진단값이며 현재 기본이 아니다.
- 수집 실제 dt는 Lift/Push0.5ms,Insertion0.25ms. 공통 기본 config의0.5ms만 읽지 말 것. 책상 상면은 현재 생성 조건에서 world z=0.35m,EE 기록은 link6 손목이다. 상태 geometry는 t,적용 접촉력은 t−dt로 구분한다.
- Lift는 실제 충돌 표면(min node−radius) 높이를 사용하며 정지거리 여유와 제한된 높이 피드백이 이미 구현돼 있다. 이번 다음 작업에서 개선하지 않는다. 그리퍼 회전·물체 상대 이동·정점 바닥·충돌 바닥은 서로 다른 값이다.

점수의 정확한 구현은 `research_spec.py:33–41`:

```text
ε = 시간 중 최대 max(0,(W0−실제 closing-axis 물체 폭)/W0)
δ = max(0,ε−0.10)
Q_shape = min(1,(1+exp(−0.08/0.03))/(1+exp((δ−0.08)/0.03)))
J_Lift = R_hold × Q_shape  (높이 미도달이면 R_hold=0)
J_Push = (1+exp(−5/2))/(1+exp((d_mm−5)/2)); 테이블 밖 낙하이면0
J_Insertion = clip(실제 깊이/15mm,0,1) × Q_shape; 슬롯 완전 이탈이면0
```

Push d는 목표 중심에 대한 최종 평면 위치 오차이며 별도 임의 성공 허용치를 만들지 않는다. Insertion에 위치·자세 오차 점수를 추가하지 않는다. Insertion 깊이는 유한 aperture 안 정점의 leading depth 관측이며 전체 부피 삽입의 증거가 아니다.

## 6. Saltelli 수집 구조·진행 상태·저장 경로

**D = `data_collection/saltelli_20261103T205659/`**(이 문서에서의 경로 별칭;입력 차원D=6과 구분).

- `saltelli_design.py`는 SciPy Sobol 12차원 수열을 A/B 각6차원으로 분할한다. 각 base row에서 **A,AB_0,…,AB_5,B** 순서(AB_i=A의 i열을B로 교환),BA_i 없음. N128×8=1024/Task,총3072 입력행은 **생성·고정만 완료**됐다.
- seed: Lift20261103,Push20261104,Insertion20261105. seed는 **입력 표본 생성용**, 기존 결정론적 Task 제어기에 임의 simulation RNG를 도입한 것이 아니다.
- SciPy1.16.3은 D의 `sampler_packages/`에만 분리 설치됐다. MuJoCo3.13 가상환경은 유지됐다. 별도 GPU 테스트 venv를 물리 실행에 사용하지 않는다.
- 각 Task의 첫 A행(`*_0000`)을 파일럿으로 실제 실행했고, 유효하면 동일ID로 본수집에서도 재사용하는 정책이다. 본수집은 세 파일럿의 유효 J가 모두 있어야 시작된다.

| D 아래 실제 경로 | 용도 |
|---|---|
| `collection_manifest.json`, `base_config.json` | N/D/seed/고정조건·timestep·source fingerprint 및 기반 설정 |
| `design/manifest.json`, `design/{lift,push,insertion}.npz`, 같은 이름 CSV, `design/samples.jsonl` | A/B/AB_unit 및 X·정규화 좌표·컬럼/단위·샘플ID/행렬/교환변수/seed·불변 순서 |
| `inputs/{sample_id}.json` | 실제 Task에 전달한 설정. 루트 기본값보다 이 파일과 episode 사본을 우선 확인 |
| `calibrations/<hash>/calibration.json`, `trial_*/{scene.xml,curve.csv,fit.json}` | 질량·강성·형상·보정 소스 버전 기반 캐시와 실제 곡선 |
| `rows/{sample_id}.json` | 입력 sample,실행 result,`valid_score_row`,단계별 상태의 기준 기록 |
| `episodes/{task}/{sample_id}/` | Task의 scene/config/action/model/provenance,CSV/JSONL/NPZ,초기·종료 상태,summary/오류 |
| `logs/{sample_id}.log`, `collector.log` | subprocess 및 수집 진행 로그 |
| `results.csv`, `progress.json`, `verification.json`, `resume_check.log` | 모든3072행의 pending/결과·집계·구조/중복 방지 검증 |
| `source_before/`, `source_frozen/`, `source_after/`, `changes.patch` | 이전·수집 시점·변경 후 소스 및 차이 |

재개는 `collect_saltelli.py`의 `Collection.evaluate/run` 및 `prepare` 참조. 완료 행은 재실행하지 않고 기존 episode summary를 재사용하며, 원시 결과를 덮어쓰지 않는다. 행 JSON/집계는 atomic 저장,collector는 파일 lock 사용. 소스·표본·기반 설정 fingerprint가 달라지면 혼합 버전 재개를 거부한다. 불완전 episode/보정은 자동 덮어쓰기·무작위 대체하지 않는다. 실패행 존재 시 다시 실행해도 수집을 강행하지 않는다. **지금 감사 목적으로 collector를 호출하지 말 것**(진행 파일을 갱신하는 실행이다).

현재 `progress.json`: **phase=halted_existing_failure,main_started=false,sobol_ready=false,mlp_dataset_complete=false**. 최초 파일럿 중단 후 중복 방지 재개 확인을 했기 때문에 이 phase명이며 추가 Task 실행은 없었다. 수집기의 `valid_score_row`는 수치·평가시점·입력 전달 조건이지 실물 물리 타당성 인증이 아니다. episode의 역사적 `eligible_for_dataset=false`와 구분한다. `results.csv`의 x0…x5 의미는 Task별 `columns`를 따라야 하며 빈 J를0으로 읽지 않는다.

## 7. 최근 파일럿 결과와 정확한 오류 위치

| Task / sample ID | 실제 종료 | J / 수치 오류 |
|---|---|---|
| Lift `lift_0000` | **4.8895s**,grasp_settle 뒤 상승 IK 경로 생성 중 execution_error | J=null; numerical_invalid가 아님 |
| Push `push_0000` | **1.5530s**,최초 접촉 직후 push의 첫 IK 계산에서 execution_error | J=null; numerical_invalid가 아님 |
| Insertion `insertion_0000` | **14.268s**,해제+.3s까지 completed | J=**0.0008169800679080907**,평가 깊이0.0122547mm;실행 완료이며 삽입 성공은 아님 |

실제 Task 실행·종료 **각1회=총3회**,유효 점수 **Insertion1개**,수치 오류 **0개**,IK 실행 오류 **2개**,예정 각1024회. **본수집 미시작**,직접 Sobol 분석 불가,Task별 MLP 학습 완료 데이터도 아님. 유효행만 남겨 구조를 축소하거나 오류행을 삭제/다른 표본으로 바꾸지 않는다.

아래는 입력 목표값이며 질량 g,강성 N/mm를 사용한다. 정확한 값은 D/rows/각ID.json의 `sample.columns`/`values`에 있다.

| Task | m / 목표 k_eff / μ_table | 행동 3개 | 보정 k_eff / Young(Pa) |
|---|---|---|---|
| Lift | 61.334995g /0.703618047/0.927821066 | F=1.999710296N,h=0.345593578H,a=0.065642376m/s² | 0.701270094 /19386.562658 |
| Push | 59.341323g /0.784767243/0.970230823 | v=44.987939mm/s,h=0.389457952H,offset=−0.045755708W | 0.789384962 /21664.776962 |
| Insertion | 44.306013g /0.592635500/0.241399472 | F=1.282887432N,h=0.545715657H,tilt=−1.753117312° | 0.620758678 /16383.545438 |

- Lift traceback: `research_tasks.py:329` → `grasp_development.py:30–53`(`solve_vertical_pose`) → **`IK could not reach wrist vertical offset 0.0000 m`**. 아직 rise에 진입하지 않았다.
- Push traceback: `research_tasks.py:274` → `push_development.py:27–50`(`solve_offset`) → **`Push IK failed for dx=0.0000, dz=0.0000`**. dx는 소수 네 자리 표시이므로 정확히 0이었다고 단정하지 않는다. push 시작 후 새 물리 step은 아직 실행되지 않았다.
- 원본 traceback·시각은 `D/episodes/{task}/{id}/summary.json`, `events.jsonl`; subprocess 로그는 `D/logs/{id}.log`, 집계는 `D/rows/{id}.json`.
- 기존 `verification.json`에는 세 행 모두 제한된 `input_verified=true`가 기록됐다(총질량·테이블/패드 마찰·dt·Young 설정/작용·action 전달·config 해시 검사). **이것은 대표 실행과 전체 조건이 같다는 검증도, 모든 물리 파라미터 오류가 배제됐다는 검증도 아니다.**

## 8. 확인된 사실·가설·미해결 문제와 Viewer

**확인된 사실**: 대표와 파일럿의 물성/행동 입력 숫자는 다르다(위 표). 파일럿 Lift는 상승 전,Push는 본격 밀기 전 IK에서 멈췄다. 왜 해당 입력에서 IK가 실패했는지,사용자가 본 움직임 부족의 원인이 무엇인지는 아직 확정하지 않았다. 적은 J·정상 종료·경고0·Viewer 재생 일치가 물리 정확성의 증명은 아니다.

**사용자 관찰/가설**: Viewer에서 Lift·Push의 물체가 거의 움직이지 않았다고 보고했다. 질량·강성 등 물리 파라미터 적용 오류 또는 대표 대비 제어·설정 변경을 의심한다. **아직 검증되지 않은 의심이며 확정 원인으로 쓰지 말 것.** 이번 인수인계에서는 사용자가 실제 선택한 Viewer 경로·일시정지 상태를 독립 확인하지 않았다.

미해결 이력은 기존 기술 현황의 해당 절로 연결한다: 관통·contact compliance·실물 보정 부재,일부 부하/마찰/접촉 조건의 요소 반전,슬롯 입구 걸림. 과거 `validation/soft_material_20261103T190152/`의 k0.01 사례는 모두 초기정착0.070s에 음의 요소 체적이 검출됐다. 이는 임의 timeout이 아니고 FEM 상태 유효성 검사다. **현 파일럿 IK 오류2개와 이 과거 numerical_invalid 또는 대표 Push의 반전을 섞지 말 것.** 현재 Lift 미세 미끄러짐·높이 미달은 추가 개선 대상에서 제외되어 있다.

Viewer는 `replay_episode.py:9–41`에서 scene + qpos/qvel/ctrl을 복원하고 `mj_flex` 좌표를 저장 vertices와 대조한다. 새 physics step은 하지 않는다. 각 episode의 `scene.xml`,`trajectory.npz`,`summary.json`이 실제 존재한다. 파일럿 마지막 프레임은 Lift4.8895s/492프레임,Push1.553s/159프레임이며 종료 NPZ의 qpos/qvel/ctrl과 동일했다. IK 내부의 미성공 후보 자세는 저장 궤적이 아니다. Space 일시정지/재개,R 처음부터,끝 프레임 약1s 표시 후 반복. 임의 `--start-time`/seek 옵션은 없다.

보존된 재생 명령(작성 시 실행하지 않음;창 닫으면 다음 Task):

```bash
cd /home/rllab/selective_probing_minimal_sim
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py \
  data_collection/saltelli_20261103T205659/episodes/lift/lift_0000 \
  data_collection/saltelli_20261103T205659/episodes/push/push_0000 \
  data_collection/saltelli_20261103T205659/episodes/insertion/insertion_0000
```

대표 비교용은 위 명령의 경로를 각각 `validation/failure_evaluation_20261103T201659/{lift,push,insertion}`로 바꾸면 된다. 이 Push는3.770s 수치 중단이다. 밀기·해제까지 완주한 모습은 `validation/physical_operation_20261103T145607/push_release`를 사용한다. **재생 성공을 Task 성공이나 재실험으로 해석하지 않는다.**

## 9. 다음 Codex가 가장 먼저 할 일 — 전체 조건 읽기 전용 비교 감사

**IK 수정,물성 조정,새 실험,테스트,collector 재개부터 하지 않는다.** R의 세 대표와 D의 세 파일럿을 Task별로 대응시켜 다음을 조사한다.

1. 먼저 사용자가 보고 있는 재생 경로·표시 상태·시각을 식별한다. ‘완주 Push’,‘수치 중단 대표 Push’,‘IK 중단 파일럿 Push’를 구분한다.
2. 각 쌍의 `configuration.json`,`scene_config.json`,`action.json`,`calibration.json`,`model.json`,`provenance.json`,`scene.xml`을 나란히 비교한다. **기본 설정만 비교하지 말고 상속·override 후 실제 값**을 확인한다. 의도된 Saltelli 입력 차이와 의도치 않은 변경 후보를 분리한다.
3. 물성 경로: m의 g→kg/총질량,목표 k→보정 곡선/맞춤 기울기→Young(Pa),변형·감쇠·Poisson·격자·반경,실제 마찰·priority·solref/solimp,integrator·dt·solver/cone/impratio까지 확인한다. 실물 강성/마찰 일치를 이미 입증했다고 쓰지 않는다.
4. 제어/배치 경로: 실제 물체 크기·초기 qpos/qvel/ctrl·table/fixture/슬롯좌표,손목/패드 좌표계,actuator 종류/gain/limit/equality/gravcomp,행동 단위와 위치 명령·총 정상력 피드백·실제 접촉·정착/전이 조건을 대조한다. 초기상태/궤적 NPZ와 CSV의 실제 wrist/pad 위치·자세·관절 오차를 활용한다.
5. `provenance.json`의 소스 해시와 R/D의 `source_before/source_after/source_frozen/changes.patch`로 **당시 실행 코드**를 찾고 현재 소스와 구분한다. IK에 준 시작 관절·손목 원점·목표 자세가 어느 시점의 값인지 정적으로 추적하되,허용오차 변경이나 새 IK solve/시뮬레이션으로 결론을 만들지 않는다.
6. 결과는 ‘확인된 동일조건 / 의도된 입력 차이 / 변경 후보 / 미확인’ 비교표에 파일·필드·코드 행 근거와 함께 보고한다. 운동 부족·IK 오류의 단일 원인을 먼저 단정하지 않는다. 감사 보고 후 수정·재실행은 사용자 요청/승인 범위를 확인한다.

**확인 못한 사항**: 전체 조건의 독립적인 비교 감사와 인과관계,사용자가 실제 본 Viewer 실행 경로,실물 물성·접촉/힘 보정,현 조건에서의 3072행 완성 가능성. 실물 D435i 공통 정렬은 연구 의도이나 현재 실행 provenance는 simulation truth 사용/real sensor 미수집으로 명시한다. 실제 PiPER ROS/CAN과 센서 시험은 다른 노트북의 일이며 이 데스크톱에서 시도하지 않는다. MLP/최적화/개발441·평가882는 계획·승인이지 실행 결과가 아니다.

## 10. 절대 임의 변경하면 안 되는 승인·작업 경계

- 물성 범위·독립 균등분포·새 Insertion 높이·총 정상력 정의·행동 3개·고정 목표·기존 점수식을 지킨다. 예전 pre-compression/effort 단위를 현재 행동으로 복원하거나 추가 위치/자세 점수를 넣지 않는다.
- Lift 미세 미끄러짐/근소 높이 미달의 추가 개선을 하지 않는다. 성공률을 위해 마찰·질량·강성·gain·평가 오차를 임의 조절하거나 collision disable/teleport/rigid 대체를 하지 않는다. Insertion을 수평 Push나 다른 Task로 바꾸지 않는다.
- 정상적인 물리 실패는 승인식으로 실제 J를 기록한다. 수치 오류와 IK/실행 오류를 정상 실패·0점으로 바꾸지 않는다. `numerical_invalid` 검사 삭제 금지. 요소 반전은 경고0·유한 qpos만으로 무시하지 않는다.
- Saltelli A/B/AB 순서·샘플ID·seed·실패행을 보존한다. 실패 삭제·무작위 대체·완료행 재실행·기존 경로 덮어쓰기·fingerprint 편집으로 강제 재개하지 않는다. 표본3072개 생성과 실제 실험3072회 완료를 혼동하지 않는다.
- 현재 다음 단계는 **읽기 전용 감사**다. 새 대화 시작만으로 코드 수정·패키지 변경·시뮬레이션/테스트·대규모 수집·MLP·441/882를 실행할 권한이 생기지 않는다. 원본과 최신 사용자 결정을 지키며,미확인 원인을 가설로 유지한다.
