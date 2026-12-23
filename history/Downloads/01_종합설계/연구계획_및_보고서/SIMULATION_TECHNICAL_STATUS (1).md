# SIMULATION_TECHNICAL_STATUS — 종합설계 MuJoCo 시뮬레이션 기술·연구 현황

- **갱신 기준일:** 2026-10-22 (Asia/Seoul)
- **문서 성격:** 기존 `docs/SIMULATION_TECHNICAL_STATUS.md`를 이어가기 위한 **통합 갱신본**
- **대상 프로젝트:** Task-aware Selective Probing for Deformable Object Manipulation
- **프로젝트 기준 경로:** `/home/rllab/selective_probing_minimal_sim`
- **실행 환경:** Ubuntu 데스크톱 `rllab-pc` — **실물 PiPER/CAN 연결용 Ubuntu 노트북과 다른 기기**
- **최신 자료 기준:** 사용자가 공유한 2026-10-22 Insertion Codex 보고 및 2026-10-21 Lift/Push 보고, 10-17 물리 검증·CPU/GPU 벤치마크, 기존 2026-10-07 `3_MuJoCo_시뮬레이션_구축과_실험_현황` 문서
- **검증 범위:** 사용자가 제공한 자료와 Codex의 실행 보고를 종합했다. **이 문서를 작성하면서 데스크톱 원격 파일을 직접 읽거나 MuJoCo를 새로 실행하지 않았다.** 로컬 `docs/SIMULATION_TECHNICAL_STATUS.md`의 실제 최신 내용과의 기계적 diff/병합은 아직 수행하지 않았다.

> **핵심 주의:** (1) 실행기 구현, (2) 수치·기록의 회귀 테스트 통과, (3) 물리적으로 타당한 조작 성공, (4) 실물 PiPER 및 실물 시료와의 일치성 검증은 **서로 다른 단계**이다. 앞의 단계가 완료되었다고 뒤의 단계가 완료된 것은 아니다. 미승인 값과 단순 개발용 설정은 최종 연구 조건으로 취급하지 않는다.

---

## 0. 한눈에 보는 최신 상태

| 연구 단계 | 현재 상태 | 확인된 사실 / 남은 과제 |
|---|---|---|
| CPU/GPU 병렬 성능 조사 | **조사 완료** | CPU 6 worker 기준선 측정, RTX 2080 Ti 2장의 GPU 물리 실행 확인. GPU 본실험 채택 여부는 미정 |
| 물리적 타당성·수치 오류 검증 | **진행 중** | 기록 시각/geometry 혼동 수정, 파지 하강 원인 분석; 접촉 관통·슬립·flex 접촉·수렴성 문제 잔존 |
| Lift / Push / Insertion 개발 | **최소 실행·기록 기능 구현, 물리 검증 진행 중** | Lift 높이 도달 후 하강; Push 위치 이동 가능하나 관통; Insertion 파지 기반 실행기는 있으나 유효 15 mm 삽입 미달성 |
| 물성별 반응 검증·자동화 | **정식 연구 단계 미착수** | 과거 개발용 단일 물성 변화·구 Grasp 45조건 결과는 존재하나 최신 세 Task의 검증된 연구 데이터셋 없음 |
| Sobol·점수 예측·C0/C1/C2 평가 | **미착수** | 행동변수 범위, 물성 구간, 연구 점수식/평가 기준, 유효 데이터셋 필요 |

### 가장 최근 Insertion 결과 (2026-10-22)

- 파지 기반 Insertion **실행기·기하 검사·관측·기록**을 세 행동변수(`pre-compression`, `grasp height`, `insertion tilt angle`)를 유지하는 방향으로 구현했다고 Codex가 보고함.
- **10회** 시뮬레이션, **56개** 빠른 테스트 통과, 기존 Lift/Push 회귀 결과 동일이라고 보고함.
- 그리퍼 앞패드 상단 파지 및 길이 28 mm 평행 벽으로 **27 mm 간극의 경로**를 확보했으나, 실제 파지가 운반 과정에서 풀림.
- 별도 벽면 접촉 진단에서 **15 mm 이상 위치 진입 기록**이 있었으나 **최대 약 4.110 mm 관통**이 발생해 **정상 삽입 성공으로 인정하지 않음**.
- 더 단단한 슬롯 전단은 0.5 ms 및 0.25 ms, 0° 조건에서 모두 물체 뒤집힘으로 중단됨.
- **결론:** 연구용으로 타당한 15 mm Insertion **성공 미확인**. 진단용으로 사용한 접촉 설정은 원래 물리 모델에 영구 적용하지 않음.
- 기준 보고서: `validation/insertion_grasp_20261022T123200/REPORT.md`; 검증: 같은 폴더의 `verification.json`.

---

## 1. 연구 목표와 현행 연구 범위

### 1.1 핵심 연구 질문

변형 가능한 물체를 PiPER로 조작할 때, 매번 모든 물성을 probing하지 않고 **현재 Manipulation Task의 점수에 가장 중요한 물성 하나만 선택적으로 측정**하여, 측정 비용을 낮추면서 전체 물성 정보를 활용하는 경우(C1)에 가까운 성능을 달성할 수 있는지 평가한다.

### 1.2 2026-10-08 변경 연구계획을 기준으로 한 구성

- **Manipulation Task:** Lift / Push / Insertion. 과거 Grasp / Push / Drag는 역사적 개발 기록이며 최신 Task 목록과 구분한다.
- **최신 물성 후보:** 물체 질량 `m`, 유효 강성 `k_eff`, 테이블 유효 마찰 `mu_table_eff`. 감쇠와 그리퍼 마찰은 물리 계산에서 무시하는 값이 아니라, *독립적인 선택 probing 변수에서 제외된 요소*이다.
- **Task별 행동 변수 후보:**
  - Lift: 사전 압축량, 파지 높이, 상승 가속도.
  - Push: 밀기 속도, 접촉 높이, 측면 접촉 오프셋.
  - Insertion: 사전 압축량, 파지 높이, 삽입 기울기.
- **평가 설계:** C0(측정하지 않음), C1(세 후보 물성을 모두 측정), C2(Task별 중요한 Top-1만 측정). Sobol 민감도 분석과 점수 예측 모델 학습은 별도이면서 상호 보완적인 단계.
- **개발 우선순위:** 사용자의 명시적 결정에 따라 **Lift manipulation 등 시뮬레이션 구현이 우선**. 실물 PiPER effort 기반 질량 추정/probing은 별도 노트북·CAN 환경에서 후속 실험으로 수행.
- **점수식 정책:** 최종 `J_Lift`, `J_Push`, `J_Insertion`의 계수와 성공 허용치는 후속 연구 승인 항목. 지금은 이를 다시 계산할 수 있도록 **원시 위치·속도·접촉·변형·실패 사유·입력 설정**을 보존한다.

### 1.3 연구 데이터 생성 파이프라인 (목표; 현재 미완료)

1. PiPER + flex 물체의 물성 및 Task별 행동 조건을 정량화한다.
2. 각 조건을 MuJoCo에서 재현 가능하게 실행한다.
3. 원시 물리 지표와 연구용 점수 `J`를 수집한다.
4. **실제 시뮬레이션 점수**로 Sobol 분석하여 Task별 중요한 물성을 선정한다.
5. 같은 데이터로 예측 모델 `J_hat = f_task(theta, u)`을 학습한다.
6. C0/C1/C2에서 사용 가능한 물성 정보에 따라 행동을 선택하고 실제 점수 및 probing 비용을 비교한다.

**주의:** `4,572 episode`는 과거 논의에서 **세 물성 + Task별 세 행동변수, Sobol 표본 수 등 가정에 따라 계산한 조건부 예산**이며 현재 확정된 본실험 건수·완료 횟수가 아니다. 고정 개발 에피소드를 반복하는 시간 추정을 최신 연구 전체 예산으로 단정하지 않는다.

---

## 2. 하드웨어·소프트웨어 환경

| 항목 | 마지막으로 보고된 상태 | 비고 |
|---|---|---|
| 데스크톱 | `/home/rllab/`, `rllab-pc` | 시뮬레이션 개발 기기 |
| CPU | Intel Core i7-9700, 8코어/8스레드 | CPU 병렬 기준선 측정 완료 |
| RAM | 약 62 GiB (보고 당시 약 58 GiB 사용 가능) | 실측 당시 상태 |
| GPU | RTX **2080 Ti × 2**, 각 약 11 GiB VRAM, CC 7.5 | RTX 2080 *일반 모델이 아니라 Ti* |
| NVIDIA 드라이버 | 595.99.02 | Codex의 당시 하드웨어 보고 |
| 기본 Python | 3.12.3 | 데스크톱 기본 연구 가상환경 |
| 기존 MuJoCo | **3.13.0** | CPU·Task 개발의 보존된 기준 엔진 |
| GPU 검증용 분리 환경 | MuJoCo/MuJoCo Warp 3.16.0, Warp 1.18.0 | 본실험 기본 환경으로 전환하지 않음 |
| 실물 PiPER/CAN | **별도 Ubuntu 노트북** | 데스크톱에서 PiPER 실물 통신이 진행된 것으로 보지 말 것 |

주요 가상환경 및 프로젝트 경로:

```text
/home/rllab/selective_probing_minimal_sim/
/home/rllab/selective_probing_sim/.venv/bin/python
```

과거 채팅에는 실제 노트북의 ROS2 Jazzy / `agx_arm_ws` 설정 및 PiPER CAN 제어 이력이 있다. 그러나 해당 환경은 **현재 시뮬레이션 데스크톱과 별개**이다. 데스크톱의 ROS workspace가 없다는 조사 결과는 PiPER 노트북에 ROS가 없다는 의미가 아니다.

### 2.1 기본 물리 모델 (개발 설정)

- Menagerie AgileX PiPER 모델을 원본으로 사용. 참조 커밋: `4d038b3feae26ec82b46a4d586379114012a8ac7`.
- 3D flex 블록의 개발 초기 설정: **30 × 30 × 30 mm**, 질량 **30 g**, `4×4×4` flex 격자, Poisson 비 0.2.
- 과거 기본 `development.json`에는 Young's modulus **50 kPa**, 감쇠 **0.01 s**, `discrete` 적분, timestep **1 ms**가 기록됨. 이후 중요 진단/Task 검증은 **0.5 / 0.25 ms**도 사용. *실행별 설정 사본이 우선*.
- 초기 개발의 위치 서보 그리퍼 `kp=2000 N/m` 사용 보고가 있다. 이 설정과 제어 출력은 **실물 PiPER의 측정 effort/힘·구동 특성과 동일하지 않음**.
- MuJoCo의 `flex` 입력 `E`와 실제 시료의 실험적 유효 강성 `k_eff`는 같은 개념이라고 가정하지 않는다. 변형·접촉·하중별 힘–변위 비교 및 매핑 필요.
- 마찰, `solref/solimp`, `priority`, `impratio`, 충돌 형상은 **실제로 적용되는 접촉쌍의 값**을 확인해야 한다. 단순히 XML의 의도한 값만으로 실제 접촉 규칙을 판단하지 않는다.

---

## 3. 파일 및 폴더 구조

아래는 **사용자에게 보고된 주요 경로를 조합한 작업 지도**이다. 최신 로컬 파일 전체를 직접 검사한 결과가 아니므로 실제 존재 여부와 개별 폴더의 세부 파일은 `find` 결과를 우선한다.

```text
/home/rllab/selective_probing_minimal_sim/
├── AGENTS.md                        # Codex 작업 지침 (언급됨)
├── docs/
│   ├── RESEARCH_DECISIONS.md        # 연구 결정/승인 항목
│   ├── SIMULATION_TECHNICAL_STATUS.md # Codex가 갱신해온 기존 현황 문서
│   ├── PHYSICS_VALIDATION_2026-10-17.md
│   └── LIFT_MINIMAL_STATUS_2026-10-21.md
├── minimal_scene/
│   ├── build_piper_scene.py         # PiPER + 테이블 + flex 등 장면 생성
│   ├── grasp_development.py        # 구 Grasp 개발 코드
│   ├── push_development.py         # 구 Push 개발 코드
│   ├── drag_development.py         # 구 Drag 개발 코드 (현 Task 제외)
│   ├── piper_integration_probe.py   # PiPER 통합 진단
│   ├── lift_task.py                # 최신 Lift 최소 실행기 (보고됨)
│   ├── push_task.py                # 최신 Push 최소 실행기 (보고됨)
│   ├── insertion_task.py           # Insertion 실행기 (보고됨)
│   ├── sim_observation.py          # 공통 geometry/접촉/변형 관측
│   ├── episode_log.py              # 실행별 로그/설정/결과 기록
│   ├── config/                    # JSON 개발·Task 설정
│   └── results/                   # 과거 개발/단일 실행 산출물
├── robot_models/
│   └── mujoco_menagerie/agilex_piper/
├── benchmarks/                    # CPU/GPU 성능 측정
└── validation/                    # 검증 회차별 폴더
    ├── physics_20261017T222101/
    ├── grasp_cause_20261017T224441/
    ├── lift_minimal_20261021T000451/
    ├── push_minimal_20261021T003613/
    ├── insertion_minimal_20261020T160502/
    └── insertion_grasp_20261022T123200/
```

### 3.1 파일 역할과 주의점

| 확장자/유형 | 용도 | 읽는 방법 |
|---|---|---|
| `.py` | Task 동작 제어, 모델 생성, 관측, 분석, 테스트 | 텍스트 편집기 / IDE |
| `.json` | 물성·행동·solver·개발 설정 / 요약 / 검증 상태 | 편집기 또는 `python -m json.tool` |
| `.xml` | 특정 실행에서 생성된 MJCF 장면 모델 | `mujoco.viewer`로 정적 장면 열기 |
| `.csv` | 시간별 참상태, 힘/위치/변형, 지표 표 등 | 스프레드시트/판다스 |
| `.npz` | NumPy 상태·기록 배열 (존재할 경우) | Python/NumPy |
| `REPORT.md` | 해당 검증 회차의 해석과 결론 | Markdown 뷰어/편집기 |
| `verification.json` | 자동 확인 결과·검증 데이터 | JSON 뷰어 |
| `analysis.json` | 성능 분석·수치 추정 (있을 경우) | JSON 뷰어 |

과거 `validation/.../scene.xml`은 **모델 정적 스냅샷**이다. 해당 파일만 GUI에 열어도 접근→파지→운반→삽입 **Python 제어 시퀀스가 자동 재생되지는 않는다**. 시간별 상태(`qpos`, `qvel`, `flexvert_xpos` 등)의 재생 가능한 기록이 존재하는지는 실행 폴더를 직접 확인해야 한다. 또한 `--view` 옵션 구현은 별도 요청되었으나 **완료 보고가 대화에 아직 없다**.

### 3.2 정확한 실행 로그 출처

| 보고 폴더 | 주요 내용 |
|---|---|
| `benchmarks/20261017T214053_minimal_gpu_validation/` | CPU/GPU 벤치마크. `REPORT.md`, `analysis.json`, `verification.json` 언급 |
| `validation/physics_20261017T222101/` | 기록 기준·좌표·관통·timestep 검증. `REPORT.md`, `verification.json` |
| `validation/grasp_cause_20261017T224441/` | 파지 실패 원인, 정상력·슬립·자세 분리 진단 |
| `validation/lift_minimal_20261021T000451/` | Lift 최소 실행 및 0.5/0.25 ms 기록 |
| `validation/push_minimal_20261021T003613/` | Push 최소 실행 및 접촉 해제 후 관찰 |
| `validation/insertion_minimal_20261020T160502/` | **초기 수직 Insertion**. 넓은 슬롯 42mm / 좁은 27mm 비교 |
| `validation/insertion_grasp_20261022T123200/` | **더 최근 파지 기반 Insertion 개선 실험**, 15mm 성공 미확인 |

**실제 예:** `validation/insertion_minimal_20261020T160502/wide_dt05_c/scene.xml`은 42 mm 넓은 슬롯, timestep 0.5 ms 조건의 **장면 파일**이다. 파일 접미사 `c`의 정확한 뜻은 해당 실행 설정/보고에서 확인해야 한다. 이 XML을 GUI에 열어도 과거 Task 실행 시퀀스가 자동 재생되지 않는다.

---

## 4. 개발·검증 타임라인

| 시기 | 실제 보고된 진척 | 유의점 |
|---|---|---|
| 2026-10-04경 | 과거 Grasp/Drag 물성 격자 예비실험에서 Grasp 45조건 완료, Drag 미완료 | 최신 Lift/Push/Insertion Sobol 데이터가 아님. 당시 ZIP/원본이 현 작업 폴더에 반영됐는지 미확인 |
| 2026-10-17 | CPU 병렬 및 GPU Warp 성능 조사와 실측 검증 | GPU 계산 가능성 입증. 최신 Task용 물리 검증과 별개 |
| 2026-10-17 | 좌표/측정 수정, Lift 하강 및 접촉 모델 진단 | 파지 유지·물체 하강은 해결되지 않음 |
| 2026-10-20 | 수직 Insertion 최소 실행기, 기하/접촉 관측 구현 | 42mm 슬롯 파지 상실; 27mm 슬롯 그리퍼 충돌 |
| 2026-10-21 | Lift 최소 실행기 완료 | 높이 도달했으나 4초 유지 실패 |
| 2026-10-21 | Push 최소 실행기 완료 | 목표에 가까운 이동, 관통/물리 타당성 추가 검토 |
| 2026-10-22 | 파지 기반 Insertion 행동변수 재사용, 파지 위치/벽 간섭 개선 | 최대 4.110mm 관통·물체 뒤집힘, 유효 15mm 삽입 성공 미확인 |
| 2026-10-22 현재 | MuJoCo 뷰어로 특정 실행 `scene.xml` 정적 장면 확인 | 코드 동작 전체 재생/실시간 GUI 연동은 완료 확인 안 됨 |

---

## 5. CPU/GPU 물리 계산 성능 조사 (2026-10-17)

### 5.1 CPU 실제 벤치마크

기존 PiPER + flex **압축→유지→해제** 개발용 에피소드 사용; 각 에피소드 물리시간 3.5 s, timestep 1 ms, **12 에피소드** 조건별 측정. 이 데이터는 정식 Lift/Push/Insertion 성능이 아니다.

| CPU workers | 12회 전체 wall time | 합산 step/s | episode/s | 단일 대비 |
|---:|---:|---:|---:|---:|
| 1 | 51.74 s | 812 | 0.232 | 1.00× |
| 2 | 26.55 s | 1,582 | 0.452 | 1.95× |
| 4 | 13.79 s | 3,046 | 0.870 | 3.75× |
| 6 | 9.61 s | 4,368 | 1.248 | 5.38× |

6-worker CPU 병렬 효율은 약 89.7%. **현재 실용적 기준선: MuJoCo 3.13.0 CPU 6 worker**.

### 5.2 GPU 검증 결과

GPU용 별도 환경에서 MuJoCo Warp 3.16.0 + Warp 1.18.0을 설치하여 GPU 물리 커널을 확인했다. 렌더링 GPU 사용률이 아닌 실제 CUDA 물리 연산을 검사했다고 Codex가 보고함.

| 방식 | 병렬 환경 수 | wall time | 합산 step/s | episode/s |
|---|---:|---:|---:|---:|
| GPU 0 단일 환경 | 1 | 9.81 s | 357 | 0.102 |
| GPU 0 소규모 batch | 6 | 12.82 s | 1,637 | 0.468 |
| GPU 0 동일 물성 batch | 32 | 16.88 s | 6,637 | 1.896 |
| GPU 0+1 동일 물성 32+32 | 64 | 17.50 s | 12,802 | 3.658 |

- 첫 GPU 커널 컴파일 포함 최초 step 약 **155.57 s**. 캐시/모델 생성/저장 시간은 실행 형태에 따라 달라짐.
- GPU는 batch 내 `flex_stiffness`, `flex_damping` 등의 환경별 독립 변화에 제약이 있어, 여러 강성을 묶어 한 batch에서 처리할 수 있다고 가정하지 않는다.
- GPU(2장) vs CPU(6 workers) 수치는 **배치 구조·초기화·관측/저장 부하가 달라 엄격한 동일 조건 2.93배 비교가 아님**.
- GPU 메모리는 카드별 독립(약 11 GiB씩), VRAM 자동 합산 아님.
- GPU 결과와 CPU 결과의 접촉/관통 차이가 있어, 속도만으로 GPU를 정식 물성 데이터 생성에 채택하지 않는다.
- **정책:** CPU 6-worker 기본, GPU 병렬 경로는 물리적 동등성/호환성 검증 후 선택 적용.

참고로 4,572회 시간 예측(예: CPU 약 61분, GPU 2장 약 21분)은 **동일 개발 에피소드 반복이라는 강한 가정** 하의 외삽값. 최신 세 Task의 실제 총 시간을 의미하지 않는다.

---

## 6. 물리적 타당성 및 파지 실패 원인 검증

### 6.1 초기 물리 진단

과거 Lift/Grasp에서 물체와 그리퍼 모두 하강했다. Codex가 측정 시각/좌표 기준 오류를 일부 수정하여, 물체 중심의 하강을 손목/패드 자세/상대 이동 등으로 분리해 진단함.

- 기존 분석의 한 측정에서 물체 중심 약 **17.710 mm 하강**, 패드 병진 약 **-6.298 mm**, 패드 자세 효과 약 **+0.680 mm**, 물체 상대 이동 약 **-12.093 mm**가 보고됨. 부호·정의가 다른 좌표계의 수치를 단순 합산하지 않는다.
- timestep **1.0 / 0.5 / 0.25 ms**에서 hold 종료 바닥 높이 **32.410 / 38.794 / 39.074 mm**(해당 진단 조건). 0.5→0.25ms 수렴 경향은 있지만 실물 일치는 검증되지 않았다.
- `geom priority`로 인해 실제 접촉에 적용되는 `solref/solimp`가 의도한 flex 설정과 달랐던 점을 확인했지만, 연구 의미를 바꾸는 접촉 설정 영구 변경은 실시하지 않았다고 보고됨.
- 원인 분석 이후 **17회 시도/15회 완료/2회 엔진 미지원**, 핵심 회귀 테스트 **6개 통과**.

### 6.2 파지 손실 원인 (2026-10-17 최종 진단)

- 0.5ms·4초 유지 조건의 물체 바닥 하강: 기존 제어 **11.157 mm**.
- 이상화한 팔만 고정: **3.427 mm**; 팔·그리퍼 모두 고정: **7.575 mm**; 모두 고정하고 `impratio100` 진단: **0.262 mm**.
- 이상화 조건은 실물 PiPER 구동 결과가 아니다. 다른 조건들이 서로 작용하므로 각각의 차이를 실제 물리 기여율로 단순 해석하지 않는다.
- 순간 하중 지지력 예: 약 **0.29175 N**, 물체 중량 약 **0.29430 N**보다 작았으며 이후 지지력 감소/접촉 상실 관측.
- 실제 간격과 명령 간격 차이는 서보 기여 약 **0.606 mm**, soft-finger coupling 약 **0.548 mm**로 분해되었다고 보고됨.
- 자세 변화와 상대 미끄러짐, 접촉 compliance/friction regularization이 영향을 준다는 근거가 있음. actuator 출력 부족이 주원인이라는 근거는 확보되지 않음.
- NoSlip은 당시 `discrete + flex` 구성에서 실행 불가로 보고되었으며, 엔진 자체를 우회 수정하지 않음.

**물리 검증 상태:** 핵심 현상의 원인 후보를 분리했고 측정 코드를 보정했으나, 실물 물성·힘–변위·접촉 데이터를 이용한 외부 검증은 미완료다. 관통, 파지 유지, 수치 수렴성을 기준으로 향후 연구용 데이터 채택 여부를 구분해야 한다.

---

## 7. Task별 개발 상태와 정량 결과

### 7.1 Lift manipulation — 최소 실행기 완료, 안정 유지 미완료

- 프로그램/기록: `minimal_scene/lift_task.py` 및 공통 `sim_observation.py`, `episode_log.py` 재사용으로 보고됨.
- 동작: 접근 → 닫기·접촉 → 파지 정착 → 수직 상승 → 목표 유지 4 s → 기록·종료.
- 개발용 목표: 물체 바닥 50 mm, 유지 4 s. **최종 점수식이나 허용오차로 확정된 것은 아님**.
- 2026-10-21 검증 보고: 실제 에피소드 **7회**, 빠른 테스트 **10개**, Grasp/Push 회귀 각 1회 통과; 같은 0.5 ms 조건 기록 궤적 일치.

| timestep | 상승 종료 높이 | 유지 후 높이 | 해석 |
|---|---:|---:|---|
| 0.5 ms | 49.978 mm | 39.214 mm | 목표 근접 도달, hold 하강 |
| 0.25 ms | 49.997 mm | 39.410 mm | 위와 유사, hold 실패 지속 |

- 목표 높이를 순간 통과하는 것과 **4초 안정 유지 성공은 별개**로 기록한다. 0.5/0.25ms 유지 종료 차 약 **0.197 mm**.
- 미해결: 접촉 관통, 상대 슬립, 패드 자세/coupling, 유지 높이 감소. 최종 `J_Lift` 및 연구 성공 hold 기준 미확정.
- 보고: `validation/lift_minimal_20261021T000451/REPORT.md`; 문서 `docs/LIFT_MINIMAL_STATUS_2026-10-21.md`.

### 7.2 Push — 최소 실행기 완료, 접촉 물리 검증 필요

- 프로그램/기록: `minimal_scene/push_task.py`, Push 전용 관측/공통 기록 코드 재사용으로 보고됨.
- 동작: 초기화·정착 → 접근 → 실제 접촉 → 70 mm 개발용 밀기 명령 → 접촉 해제 → 0.3 s 관측 → 종료.
- 2026-10-21 검증: **6회 시뮬레이션**, **21개 단위 테스트** 및 기존 Push/Lift 회귀 통과.
- 0.5 ms 결과: 물체 전진 **66.546 mm**, 70 mm 목표 평면 오차 **3.469 mm**.
- 최초 접촉 **1.826 s**, 해제 **5.743 s**, 해제 후 추가 전진 **-0.006 mm**.
- 최대 접촉 관통 **약 1.168 mm**; 최종 위치 접근과 물리적 검증 완료는 다름.
- 동일 조건 0.5 ms 3회 기록 동일, 0.25 ms 비교 결과 최종 위치 차 약 **0.019 mm**.
- 연구용 Push 최종 성공 판정, 물성별 민감도, 실제 접촉력 일치 여부 미확정.
- 보고: `validation/push_minimal_20261021T003613/REPORT.md`.

### 7.3 Insertion (초기 수직 개발) — 실행·관측 완료, 준비 단계 실패

- 초기 목표: PiPER가 물체를 잡아 들어 올린 뒤 수직으로 제한된 슬롯에 넣는 파지 기반 Insertion.
- 개발용 **42 mm 넓은 슬롯**: 손가락 외곽과 기하 여유 최소 약 **2.485 mm**, 그러나 상승·운반 준비 중 **6.16 s**에 물체 접촉 상실. 물체가 잠시 들렸다가 내려오고 실제 내부 삽입 깊이는 `null`로 기록됨.
- 개발용 **27 mm 좁은 슬롯**: 당시의 닫힌 그리퍼 외곽 약 **37 mm**, 지정 수직 경로에서 그리퍼–벽 간섭으로 물리 실행 전에 차단.
- 8회 짧은 실행, 38개 단위 테스트 통과; 실제 유효 삽입 미확인.
- `validation/insertion_minimal_20261020T160502/REPORT.md` 참조.
- 예: `validation/insertion_minimal_20261020T160502/wide_dt05_c/scene.xml`은 이 초기 42 mm 조건의 장면 XML이며 **동작 재생 파일이 아님**.

### 7.4 Insertion (최신 파지 기반 개선, 2026-10-22) — 부분 개선, 연구 성공 미확인

- **수평 Push와 유사한 채널 압입 방식 C는 최종 연구 Task로 채택하지 않음.** 사용자의 명시적 결정은 *사전 압축·파지 높이·삽입 기울기* 행동변수를 유지하고, **파지한 물체의 수직 삽입**을 구현하는 것.
- 개선 진단에서 앞패드 상단 파지와 **길이 28 mm의 평행 벽 / 27 mm 간극** 경로를 확보했다고 보고. 다만 **그리퍼·물체의 원래 파지 유지 문제는 해결되지 않음**.
- 벽과의 접촉 진단에서는 15mm 초과 진입 좌표가 일부 있었지만 최대 **4.110mm 접촉 관통**이 확인되어 유효 성공으로 제외.
- 더 단단한 슬롯 전단의 0.5ms/0.25ms, 기울기 0° 조건 모두 **물체 뒤집힘** 발생.
- 실제 시뮬레이션 **10회**, 빠른 테스트 **56개 통과**; Lift/Push 회귀 동일; 기준 모델·물성·actuator/solver 및 기존 데이터 보존이라고 보고.
- **미해결:** 파지 유지, 입구 충돌·관통 해석, 4×4×4 flex 해상도 한계, 기울기·접촉력·timestep 수렴성, 최종 허용 오차.
- 보고: `validation/insertion_grasp_20261022T123200/REPORT.md`.

### 7.5 세 Task의 구현 상태 구분

| 항목 | 실행/관측/기록 | 물리적으로 연구 가능한 작업 성공 | 원래 행동변수·물성 sweep | 최종 점수식 |
|---|---|---|---|---|
| Lift | 구현·테스트됨 | **4초 파지 유지 미확인** | 미완성 | 미확정 |
| Push | 구현·테스트됨 | **위치 접근 관측; 관통·타당성 검증 필요** | 미완성 | 미확정 |
| Insertion | 구현·테스트됨 | **15 mm 유효 삽입 성공 미확인** | 미완성 | 미확정 |

---

## 8. 초기 Grasp/Push/Drag 개발 및 과거 데이터 — 최신 연구와 구분

- 10월 초 초기 단일 시연: Grasp 50 mm 목표에 접근했다가 hold 후 약 32.45 mm로 감소; Push 물체 약 66.63 mm 이동; Drag 약 68.60 mm 이동. 모두 **개발 단일 실행**이며 실물 성공률이 아님.
- 과거 예비 격자: Grasp E=10/30/50 kPa × `mu_grip`=0.1/0.3/0.5 × 다섯 그리퍼 폭 명령 = **45조건 실행**. Drag 45조건은 당시 미완료(완료 0). 단순 접촉 최대 관통 **0.727~7.399 mm** 보고; 큰 관통 사례의 물리 적합성 문제 잔존.
- 이 자료는 구 Task 기준의 **중단된 사전 검증 기록**이며, 변경된 Lift/Push/Insertion의 완성된 Sobol 데이터셋으로 통합하지 않는다.
- 옛 ZIP 파일의 실험 결과가 현재 데스크톱 `minimal_scene/results/`에 복구/반영되었는지는 별도 확인 필요. 당시 중단 체크포인트/참조 파일과 현재 프로젝트의 존재를 혼동하지 말 것.

---

## 9. 사용자용 파일 탐색, MuJoCo 관찰 및 실행 방법

### 9.1 프로젝트 구조를 실제로 확인하기 (읽기 전용)

```bash
cd /home/rllab/selective_probing_minimal_sim
find . -maxdepth 3 -type d | sort
find minimal_scene -maxdepth 2 -type f \( -name '*.py' -o -name '*.json' \) | sort
find validation -type f \( -name '*.md' -o -name '*.json' -o -name '*.csv' -o -name '*.npz' \) | sort
```

최근 Insertion 결과 폴더 열기:

```bash
xdg-open /home/rllab/selective_probing_minimal_sim/validation/insertion_grasp_20261022T123200
```

최근 연구 현황 및 보고 읽기:

```bash
less /home/rllab/selective_probing_minimal_sim/docs/SIMULATION_TECHNICAL_STATUS.md
less /home/rllab/selective_probing_minimal_sim/validation/insertion_grasp_20261022T123200/REPORT.md
```

### 9.2 정적 모델을 MuJoCo viewer에 열기

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -m mujoco.viewer \
  --mjcf=/home/rllab/selective_probing_minimal_sim/validation/insertion_minimal_20261020T160502/wide_dt05_c/scene.xml
```

이 명령은 **옛 42 mm Insertion 개발 장면**을 연다. `Run`을 눌러도 해당 실험의 Python 행동 순서가 자동 실행되지 않는다. 실험의 과거 시각별 상태를 보여주려면 저장된 트레이스 재생 또는 해당 Task Python 컨트롤러와 뷰어의 실제 연결이 필요하다.

### 9.3 실제 Lift / Push / Insertion 행동 실시간 관찰

- 사용자가 `mujoco.viewer.launch_passive()` 등을 이용해 Task 전체 과정을 눈으로 보고 싶다고 요청했으나, **그 기능의 구현 완료 결과는 대화에 전달되지 않음**.
- `minimal_scene/{lift,push,insertion}_task.py --view` 등은 **현재 지원 여부 확인 전에는 실행 가능한 공식 명령으로 간주하지 말 것**.
- Codex가 정확한 실행 옵션과 뷰어 연결을 구현·검증한 후 명령을 확인해야 한다. 정적 XML과 실시간 동작을 혼동하지 말 것.

### 9.4 직접 실험 조건 바꾸기 전 확인 사항

1. `minimal_scene/config/`의 실제 JSON 파일과 각 Task의 `--help`(지원 시), Python argument parser를 확인한다.
2. 변경 가능한 키와 Python 코드/장면 생성기의 실제 반영 경로를 확인한다. `mass`, `timestep`, `E` 등은 문서상 용어와 JSON 키가 반드시 같지는 않다.
3. 기존 연구 기준 파일을 덮어쓰지 않고 **별도 설정 복사본과 고유 run-ID**를 사용한다.
4. 실행별 생성 XML, 설정 사본, 입력, 시간별 결과, 경고, 버전, 해시를 함께 보존한다.
5. 실제 PiPER effort·실물 센서 데이터를 측정했다고 기록하지 않는다.

---

## 10. 현재 우선 해결할 기술·연구 문제

### 우선 1: Insertion이 유효한 15 mm 삽입에 도달하지 못하는 이유 해결

- 파지 상태를 유지하는 **실제** 접촉·하중 경로 확인: 상대 미끄러짐, 패드 법선력·자세·coupling, 실제 명령/반응 간격, 물체의 중력 지지.
- 4.110 mm 관통의 **정확한 발생 위치·접촉쌍·시각**과 슬롯 입구 충돌·물체 뒤집힘 분리.
- 물체 변형으로 가능한 합법적 진입과 solver 관통/충돌 형상 오류를 분리.
- 접촉쌍별 실제 파라미터, 충돌 반경, timestep 0.5/0.25ms에서 물리적 수렴성 확인.
- 강성/마찰/구동기 gain을 결과를 좋게 만들기 위해 임의로 변경하지 않는다.
- 기하학적 제약으로 원래 행동을 수행하기 불가능하다면 파지 위치·경로·fixture 변경의 근거와 연구 영향에 대한 승인을 요청한다.

### 우선 2: Lift / Push 최소 실행기 물리적 한계 구분

- Lift는 50mm 도달과 4초 유지 실패를 별개 이벤트로 보존.
- Push는 66.546mm 이동과 1.168mm 접촉 관통을 동시에 기록하고 수치 관통을 허용 성공으로 취급하지 않음.
- 기존의 수렴성 테스트와 물성 매핑을 이용해 연구 데이터로 채택 가능한 조건을 분류.

### 우선 3: 최신 Task 세 개의 공통 관측·기록·자동화 보완

- 필수 필드: run-ID, seed, 물성값/원시 model 파라미터, 행동변수, 단계별 timestamp, 관절 qpos/qvel, 패드/물체 geometry, 상대 슬립, 접촉 힘, flex 변형, 접촉/관통, 실패 원인, solver warnings, 파일 해시.
- 실패/미완료/수치 오류를 포함하고, 유효성 필터와 연구용 점수 산출을 나중에 재현할 수 있어야 한다.
- 물성 sweep 및 Sobol은 **시뮬레이션 물리적 유효성, 입력 반영, 범위/점수식 승인** 전에는 진행하지 않는다.

### 병행/후속: 실물 PiPER probing

- PiPER와 CAN 통신하는 Ubuntu 노트북에서 질량 추정 및 effort mass resolution 사전 실험을 별도로 재개할 예정.
- 실물 데이터가 없으므로 현재 MuJoCo의 30 g 예시 물체와 실제 force/effort resolution의 일치가 입증된 것은 아니다.

---

## 11. 근거/출처 및 확실성 구분

1. **로컬 본문을 실제로 받은 역사적 문서:** `3_MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07*.md` — 초기 환경·모델·예비실험 상태.
2. **사용자가 화면으로 제공한 Codex 보고:** 10/17 GPU/CPU 성능 및 물리 오류 진단, 10/17 grasp_cause, 10/21 Lift/Push, 10/20 initial Insertion, 10/22 grasp-based Insertion.
3. **Codex가 갱신했다고 보고한 데스크톱 경로:** `docs/SIMULATION_TECHNICAL_STATUS.md` 및 여러 `validation/.../REPORT.md`, `verification.json` 등. 이 문서 작성 시 **그 파일의 원본 바이트를 실시간으로 읽지는 않았다**.
4. **사용자의 명시적 최신 결정:** (a) manipulation 우선, (b) 실물 PiPER effort probing 후속, (c) 연구 점수식 후속 확정, (d) 원래 노션의 파지 기반 Insertion 유지, (e) 수평 Push 유사 방식 C는 연구 최종 방식으로 채택하지 않음.

표의 수치들은 Codex가 해당 조건에서 보고한 **실험별 값**이다. 시각, 물성, timestep, 제어기, 슬롯 설정, 관측 정의가 다른 실행 간의 수치를 혼합·평균해 연구 결론을 내리지 말 것. 오랫동안 실행된 세션의 문서/파일이 현재 데스크톱에서 수정되었을 가능성은 있으며, 최종 원본 비교는 사용자의 Ubuntu 환경에서 수행해야 한다.

---

## 12. 이 문서를 로컬 현황 파일에 반영할 때

현재 제공한 `SIMULATION_TECHNICAL_STATUS.md`는 **이 채팅에서 새로 생성한 갱신본**이다. 사용자의 Ubuntu 데스크톱 `/home/rllab/selective_probing_minimal_sim/docs/SIMULATION_TECHNICAL_STATUS.md`를 자동으로 덮어쓴 것이 아니다.

다운로드 파일을 데스크톱에 옮겨 기존 문서와 비교한 뒤, 기존 Codex 현황 문서에만 존재하는 최신 세부 사실·추가 코드를 누락 없이 병합한다. **비교 없이 단순 덮어쓰지 않는 것이 바람직하다.**

완료 기준은 단순히 코드/테스트가 실행된 것이 아니라, **Task별 물리적 유효성과 재현성을 통과하고, 물성별 데이터 수집 및 후속 직접 Sobol 분석으로 연결 가능한 것**이다.
