# 단계 A — 연구계획 기준 문서 및 승인 기록 읽기 전용 감사

> **2026-11-16 현행 안내:** 아래는 **2026-10-27 당시의 읽기 전용 감사 원문**이며 당시 미정/제안 범위를 현행으로 해석하지 않는다. 최신 승인 범위·중단 상태·분석은 `CHAT_HANDOFF_20261116.md` 및 `RESEARCH_DECISIONS.md` 맨 위 절을 따른다. 현재 k_eff.3–1N/mm·최신행동범위·Lift1024분석완료,Push814유효/210null,Insertion보존/자동재개금지다. 아래 감사 당시 원문·해시·결론은 역사 기록으로 그대로 보존했다.

조사일: **2026-10-27 (Asia/Seoul)**. 프로젝트: `/home/rllab/selective_probing_minimal_sim/`.

**결론:** 전체 연구 흐름을 가장 완전하게 설명하는 로컬 원본은 `docs/source/연구계획_최종통합_2026-10-07.md`의 **현재 본문 0/A1–A9/B1–B7**이다. 그러나 이 문서도 확정 실행 SOP가 아니며, 이후 Insertion 개발 승인 기록과 입력 정의가 충돌한다. 본문·과거 부록·후속 개발 승인·실제 실행 원자료를 연결한 문서 맵이 필요하다. 연구 분포·점수·제어 대응을 모두 확정한 단일 문서는 확인되지 않았다.

## A. 조사 범위, 파일 존재 여부, Git 상태(읽기 전용)

### A.1 범위와 수행하지 않은 작업

- 프로젝트 전체 파일 경로를 탐색하고, 프로젝트 관련 Markdown **276개(내용 해시 기준 42종)**를 검색했다. validation/benchmark 안의 코드·설명서 사본 및 과거 현황 백업도 포함했다. Menagerie 외부 모델 설명서, `.git` 내부 및 `.venv-gpu`의 패키지 문서는 연구계획 문서 후보 집계에서 제외했다. 이 제외 영역도 파일 보존용 전체 내용 해시에는 포함했다.
- 연구 원본·요약·승인 장부·각 단계 PLAN/REPORT/REVIEW·config·Python 원문·기존 JSON/CSV/JSONL을 읽었다. Python은 표준 라이브러리로 파일 검색·JSON/CSV 파싱·해시 집계만 했으며, 프로젝트 모듈·MuJoCo를 import하거나 실행하지 않았다.
- **시뮬레이션, 테스트, 벤치마크, Viewer 재생, 로봇 제어, 패키지 설치, 외부 네트워크 요청은 모두 0회**다. 예전 검증 파일의 PASS는 당시 기록이며 이번 재검증이 아니다.
- 신규 보고서 외에는 파일을 만들거나 수정하지 않았다. `/tmp` 스크립트도 생성하지 않았다. 과거 대화의 일회성 Viewer 작업과 `simctl` 제안은 이번 실행에 포함하지 않는다.
- 읽기 순서: `AGENTS.md` → `docs/RESEARCH_DECISIONS.md` → `docs/SIMULATION_TECHNICAL_STATUS.md` → `docs/PROVENANCE_AND_OPEN_ITEMS.md` → 원문/개발 기록 → `docs/NEXT_STEPS.md`의 절차 참고. NEXT_STEPS의 import/시험 제안은 이번 사용자의 금지 지시 때문에 실행하지 않았다.
- 보존용 사전 목록: **14,629개 파일, 합산 파일 크기 4,153,719,129 bytes**. 경로순 SHA-256 결합 해시: `e36bbe3e6ae23fd859da6c7ba3c10e9686973a13b4e8081d9792effb5ad9e433`. Git 내부/패키지 파일도 포함한 값이며 연구 데이터 개수가 아니다.

**최종 보존 확인:** 보고서 경로를 제외한 14,629개 파일의 내용·경로 결합 해시와 합산 크기가 조사 전 값과 **완전히 일치**했다. 새로 추가된 파일은 이 보고서 1개뿐이며 Menagerie Git status도 다시 빈 출력/동일 HEAD로 확인했다. Git 내부 파일도 보존 해시에 포함했다.

### A.2 특정 파일의 실제 존재

| 요청/관련 경로 | 확인 |
|---|---|
| `AGENTS.md` | 존재. 프로젝트 내 같은 이름의 파일은 이 1개 확인 |
| `docs/RESEARCH_DECISIONS.md` | 존재. 연구 원문을 요약한 문서 |
| `docs/SIMULATION_TECHNICAL_STATUS.md` | 존재. 10월 17–22일 후속 기술 기록 포함 |
| `docs/PROVENANCE_AND_OPEN_ITEMS.md`, `docs/NEXT_STEPS.md` | 존재 |
| `EXPERIMENT_PLAN.md`, `RESEARCH_PLAN.md` | 프로젝트 루트에 없음 |
| `docs/EXPERIMENT_PLAN.md`, `docs/RESEARCH_PLAN.md` | 없음 |
| 프로젝트 내부 유사 이름/프로토콜·승인 파일 | 실제 경로/내용 검색에서 독립적인 위 두 이름의 계획서 또는 별도 완성 프로토콜을 확인하지 못함. `validation/*/PLAN.md`와 연구 원문 B1이 실제 대응 자료 |
| `docs/source/연구계획_최종통합_2026-10-07.md` | 존재. 1,500행 이상의 본문+역사 부록 |
| `docs/source/MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07.md` | 존재. 2026-10-04 중단 개발 기록 포함 |
| 원문이 언급하는 9월 20일 통합안·10월 6일 변경안 | 독립 파일로는 미확인. 연구 원문의 부록 1/2에 원문 보존 |
| `docs/HOW_TO_RUN_EXPERIMENTS.md`, 루트 `simctl` | 조사 시작 파일 목록에는 없음. 이번 생성 대상 아님 |
| 요청 보고서 `docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md` | 조사 시작 시 없음. 신규 생성 대상으로 선정 |

원문 내용 SHA-256은 `docs/source/SOURCE_SHA256.txt`의 값과 일치한다. 목록에는 원래 업로드 파일명 `(1)`, `(3)` 등이 적혀 있으나 현재 로컬 사본은 위 경로다. 이를 별개의 추가 원본 파일이 존재하는 것으로 세지 않았다.

- 연구 원문: `c12f1390e93edb121a1fc50b3e4a1551402b1bf5b5ff4f43c640c4385396e36d`
- 시뮬레이션 원문: `93c503379d12a31090cc459b10852b805bd8fc70df90e170ece66ad96304440c`

### A.3 Git 경계와 상태

- 루트에서 `GIT_OPTIONAL_LOCKS=0 git rev-parse --show-toplevel`은 `not a git repository`로 종료했다. 프로젝트 전체를 관리하는 Git 저장소는 확인되지 않았다.
- 내부 `.git` 경계는 `robot_models/mujoco_menagerie/.git` 1개 확인.
- 해당 저장소 `status --porcelain=v1` 출력은 비어 있었으며 HEAD는 `4d038b3feae26ec82b46a4d586379114012a8ac7`이다.
- `GIT_OPTIONAL_LOCKS=0` 읽기 조회만 했으며 add/commit/reset/checkout/init/fetch를 하지 않았다. 프로젝트 루트가 Git이 아니므로 루트 소스의 clean 여부를 Git으로 주장하지 않는다.

### A.4 발견한 문서 목록(같은 내용은 대표 경로로 합침)

아래는 검색한 42종 전체의 대표 경로·실제 첫 제목이다. ‘동일 내용 수’는 보관 사본 수이지 독립 승인 횟수나 실험 횟수가 아니다. 특히 minimal_scene의 과거 안내 3종은 각각 79개 사본이 있어 문서 개수로 증거 강도를 판단하면 안 된다.

| 대표 경로 | 실제 제목 | 동일 내용 수 |
|---|---|---:|
| `AGENTS.md` | AGENTS.md — 종합설계 / simulation desktop | 1 |
| `README_FIRST.md` | 처음 읽어주세요 — 데스크톱 Codex 설치 꾸러미 | 1 |
| `benchmarks/20261017T214053_minimal_gpu_validation/PLAN.md` | Approved small validation | 1 |
| `benchmarks/20261017T214053_minimal_gpu_validation/REPORT.md` | CPU / MuJoCo Warp small validation — 2026-10-17 | 1 |
| `docs/GPU_CPU_VALIDATION_2026-10-17.md` | 2026-10-17 small CPU / GPU validation | 1 |
| `docs/GRASP_CAUSE_ANALYSIS_2026-10-17.md` | PiPER 파지 유지 원인 분석 — 2026-10-17 | 1 |
| `docs/GRASP_INSERTION_STATUS_2026-10-22.md` | 원래 파지 기반 Insertion 현황 — 2026-10-22 | 1 |
| `docs/INSERTION_MINIMAL_STATUS_2026-10-21.md` | Insertion 최소 실행 시스템 현황 — 2026-10-21 | 1 |
| `docs/LIFT_MINIMAL_STATUS_2026-10-21.md` | Lift 최소 구현 상태 — 2026-10-21 | 1 |
| `docs/NEXT_STEPS.md` | First Codex session — read-only desktop audit | 1 |
| `docs/PHYSICS_VALIDATION_2026-10-17.md` | PiPER + 3D flex 물리 진단 결과 — 2026-10-17 | 1 |
| `docs/PROVENANCE_AND_OPEN_ITEMS.md` | Provenance, priority, contradictions and gaps | 1 |
| `docs/PUSH_MINIMAL_STATUS_2026-10-21.md` | Push 최소 실행 시스템 현황 — 2026-10-21 | 1 |
| `docs/RESEARCH_DECISIONS.md` | Current research decisions — source: 2026-10-07 final integration | 1 |
| `docs/SIMULATION_TECHNICAL_STATUS.md` | MuJoCo simulation status / technical handoff | 1 |
| `docs/source/MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07.md` | MuJoCo 시뮬레이션 구축과 실험 현황 | 1 |
| `docs/source/연구계획_최종통합_2026-10-07.md` | 연구계획 최종 통합본 — 최신 결정·승인 대기안·실험 준비 | 1 |
| `minimal_scene/README.md` | MuJoCo 최소 장면 — 개발 단계 1 | 79 |
| `minimal_scene/구축_단계.md` | MuJoCo 시뮬레이션 구축 단계 | 79 |
| `minimal_scene/진행기록.md` | MuJoCo 시뮬레이션 구축 진행 기록 | 79 |
| `validation/grasp_cause_20261017T224441/PLAN.md` | Approved cause isolation | 1 |
| `validation/grasp_cause_20261017T224441/REPORT.md` | PiPER 파지 유지 및 접촉 모델 원인 분석 | 1 |
| `validation/grasp_cause_20261017T224441/comparison.md` | 제목 없음 | 1 |
| `validation/grasp_cause_20261017T224441/documentation_before/SIMULATION_TECHNICAL_STATUS.md` | MuJoCo simulation status / technical handoff | 1 |
| `validation/insertion_grasp_20261022T123200/PLAN.md` | Approved grasp-based Insertion implementation ledger | 1 |
| `validation/insertion_grasp_20261022T123200/REPORT.md` | 원래 행동변수를 유지한 파지 기반 Insertion 검증 — 2026-10-22 | 1 |
| `validation/insertion_grasp_20261022T123200/REVIEW.md` | Review / fix evidence | 1 |
| `validation/insertion_grasp_20261022T123200/documentation_before/SIMULATION_TECHNICAL_STATUS.md` | MuJoCo simulation status / technical handoff | 1 |
| `validation/insertion_minimal_20261020T160502/PLAN.md` | Approved Insertion minimal implementation ledger | 1 |
| `validation/insertion_minimal_20261020T160502/REPORT.md` | Insertion 최소 실행 시스템 — 2026-10-21 | 1 |
| `validation/insertion_minimal_20261020T160502/REVIEW.md` | Independent static review and fix ledger | 1 |
| `validation/insertion_minimal_20261020T160502/documentation_before/SIMULATION_TECHNICAL_STATUS.md` | MuJoCo simulation status / technical handoff | 1 |
| `validation/lift_minimal_20261021T000451/PLAN.md` | Approved Lift minimal implementation — executing inline | 1 |
| `validation/lift_minimal_20261021T000451/REPORT.md` | Lift 최소 구현 및 물리 검증 결과 | 1 |
| `validation/lift_minimal_20261021T000451/REVIEW.md` | Independent static review and resolution | 1 |
| `validation/lift_minimal_20261021T000451/documentation_before/SIMULATION_TECHNICAL_STATUS.md` | MuJoCo simulation status / technical handoff | 1 |
| `validation/physics_20261017T222101/PLAN.md` | Approved CPU physical validation | 1 |
| `validation/physics_20261017T222101/REPORT.md` | PiPER + 3D flex 물리 진단 및 최소 수정 결과 | 1 |
| `validation/push_minimal_20261021T003613/PLAN.md` | Approved Push minimal implementation — inline execution ledger | 1 |
| `validation/push_minimal_20261021T003613/REPORT.md` | Push 최소 실행 시스템 구현·검증 결과 — 2026-10-21 | 1 |
| `validation/push_minimal_20261021T003613/REVIEW.md` | Review and bounded execution record | 1 |
| `validation/push_minimal_20261021T003613/documentation_before/SIMULATION_TECHNICAL_STATUS.md` | MuJoCo simulation status / technical handoff | 1 |

## B. 전체 실험 플로우 기준 문서와 우선순위

### B.1 기준 문서 맵

| ID | 정확한 경로·제목 | 기준으로 쓸 범위 | 한계 |
|---|---|---|---|
| R | `docs/source/연구계획_최종통합_2026-10-07.md` — 연구계획 최종 통합본 — 최신 결정·승인 대기안·실험 준비 | 현재 본문 0/A1–A9/B1–B7: 목적, 세 Task, 물성·행동·관측·점수·Sobol·모델·C조건·예산·승인 1–20 | 초안·미정이 남아 있는 통합 전달본. ‘최종’이 전 조건 승인을 뜻하지 않음 |
| H | R의 `부록 1. 1_연구계획_최신통합_발표대조_2026-09-20 (2).md`, `부록 2. 1_추가 수정_Selective_Probing_연구설계_변경사항_2026-10-06(1).md` | 이전 승인·설계 변경의 원문 근거 | 현재 본문을 대체하는 새 승인서가 아님 |
| D | `docs/RESEARCH_DECISIONS.md` — Current research decisions — source: 2026-10-07 final integration | 빠른 승인 상태 확인과 R의 장·절 연결 | R을 요약한 2차 자료. 10월 22일 Insertion 입력 변경이 아직 반영되지 않음 |
| P | `docs/PROVENANCE_AND_OPEN_ITEMS.md` — Provenance, priority, contradictions and gaps | 출처 계층·장비 분리·미제공 자료 | ‘old implemented’ 설명은 초기 인수인계 시점이며 이후 Task 구현은 T/원자료와 연결해야 함 |
| T | `docs/SIMULATION_TECHNICAL_STATUS.md` — MuJoCo simulation status / technical handoff | 구현과 미해결 물리 문제. 특히 `Verified desktop follow-up — 2026-10-21 minimal Lift/Push/Insertion…`, `2026-10-22 original grasp-based Insertion` | 연구계획 전체를 재승인하는 문서 아님. 앞의 역사 부분과 후속 절을 분리 |
| I | `validation/insertion_grasp_20261022T123200/PLAN.md`, `REPORT.md` §§1,3–9 및 `docs/GRASP_INSERTION_STATUS_2026-10-22.md` | pre-compression·높이·tilt 개발 승인, fixture/원본·진단 분리, 실행 결과 | 로컬 기록이 사용자 지시를 전하는 형식. 최종 연구 범위·점수 일괄 승인 아님 |
| N | `validation/insertion_grasp_20261022T123200/notion_sources.json` | 당시 저장한 Notion 제목·편집일·짧은 발췌 | 페이지 전체 사본·승인 대화 원문 아님. 이번 외부 접속/진위·최신 상태 재검증 없음 |
| V | `validation/{physics_20261017T222101,grasp_cause_20261017T224441,lift_minimal_20261021T000451,push_minimal_20261021T003613,insertion_minimal_20261020T160502,insertion_grasp_20261022T123200}/`의 PLAN/REPORT/analysis/verification/실행 기록 | 특정 개발 변경의 승인 범위, 당시 시행·실패·검증 사실 | 회귀 성공·실행 완료가 연구 성공은 아님 |

R 한 문서가 주제상 가장 완전하지만 승인되지 않은 값을 채운 실행 SOP는 아니다. 사용 가능한 기준은 **R의 승인 상태 + H의 유지되는 이전 승인 + I의 범위 한정 개발 변경 + V의 실제 시행 증거**를 잇는 맵이다.

### B.2 우선순위 적용 원칙

1. AGENTS와 R §0.1에는 **“가장 최근의 사용자 명시 결정 → 기존 승인 내용 → 승인 대기 제안 → 과거 자료”**라는 내용 기반 우선순위가 적혀 있다. 파일 mtime이나 제목 순 정렬과 다르다.
2. 실제 설치·파일·구현·기록 존재 여부는 현재 로컬 파일이 과거 서술보다 직접적인 증거다. 다만 이번에는 설치 패키지 import/물리 검증 없이 **정적 파일 및 저장 메타데이터 수준**만 조사했다.
3. 이후 보고서가 “사용자 승인”을 적었다고 그 안의 모든 fixture·수치·연구 결론까지 자동 승인하지 않는다. **개발 수행 권한 / 한 조건의 개발 기본값 / 본평가 범위·분포 승인**을 분리한다.
4. 독립적인 사용자 승인 대화 전체 export와 서명된 승인표는 확인되지 않았다. R은 사용자 결정을 재기록한 원본 통합 문서, I는 후속 사용자 지시를 인용한 개발 장부다. 승인 등급은 이 출처 한계를 동반한다.
5. 충돌 항목은 D/E에서 병렬로 보존한다. 이번 감사는 승인 상태를 새로 확정하거나 연구결정 문서를 고치지 않는다.

## C. 기준 문서의 실제 목차 및 단계별 출처 맵

### C.1 R의 현재 본문 실제 목차

다음은 파일의 1–605행에서 추출한 실제 제목이다. 605행 이후 역사 부록에 반복되는 A1–B7과 혼동하지 않는다.

```text
# 연구계획 최종 통합본 — 최신 결정·승인 대기안·실험 준비
## 0. 문서 기준과 읽는 방법
### 0.1 통합한 자료와 우선순위
### 0.2 상태와 발표자료 포함 여부는 별개
### 0.3 지금 바로 읽어야 할 핵심
### 0.4 협업 원칙
## A1. 연구 목표·가설·비교 조건
### A1.1 연구 질문
### A1.2 조건별 제공 정보
## A2. 물체·장비·환경
### A2.1 물체 구성
### A2.2 장비·진척 상태의 구분
## A3. 물성 정의·범위·분포
### A3.1 현재 물성 정의
### A3.2 최신 범위·분포 상태
### A3.3 제외·통제 물성 및 MuJoCo 대응
## A4. Task·행동변수·고정 조건
### A4.1 확정된 Task 목표와 값
### A4.2 최신 행동 초안 — 아직 승인 대기
### A4.3 Insertion 기하 정의와 한계
## A5. 점수·관측·판정
### A5.1 Lift — 기존 Grasp 점수 유지
### A5.2 Push — 기존 위치 점수 유지
### A5.3 Insertion — 목적 확정, 수치·결합 초안
### A5.4 과거 Drag 판정의 보존 경계
## A6. 실제 probing·힘 해석·비용
### A6.1 세 probing의 역할
### A6.2 번호 3: PiPER 힘 피드백 확인
### A6.3 번호 5: k probing 세부 초안
### A6.4 들기·밀기: 결과 대기 원칙
### A6.5 번호 17: 비용 정의
### A6.6 공통 관측
## A7. System Overview·모델·Sobol·계산 예산
### A7.1 현재 파이프라인
### A7.2 번호 18: 이미 정한 것과 남은 구현 설정
### A7.3 번호 19: 기존 예산과 재계산
## A8. 주요 문헌 아이디어의 적용 기록
## A9. 개발 확인 항목 — 현재 범위로 갱신
## B1. 번호 1–20 결정 장부
## B2. PUSH 힘 센서 조사 이력과 현재 위치
## B3. 시료·기타 물품 준비
## B4. MuJoCo·소프트웨어 환경
## B5. 실제 실험 준비·데이터·일정
### B5.1 세 작업 흐름
### B5.2 본평가까지의 계획상 순서
### B5.3 남길 데이터
## B6. 다음 채팅 인수인계 프롬프트
## B7. 변경 이력·검증 범위
### B7.1 과거 → 현재 대응
### B7.2 이번 문서에서 확인한 것과 하지 않은 것
## 부록. 제공 원문 보존
```

부록 1은 610행부터이며 그 안의 제목은 `연구계획 최신 통합본 — 교수님 발표자료 대조 및 실험 준비`(618행), A3(725행), A4(755행), A6(841행), A7(914행) 등에 과거 승인을 보존한다. 부록 2는 1193행부터이며 제목 `Task-aware Selective Probing 연구 설계 변경사항 정리`(1201행), 물성 변경·질량·controlled weight·형상·Sobol 규칙·probing 분리·마찰·Task 교체·Safe Lift·Push·Constrained Insertion·framing·선행 검증·미확정 항목의 14절로 구성된다. **반복되는 ‘확정’ 제목의 시점은 해당 부록의 시점**이다.

### C.2 전체 흐름의 단계별 출처

| 단계/항목 | 가장 직접적인 출처 | 확인된 내용과 미정 경계 |
|---|---|---|
| 연구 목적·H1/H2/H3 | R A1.1, 74–84행 | task별 직접 Sobol 순위, C2–C0 성능, C2–C1 성능/비용. 비열등성 한계·반복수 미정 |
| C0/C1/C2 정보 장벽 | R A1.2, 86–102행; AGENTS `Research integrity` | 0/3/1개 **실제 추정** 정보. C1 oracle 아님; 참값은 평가 로그와 선택기 입력 분리 |
| 시료·장비·고정 형상 | R A2.1–A2.2; B3/B4 | 약30mm 통제 블록, PiPER follower, D435i 방향. 실물 형상·시료 배치/질량 계측 자료 필요 |
| 물성 정의·범위·분포 | R A3.1–A3.3, B1 #4/#8 | m/kg, k_eff/N/mm, μ/무차원. m·μ 분포 미정, k 제안만 있음. E(Pa) 직접 대입 금지 |
| 행동변수·범위·분포 | R A4.1–A4.3, B1 #10–15; H A4; I §1/4 | 구/신/개발 버전 구분 필요. 행동 확률분포는 독립 승인 미확인 |
| 고정 목표·기하 | R A4.1; H A4 목표 표; I §§3–4 | Lift50mm/4s, Push목표70mm/해제+.3s, Insertion15mm/10mm/s. 슬롯27mm는 개발 후보 |
| 관측·Task 점수 | R A5.1–A5.4; A6.6; B5.3 | 실제 폭/높이·contact/release 시간. Lift식 유지, Push 계수·Insertion 결합식 미정 |
| probing·힘·시간 비용 | R A6.1–A6.6; B1 #1–7/#17 | 복원 관찰 제외. 힘 환산/질량·속도/마찰 실물 결과 대기. 시간 경계 세부 미정 |
| 개발 sweep와 수치 타당성 | R A9 D01–D16; 시뮬레이션 원문 §§3–6; V REPORT | 구 Grasp/Drag 9×5 격자는 역사. 최신 Task 조건의 승인된 완성 sweep 명세는 미확인 |
| 구조화 공동 데이터 | R A7.1, 354–369행 | `(θ,u,J)`를 수집해 직접 Sobol과 점수 예측 학습에 **같이** 사용 |
| Sobol | R A7.1/A7.3; A3.3 | 독립성·가능 조합을 사전 정의, 교환행 구조 유지. C2는 물성3개 중 total-order top1 |
| 예측 모델 | R A7.1–A7.2 | `J_hat=f_task(θ,u)`. 모델 종류·정규화·분할/후보 수 미정. 최적 행동 정답 policy 아님 |
| 행동 선택·최종 평가 | R A7.1–A7.2; B5.2 | 미측정 물성에 대해 각 고정 후보의 점수를 평균 후 argmax. 개발 후 기준 동결·독립 평가 |
| 예산·반복·통계 | R A7.3; B1 #19–20; B5.3 | D6/N128일 때3072+300+1200=4572 조건부 산술. 실물 반복/배분·통계 기준 미정 |
| 현재 구현 대조 | T 후속 절, V action/scene/model/provenance/metrics/events/summary | 코드가 지원하는 범위와 실제 시도 범위를 승인 범위로 승격하지 않고 E/F에서 구분 |

### C.3 수식 및 샘플링의 확정 경계

- Lift: `ε=max_t max(0,(W0-W(t))/W0)`, `δ=max(0,ε−0.10)`, `Q_shape=(1+exp(−0.08/0.03))/(1+exp((δ−0.08)/0.03))`, `J_Lift=R_hold*Q_shape`. R A5.1의 유지되는 승인식이다. 실제 폭의 방향·필터·가림과 높이 허용오차/유지 시간 판정은 별도 구현 조건이다.
- Push: `Q_pos(d)=(1+exp(−r_pos/s_pos))/(1+exp((d−r_pos)/s_pos))`, `J_Push=Q_pos(d)`. `d`는 실제 해제+.3s의 평면 중심 오차. **r_pos/s_pos 숫자는 미정**이며 설명용5mm/1–2mm를 사용하지 않는다.
- Insertion: 삽입+불필요한 변형 최소화 목적만 명시 승인 기록. 깊이 비율×위치/각도×변형 sigmoid와3mm/5°/10% 등의 수치는 R A5.3에서 초안이다.
- `u*=argmax_u E[f_task(θ,u)|C조건 정보]`. 평균 물성 한 점 대입이나 미측정 참물성 입력으로 바꾸지 않는다.
- `N(D+2)`는 `calc_second_order=False` 조건의 원문 예산. D6이면1024/task, 합계3072. 4572는 계획된 총예산의 조건부 재계산이지 시행 횟수·고정 상한·충분성 증명이 아니다. 최신 개발 기록에 구조화 A/B/교환행 인덱스와 유효 J가 갖춰진 공동 데이터셋은 확인하지 못했다.

## D. 승인·미승인·조건부 결정 표

등급은 요청한 **명시 승인 / 조건부 승인 / 미승인 초안 / 개발용 기본값 / 근거 불충분**을 사용한다. ‘명시 승인’도 아래 출처가 전하는 사용자 결정 기록에 근거하며 실물 검증 완료를 뜻하지 않는다. 과거 승인 항목에는 현재 적용 여부를 따로 적었다.

| 항목 | 분류 | 값·범위/적용 범위 | 승인 근거·한계 |
|---|---|---|---|
| 목적·H1/H2/H3와 C0/C1/C2 | 명시 승인 | task-aware top1, 0/3/1정보, 동일모델·행동·예산 | R A1/B1, D Comparison conditions; 가설 입증은 아님 |
| Lift/Push/Insertion·Drag 대체 | 명시 승인 | 최신 Task 명칭 | R A4.1/B1#9, AGENTS; 옛 Drag 자료는 역사 |
| m/k_eff/μ_table 중심 3물성 | 조건부 승인 | 추정 가능성·힘 환산·분해능 확인 전제 | R A3.1, B1#1–4/#7 |
| c·μ_grip 후보 제외, 복원 관찰 삭제 | 명시 승인 | 후보/예측 입력에서 제외, 물리 고정조건 유지 | R A3.3/B1#6/#8; 감쇠/마찰 물리 효과 삭제 아님 |
| 질량·μ_table 범위와 분포 | 근거 불충분 | 사용자 결정 대기, 현재 수치 미정 | R A3.2/B1#4. 구 μ=.1–1 승계 금지 |
| k_eff 범위·분포 | 미승인 초안 | .1–2N/mm, 로그 균등 | R A3.2/B1#4. 문헌 값은 해당 분포 승인 근거 아님 |
| 과거 E/c/μ_grip/μ_table 분포 | 명시 승인(역사) | E5–1000kPa/c.001–1s 로그균등, μ_grip.1–1.5/μ_table.1–1 균등 | H 부록1 A3(725–753행) 사용자 “좋아, 진행해줘” 기록. R에서 대체/재결정 대기된 현재 분포가 아님 |
| Lift 높이/유지·기존 상승 속도 | 명시 승인(원문 목표); 개발 적용 별도 | 50mm/4s/20mm/s | R A4.1. T/Lift PLAN은 이를 개발 검증 조건으로만 재사용한다고 제한; 최종 관측 허용오차 미정 |
| Push 목표·도구·관측 시점 | 명시 승인(원문 목표); 개발 적용 별도 | 물체70mm/닫힌 외측/실제 해제+.3s | R A4.1/A5.2. 개발 사용자 지시는 목표·관측의 연구 최종 확정으로 확대하지 않도록 제한 |
| Insertion 깊이·속도 목표 | 명시 승인 | 15mm, 삽입/전체 간격 닫힘 각10mm/s | R A4.1/B7.1에서 사용자 수정 명시; 위치 서보 동작이 effort 제어라는 뜻 아님 |
| Lift 과거 폭·높이·닫힘 범위 | 명시 승인(이전 버전) | .8–1W0/.3–.7H0/4–10mm/s | H A4, R A4.2 말미. 새 effort/가속도 묶음과 혼합 승인 금지 |
| Lift 새 effort·높이·가속도 묶음 | 미승인 초안 | .5–3명령/.3–.7H0/.05–.20m/s² | R A4.2/B1#10. N 단위 힘 확정 아님; N 캐시에는 compression 표기가 따로 있음 |
| Push 이전 거리·속도·높이 | 명시 승인(이전 버전) | 명령50–90mm/10–50mm/s/.2–.6H0 | H A4. 물체 목표70mm와 명령 거리의 차이 유지 |
| Push 속도·높이·lateral offset 묶음 | 미승인 초안 | 10–50mm/s/.2–.6H0/±.15W0 | R A4.2/B1#11. 새 묶음·행동분포 승인 미확인 |
| Insertion effort 방향 | 명시 승인 기록(2026-10-07 문서) | 압축률 대신 effort 방향 | R A4.2/B1#12/B7.1. 후속 pre-compression 개발 승인과 충돌, E.1 참조 |
| Insertion effort 수치·의미 | 미승인 초안 | .5–3명령 | R A4.2. 실제 N·힘 제한·목표 힘/제어 의미 미확인 |
| Insertion 높이 | 조건부 승인 | .70–.85H0 잠정 유지 | R A4.2/B1#13. 간섭 검증 조건; .95는 연구 범위 갱신 승인 아님 |
| Insertion 기울기 범위 | 미승인 초안 | ±10°, 목표에서 수직 복귀 경로 | R A4.2/B1#14. 코드 허용±20°는 승인 범위 아님 |
| 후속 pre-compression/height/tilt 입력 | 명시 승인(개발 범위) | 파지·운반·수직 삽입 최소 시스템의 세 독립 입력 | I PLAN 첫 단락, REPORT§1, T10/22. 본평가 변수 정의·수치 범위 일괄 승인은 미확인 |
| 현재 Lift 단일 행동 | 개발용 기본값 | .9W0/.55H0/7mm/s | `config/lift_development.json`, V Lift PLAN. 연구 prior 아님 |
| 현재 Push 단일 행동 | 개발용 기본값 | 명령70mm/20mm/s/.55H0 | `config/push_task_development.json`, V Push PLAN |
| 현재 Insertion 단일 행동 | 개발용 기본값 | 25%/.95H0/5° | `config/grasp_insertion_development.json`; 검사0°/20% 포함. 최종 연구 범위 아님 |
| Insertion 슬롯/fixture | 미승인 초안(연구)・개발용 기본값(실행) | 27mm 후보, 옛42mm 넓은 비교, 새벽길이28mm/받침20mm | R A4.3/B1#15; I§3과 원자료. 개발 사용 승인과 최종 치수 승인 분리 |
| 물성·격자·감쇠·마찰·위치 gain | 개발용 기본값 | 30g, E10kPa, damping.01s, μ.5/.5, 4³격자, gripper kp2000 | scene config와 build_piper_scene. 실물 교정값 아님 |
| pad/slot solref .005s 비교 | 명시 승인 기록(진단 한정) | 별도 generated scene에서만 비교 | I PLAN/REPORT§5; 기본 config에는 진단 override 없음. 영구 채택/실물 대응 승인 아님 |
| Lift 형상식·계수 | 명시 승인(유지) | 10%, .08/.03 및 R_hold×Q_shape | R A5.1. R_hold의 실제 관측 규칙이 완성됐다는 뜻 아님 |
| Push 점수 형태 | 명시 승인 | Q_pos sigmoid/낙하0 | R A5.2. r_pos/s_pos는 근거 불충분(미정) |
| Insertion 점수 목적 | 명시 승인 | 삽입+불필요 변형 최소화 | R A5.3/B1#16 |
| Insertion 점수 수식·계수 | 미승인 초안 | 깊이/정렬/변형 결합,3mm/5° 등 | R A5.3. 개발 leading-depth crossing과 최종 성공 점수는 별개 |
| k probing 세부 묶음 | 미승인 초안 | 2mm/s/10%/2–10%선형 적합 | R A6.3/B1#5. H의 과거 E probing 승인시각2026-09-17 05:35UTC가 새 추정기 일괄 승인은 아님 |
| PiPER mass/최대속도/힘 환산 결과 | 근거 불충분 | 다른 머신 결과 대기 | R A6/B1#1–3/#7, P Missing source materials |
| probing 시간 주 경계 | 명시 승인 기록(사용자 희망 방향) | 첫접촉→추정 결과 사용 가능 | R A6.5/B1#17. C1공유·실패·재시도·시간초과 세부는 근거 불충분 |
| 직접 Sobol+모델 공동 데이터·기대점수 선택 | 명시 승인 | 같은 J의 두 용도, 고정 행동별 미측정 물성 평균 | R A7.1/B1#18; 구체 회귀/탐색 알고리즘은 미정 |
| 기존 계산 시작 예산 | 명시 승인 기록(이전차원) | D7:3456+300+1200=4956 | R A7.3/H A7. 본평가 실제 시행을 뜻하지 않음 |
| D6 조건부 재계산 | 조건부 승인 | N128/행동3개 유지 시3072+300+1200=4572 | R A7.3/B1#19. 조건 확정 전 최종 횟수로 취급 금지 |
| 행동 분포·현실 독립성·실물 반복·통계 | 근거 불충분 | 확정치 없음 | R A3.3/A4.2/A7.2–3/B5.3. 함수 guard나 개발 표본 min/max로 대체 금지 |

## E. 연구계획과 구현의 주요 차이 후보 및 증거 경로

### E.1 충돌 원문·날짜·승인 근거 병렬 대조

| 항목 | 출처 A의 원문·시점 | 출처 B의 원문·시점 | 이번 감사의 판정 |
|---|---|---|---|
| Insertion 첫 행동변수 | R A4.2 211행: “원하는 변형량에 도달하도록 폭을 정하는 과거 Insertion 5–20% 압축률 변수를 현재안으로 쓰지 않는다.” B1#12: “압축률 대신 effort 방향 결정”(10/07) | I PLAN: “Current user instruction is binding: pre-compression command fraction, grasp height ratio, insertion tilt”; REPORT§1: “이번 작업의 사용자 지시를 우선”(10/22). N10/08 발췌: “pre-compression · grasp height · insertion tilt angle” | 개발은 pre-compression으로 승인됐다고 기록됨. **effort와 동일한 구현이 아님**. 연구 변수 원문 업데이트/최종 정의 동결 근거는 별도 필요. 파일의 최신성만으로 R의 연구 승인 장부 전체 폐기하지 않음 |
| Lift 첫 변수 | R A4.2/B1#10 “그리퍼 effort 명령” 새 초안(10/07) | N 편집일10/08 발췌 “gripper compression · grasp height · lift acceleration”; 실행은 final_gap_ratio/closing_speed | 후보 문구와 실행 변수 셋이 서로 다름. 캐시 발췌는 승인서가 아니며 Lift 가속도/effort 구현 완료로 해석 금지 |
| Push 거리 vs offset | H A4 “밀기 명령 거리 5~9cm”(09/20 계열); R A4.2 217행은 거리→offset 대체 “안” | N10/08 발췌 “push의 행동변수인 거리 항목 제거”; `push_task.py`는 거리/속도/높이 입력, lateral offset 없음 | 연구 후보 갱신과 옛 실행기 재사용 차이. 현재 코드 range 에러문자열의 approved가 새 offset 묶음 승인은 아님 |
| 목표치의 승인 범위 | R A4.1의 “확정” Lift50mm/4s, Push70mm/+0.3s | T10/21 후속: “development validation settings”; Push “70mm/.3s are developmental conditions”. V PLAN도 단일 engineering condition | 원문 연구 목표 승인과 후속 개발 사용 제한을 병렬 유지. 후속 구현 권한이 연구 전체 조건 재확정/철회를 뜻하는지 별도 확인 필요 |
| 파지 높이 정의/범위 | R A4.3 “변형 전 물체 밑면에서 손가락 접촉 영역 중심”, .70–.85H0 잠정 | I§4/코드: settled node-bottom+.03×ratio에 **nominal distal pad 기준** 명령; .95H0=28.5mm 대비 진단 실제 force-weighted centroid≈19.86mm | 좌표 원점·대상·명령/실측이 다름. .95 입력을 실제 접촉 중심28.5mm 또는 승인 범위 갱신으로 보고할 수 없음 |
| slot27mm의 의미 | R A4.3/B1#15 “초안 승인 대기”(10/07) | 옛 I REPORT 폭42mm 비교/27mm차단(10/21), 새 I REPORT 벽길이28mm의27mm개발 경로(10/22) | 개발 fixture 변경의 실행 근거는 있지만 연구 최종 fixture 승인 아님. 원본 물리 조건 유효 삽입 성공은 아직 없음 |
| 4물성 분포 vs 3물성 분포 | H A3에 E/c/μ_grip/μ_table “승인된 초기범위”(09/20 계열) | R A3/B7에서 m/k_eff/μ 중심, m/μ 사용자 대기, k 제안(10/07) | R이 대체 관계를 **명시**하므로 구 분포의 현재 승계를 금지. 단순히 날짜가 더 최신이라는 판단과 구별 |
| 총 실행 예산 | H A7 “합계4,956”; R A7.3 “합계4,572” | 같은 R A7.3 “행동개수…샘플링 방식이 바뀌면 다시 계산”, 장면개발은 별도 | 차원7→6의 조건부 산술이며 서로 다른 실제 시행 결과가 아님 |
| 옛 Insertion 물체가 계속 테이블 위였는가 | T10/21 후속 “Object remained on table”라는 종료 설명 | I REPORT§2(10/22): 최대 node-bottom2.643mm, table-contact 없는 표본구간5.58–5.90s,6.16s접촉소멸 | 계속 바닥 지지됐다는 해석은 더 상세한 저장 자료 해석과 충돌. 이번 원시 물리 재계산은 하지 않았으며 두 서술과 근거를 보존 |

외부 URL은 이번 접속하지 않았다. N의 첫 페이지 id `3de54761e06f8029ad8fe2264409b8b3`/편집일09/17과 R §0.2 발표자료 링크 id `3de54761e06f8024a1a3caa4b184f909`는 다르다. 동일 페이지/동일 내용이라고 합치지 않는다. N 두 번째 페이지 id는 `3f254761e06f8007b40ded4a74dceafe`, 저장된 편집일은2026-10-08T08:45:55.619Z다. 일부 발췌만 있어 전체 연구계획 대체를 주장할 수 없다.

### E.2 입력·단위·실제 명령 반영 위치(실행 없는 정적 분석)

코드의 허용 구간은 **개발 guard**이고 연구 분포가 아니다. 아래 줄 번호는 조사 시점 로컬 파일 기준이다.

| Task/입력 | 단위·의미/현재 기본값 | 로드·검사·실제 사용 위치 |
|---|---|---|
| Lift `final_gap_ratio_W0` | 무차원 최종 양쪽 간격 비율 .9. 해당30mm 장면에서27mm 명령 | `minimal_scene/lift_task.py:67–71`읽기,`:29` .8–1 guard,`:97` `ratio*block_depth_m`,`:107` `d.ctrl[grip]=gap/2` |
| Lift `grasp_height_ratio_H0` | H0비율 .55; 명목 table-top 위 패드 중심16.5mm | 같은 파일 `:93–94` table-top+ratio×height→기존 IK. 실제 접촉 centroid를 입력하지 않음 |
| Lift `closing_gap_speed_m_s` | 전체 간격 감소 .007m/s=7mm/s | 같은 파일 `:129–130` 닫힘 시간과 선형 gap. 한 손가락은 gap명령의 절반 |
| Lift `lift_speed_m_s`, `max_lift_command_m` | .02m/s, .05m 수직 손목명령 한계 | 같은 파일 `:95–96`,`:133–140` IK표본과 실행; 목표 node-bottom 도달 시 rise 종료. 별도 상승가속도 입력/effort명령 없음 |
| Push `push_command_distance_m` | .07m 로봇 접촉 후 명령거리, 목표 물체거리와 구별 | `minimal_scene/push_task.py:63–67`읽기,`:29` .05–.09 guard,`:143–145` step입력 |
| Push `push_speed_m_s` | .02m/s, guard .01–.05 | 같은 파일 `:143–145` 거리/속도로 시간 산정;`:115–117` 관절 위치궤적→d.ctrl[:6] |
| Push `contact_height_ratio_H0` | .55H0, guard .2–.6 | 같은 파일 `:84–88` table+height→기존 `push_development.solve_offset` |
| Push `target_translation_m`, `post_release_observation_s` | .07m 목표, 실제 해제+.3s | 같은 파일 `:30–31` 고정 개발 protocol guard,`:136` 목표,`:154–166` 평가. lateral offset 입력 미확인 |
| 최신 Insertion `precompression_fraction` | 무차원 .25=25% **명령**. gap=.03×(1−c)=.0225m | `grasp_insertion_task.py:64–66`읽기,`:89` gap생성,`:141–143` 닫힘; `grasp_insertion_geometry.py:9`공식,`:15–19` 0≤c<1 guard; task`:105` 위치ctrl=gap/2 |
| 최신 `grasp_height_ratio_H0` | .95×30mm=28.5mm nominal pad 기준명령 | task`:135–140`; geometry`:68–75` `bottom+h*.03`. guard0<h≤1은 연구 범위 아님; tabletop .35 하드코딩도 있음 |
| 최신 `insertion_tilt_deg` | 명시 degree, 현재5° | task`:157–163` 실제 joint7축을 world-y양의 부호로 정규화, 측정중심 pivot의 회전; geometry`:26–33` radians변환. abs≤20° guard는 범위 승인 아님 |
| 최신 목표·속도 | 깊이 .015m, 삽입/닫힘 .01m/s | task`:53–60` 고정값검사,`:128`삽입시간,`:141`닫힘시간,`:165–168` actual leading-depth와 하강명령 |
| 구 Insertion | `final_gap_m=.027`, 높이.8H0; fixture42mm | `minimal_scene/insertion_task.py`, `config/insertion_development.json`; 최신 three-action runner와 다른 prototype. 같은 이름의 Task로 버전 혼합 금지 |

**effort와 pre-compression의 차이:** 실제 `piper.xml:263–269`는 position actuator이다. 생성기는 `build_piper_scene.py:77–80`에서 기존 개발용 gripper kp를2000으로 적용한다. 최신 Insertion은 힘 목표를 `d.ctrl`에 주는 것이 아니라 **손가락 위치/간격**을 준다. `actuator_output`/`actuator_force`는 이 위치 서보의 시뮬레이터 출력이며 실물 보정 힘·입력 effort가 아니다. 실제 물체 압축은 `grasp_insertion_observation.py:31–45`의 전체폭/태그된 상부 밴드/접촉 centroid로 별도 계산한다. 명령25%가 실제25% 변형을 강제하거나 보장하지 않는다.

### E.3 물성 config와 모델 연결·고정 조건

| 입력/경로 | 정적 연결 | 대조 시 주의 |
|---|---|---|
| `config/development.json` → `piper_visual_demo.json`/`push_scene_development.json` | `build_piper_scene.py:24–32`: base파일에 scene하위dict update 후 상위 update | 기본E50kPa는 Task scene이10kPa로 덮어씀. base dt1ms도 Task설정의.5/.25ms로 덮어씀 |
| `block_mass_kg`, 치수, `mesh_grid` | 같은 파일 `:54–60` flexcomp mass/spacing/count | 최신 저장 scene_config에서30g/30mm³/4³. 물성분포가 아님 |
| `young_pa`, `poisson_ratio`, `elasticity_damping_s` | 같은 파일 `:64–66` XML young/poisson/damping | E(Pa), damping(s)이며 k_eff(N/mm) 직접 대응/역매핑 없음 |
| `mu_table`, `mu_grip` | 같은 파일 `:50–53`,`:69–75` 각각 table/pad geom friction/priority1 | flex 자체 contact값과 우선순위가 함께 존재. contact별 실제값은 contacts.jsonl과 저장model을 봐야 함 |
| integrator/timestep/contact/반경 | 같은 파일 `:46–63`: discrete, 설정dt, radius.0003m, flex selfcollide none 등 | 고정 개발 설정. “솔버 경고0”만으로 타당성 입증 안 됨 |
| Lift/Push scene 선택 | `lift_task.py:71`, `push_task.py:67`의 task config 상대 scene_config | task/action과 해석된 scene config 사본을 함께 대조 |
| 최신 Insertion scene 선택 | `grasp_insertion_task.py:71–72`: `config/push_scene_development.json` **고정 참조**,30mm제약 | task config에 가짜 material 입력을 넣어도 연결되지 않음 |
| fixture 마찰/입구/벽/받침 | `minimal_scene/insertion_scene.py`; action.fixture 사본 | μ_table과 슬롯 마찰을 자동연동하지 않음. 벽간극·길이·입구높이는 버전차 있음 |
| 진단 pad/slot | `grasp_insertion_task.py:16–29`,`:77–82` | action.fixture.solref가.02여도 명시 진단 override로 실제XML은.005일 수 있음. `scene.xml`, `model.json`, events의 diagnostic 기록을 우선 대조 |

builder는 `block_initial_center_m` 대신 `piper_scene_development_only.block_center_m`을 사용한다. `contact_friction_development_only` 역시 table/pad의 현재 μ키와 같은 적용 경로라고 가정하지 않는다. 입력키 존재만으로 모델에 반영됐다고 판단하면 안 된다. 이번에는 새 모델 컴파일이나 실제값 적용 시험은 금지되어 실행하지 않았고, 위 연결은 코드와 **과거 저장 model.json**에 한정해 확인했다.

### E.4 전체 연구 플로우와의 구현 간격

- 현재 최신 runner는 **단일 개발 조건의 실행·관측·기록**이다. 연구계획의 effort/가속도/Lateral offset 변수와 실제 지원 입력은 다르며, k_eff→재료 역매핑도 미완성이다.
- 현대 summary29개 모두 `research_success` 및 해당 `J_Lift/J_Push/J_Insertion`가 null이다. `completed`는 프로그램/관측 절차 완료이지 연구 성공 라벨이나 유효한 공동 학습 score가 아니다.
- 활성 `minimal_scene` Python/JSON/MD에서 검색한 Sobol/SALib/saltelli/C0/C1/C2/predict/sweep 흔적은 문서/개발 설명 위주였다. 실제 구조화 표본 생성·total-order 계산·예측모델 학습·정보 장벽을 가진 C조건 선택기·독립평가 완료를 뒷받침하는 코드/데이터 묶음은 확인하지 못했다. **프로젝트 외부/미반입 코드의 부재까지 입증한 것은 아니다.**
- Lift 상대미끄럼/패드하강, Push soft-contact관통, Insertion 운반 중 파지상실·입구 요소반전은 기록상 미해결이다. 유효한 task 점수가 없는 상황에서 물성 중요도·성공률·C2효과를 결론 낼 수 없다.
- 기존 fast-preview는 실제 속도명령을5배 바꾸는 별도 개발 동작(`grasp_development.py`, README/진행기록). 기록을 시간축만 압축 재생한 것으로 착각하거나 승인된 비교 데이터에 합치면 안 된다.

## F. 기존 실행 기록의 존재와 검증 가능성

### F.1 집계 정의와 직접 확인한 현대 기록

집계 대상은 `validation/**/action.json`과 **같은 폴더의 summary.json**이 모두 있는 현대 runner 결과다. 사본의 개수나 CSV 행수를 episode수로 세지 않았으며, 동일 action이라도 서로 다른 실행 폴더의 회귀/반복은 별도 시행 기록으로 셌다. `steps>0`을 물리 step이 기록된 조건, `steps=0`을 기하 차단으로 분리했다. 모든 프로그램이 지금도 동일하게 재현된다는 재검증은 하지 않았다.

| Task/버전 | action+summary 폴더 수 | 기록된 step>0 | 상태 | 연구 행동 튜플 고유 수(시간간격·scene·코드진단 제외) |
|---|---:|---:|---|---:|
| Lift 최신 | 8 | 8 | completed8, 모두 engineering target_not_reached | 1 |
| Push 최신 | 6 | 6 | completed6, observation_completed | 1 |
| Insertion 구 prototype | 7 | 6 | physical_stop6, geometry_blocked1 | 1(실제step조건) |
| Insertion 최신 grasp-based | 8 | 8 | physical_stop3/completed1/numerical_invalid4 | 3 |
| 합계 | **29** | **28** | completed15/physical_stop9/numerical_invalid4/geometry_blocked1 | 서로 다른Task 간 단순 합산을 연구 샘플 수로 쓰지 않음 |

원자료 경로:

- Lift: `validation/lift_minimal_20261021T000451/{lift_dt05_a,lift_dt05_b,lift_dt05_c,lift_dt025,lift_final_dt05}/` 5개, 이후 `validation/{push_minimal_20261021T003613,insertion_minimal_20261020T160502,insertion_grasp_20261022T123200}/lift_regression/` 3개.
- Push: `validation/push_minimal_20261021T003613/{push_dt05_a,push_dt05_b,push_dt05_c,push_dt025}/` 4개, 이후 `validation/{insertion_minimal_20261020T160502,insertion_grasp_20261022T123200}/push_regression/` 2개.
- 구 Insertion: `validation/insertion_minimal_20261020T160502/{wide_dt05_a,wide_dt05_b,wide_dt05_c,wide_dt025,wide_dt05_final,wide_dt05_verified,narrow_gate}/`.
- 최신 Insertion: `validation/insertion_grasp_20261022T123200/{transport_a,transport_b,transport_c,diagnostic_full_a,diagnostic_full_b,diagnostic_repeat,diagnostic_dt025,diagnostic_upright}/`.

### F.2 입력의 고유값·최소·최대(위 저장 action/scene config 기준)

집합을 실제 조회했다. 단일값은 min=max이며 연속 범위를 탐색했다는 뜻이 아니다. 서로 다른 열의 고유값을 곱해서 전체 조합을 실행했다고 해석하지 않는다.

| Task/변수 | 실제 고유값 | min–max | 근거/표본 |
|---|---|---|---|
| Lift 최종gap비/높이비/닫힘속도 | .9 / .55 / .007m/s | 각각 동일값 | action8개. 행동튜플(.9,.55,.007) 한 종류 |
| Lift 수직속도/상승한계/목표/관찰 | .02m/s/.05m/.05m/4s | 각각 동일값 | action8개 |
| Lift timestep | .00025,.0005s | .25–.5ms | action8개; 실제 샘플 분포는 연구분포 아님 |
| Push 명령거리/미는속도/높이비 | .07m/.02m/s/.55 | 각각 동일값 | action6개, 행동튜플(.07,.02,.55) 한 종류 |
| Push 목표/해제후관측/timestep | .07m/.3s/{.00025,.0005}s | dt만.25–.5ms | action6개 |
| 구 Insertion gap/높이비 | .027m/.8 | 각각 동일값 | 기록7개, 실제step6개 |
| 구 Insertion 슬롯간극/벽길이 | .027(차단),.042m / .08m |27–42mm/80mm | 실제physics는42mm뿐. .70–.85H0 기하검사는 별도 gate 자료이지 episode 아님 |
| 구 Insertion 목표/삽입속도/닫힘속도 | .015m/.01m/s/.01m/s | 각각 동일값 | action7개 |
| 최신 Insertion precompression | .20,.25 |20–25%명령 | action8개 |
| 최신 Insertion 높이/tilt | .95H0 / 0°,5° | .95–.95 /0–5° | 실제tuple(.20,.95,5),(.25,.95,5),(.25,.95,0)만 확인 |
| 최신 Insertion timestep/상승명령 | {.00025,.0005}s / {.04,.05}m | .25–.5ms /40–50mm | action8개. 초기action·경로·fixture도 함께 바뀐 사례라 단일효과가 아님 |
| 최신 Insertion 슬롯간극/벽길이 | .027m/.028m | 동일값 |8개. mouth 위치[.56,.0014,.385] 또는[.51,.0014,.375]m |
| 최신 Insertion 기본/진단접촉 | override없음3개, pad.005s만1개, pad+slot.005s4개 | 시간상수 기본.02→진단.005s | action 및 scene.xml/model/event 함께 대조 필요 |
| 현대 모든 scene 물성/형상 | 질량.03kg, E10000Pa, damping.01s, μ_grip.5, μ_table.5,30mm³ | 각min=max, 모두29개 scene_config에서 확인 | **m/k_eff/μ 분포 sweep이 아님**, k_eff는 직접입력 없음 |

### F.3 실행 장부·검증·로그의 중복과 당시 결과

| 묶음 | 기존 장부/요약에서 확인한 실행 수 | 확인 경로와 한계 |
|---|---|---|
| Lift 최소 | 총 7 = Lift 5 + 원래 Grasp 1 + 원래 Push 1 | `validation/lift_minimal_20261021T000451/executions.json`, REPORT, `legacy_grasp/`, `legacy_push/`. 총 7을 모두 최신 Lift로 세지 않음 |
| Push 최소 | 총 6 = 새 Push 4 + Lift 1 + 원래 Push 1 | `validation/push_minimal_20261021T003613/executions.json`, REPORT, `legacy_push/` |
| 구 Insertion 최소 | 총 8 = wide 6 + Lift 1 + Push 1, narrow gate는 별도 0 step | `all_executions.json`이 최종 장부. 중간 executions 6개와 더해서 14로 세지 않음 |
| 최신 Insertion | 총 10 = 신규 8 + Lift 1 + Push 1 | `all_executions.json` 10개. executions 6/comparison 2/regression 2 등은 부분/중복 장부이므로 중복 합산 금지 |
| 위 4개 묶음 합계 | **기존 물리 episode 기록 31 = 현대 28 + legacy 3**, 별도 0-step gate 1 | 전체 프로젝트의 평생 실행 수는 아님. 현대 Task 버전과 legacy를 구분 |
| 10/17 물리 진단 | diagnostic 시도 22/완료 21, 기존 회귀 episode 6은 별도 | `validation/physics_20261017T222101/analysis.json.execution_counts`, `runs/*/report.json` 22개, `*_launchers.json`. 진단 종류/중간 실패를 현대 episode에 자동 합산하지 않음 |
| 10/17 파지 원인 | 시도 17/완료 15/미지원 2 | `validation/grasp_cause_20261017T224441/verification.json.counts`, analysis.json, 하위 report.json 17개. NoSlip 2개는 engine 미지원이며 물리적 실패 2개가 아님 |
| CPU/GPU 벤치마크 | 별도 성능 실행 원자료 존재 | `benchmarks/20261017T214053_minimal_gpu_validation/REPORT.md`, analysis.json의 cpu/gpu/comparisons, verification.json. Task 연구 조건과 분모가 달라 현대 Task 수에 합산하지 않음 |

날짜는 폴더명만으로 정하지 않는다. 예를 들어 `insertion_minimal_20261020T160502/REPORT.md`의 제목은 2026-10-21이고, 별도 실행 장부에는 start/end Unix 시간이 있다. PLAN에 쓰인 중간 예산/테스트 수는 최종 all_executions·REPORT·summary와 대조해야 한다. source_v1–v5/working/baseline은 서로 다른 코드 버전 보존물이지 추가 실행 횟수가 아니다.

아래 관측은 **기존 보고서/요약 값**을 인용한 것이다.

- Lift 최종 .5 ms: rise node-bottom 49.977627 mm, 늦은 목표 통과 후 종료 39.213644 mm. summary의 completed와 target_not_reached를 함께 읽으며 유지 성공으로 처리하지 않는다. 출처: Lift REPORT §3와 각 summary.
- Push .5 ms: 물체 x 이동 66.545739 mm/평면 오차 3.469206 mm. 명령 70 mm/손목 70.142489 mm와 다르다. 해제 +.3 s 관측 완료와 연구 성공 null을 구분한다. 출처: Push REPORT와 push_regression/summary.
- 구 Insertion: 42 mm에서 6.16 s 접촉 상실로 준비 중단, 27 mm는 기하 차단. 실제 삽입 검증이 완료된 것이 아니다. 출처: 구 REPORT/summary/gate.
- 최신 원본 접촉 transport_c: 운반 중 양측 접촉 소멸. pad-only 진단의 raw 16.164 mm는 최대 4.110 mm 관통으로 유효 성공을 거부했다. pad+slot 진단의 .5/.25 ms 및 0°는 요소 뒤집힘으로 중단됐다. 출처: 최신 REPORT §§5–6/analysis/summary. timestep 수렴과 실물 일치는 미확인이다.

### F.4 기록 필드와 검증 가능한 범위

- 현대 Lift 8/Push 6/최신 Insertion 8에는 각각 action.json, scene_config.json, model.json, provenance.json, metrics.csv, events.jsonl, contacts.jsonl, trajectory.npz, initial_state.npz, final_state.npz가 존재한다. 구 Insertion의 7개 summary 중 0-step gate에는 trajectory/initial/model이 없고, 물리 실행 6개에는 존재한다. 이것은 파일 존재 확인이며 archive 전체의 수치 무결성을 이번에 재시험한 것은 아니다.
- `episode_log.py:13–37`이 신규 폴더·배타적 쓰기·CSV/JSONL·NPZ 저장을 정의한다. `sim_observation.py`의 metrics는 현재 시점 t의 형상과 직전 step t−dt의 접촉력/actuator를 분리한다. contact frame, μ, solref/solimp와 robot/tool/table/slot 그룹을 참조할 수 있다. 상세 프레임은 기본 10 ms 및 사건 경계에 저장하므로 모든 중간 물리 step의 full raw 저장이라고 주장하지 않는다.
- provenance.json에는 MuJoCo 버전/실행 Python/소스·로봇 해시/설정 해시가 있으며 실행 명령은 장부와 연결한다. source_v*/스냅샷과 해시를 대조하면 현재 코드와 당시 버전의 차이를 후속 정적으로 추적할 수 있다. 이번에는 전체 provenance 검증기를 실행하지 않았다.
- 실제 PiPER 힘·카메라·물성 측정 결과는 별도 머신의 자료가 필요하다. simulator truth를 센서 정확도나 실물 힘으로 승격하지 않는다.

### F.5 미완료·과거 기록과 전체 실행 수의 한계

1. **`output_test/`는 부분 Lift 기록**이다. action/scene/model/provenance, initial_state, metrics/events/contacts는 있으나 summary.json·trajectory.npz·final_state가 없다. metrics는 437행(헤더 제외), 마지막 t=4.340000000000314 s/phase=close다. 실행이 일부 진행됐다는 증거지만 종료·중단 원인·완료 횟수는 미확인이다. 완료 Lift 8회에 합산하지 않는다.
2. `minimal_scene/results/`에는 development_grasp.csv(1,319 데이터행), development_push.csv(609행), development_drag.csv(1,068행), development_grasp_fast_preview.csv(625행), 압축/마찰/슬라이드 CSV·JSON 등이 실제 존재한다. 행수는 시간 표본 수다. 고유 run-ID·종료 summary가 일관되게 남지 않아 같은 경로에 과거 몇 번 실행/덮어쓰기가 있었는지 복구할 수 없다. 이 자료의 존재를 현대 Task 전체 실행 수와 합치지 않는다.
3. 시뮬레이션 원문 §4의 **Grasp 45 완료/Drag 0 완료/파일럿 4개**는 역사 문서의 기록이다. E 10/30/50 kPa × μ_grip .1/.3/.5 × gap .80/.85/.90/.95/1.00 W0의 45격자다. 현재 `minimal_scene/results/minimal_viability/{pilot,full}/metrics.csv`, `config/viability_sweep_development.json`, `episode_record.py`, `integrated_material_check.py`, `minimal_viability.py`, `analyze_viability.py`와 `minimal_scene/reference_results/`는 실제 없다. 따라서 45개의 행별 고유값·최솟값·최댓값·성공률을 로컬 원자료로 재검증할 수 없으며 확정 실행 수에 더하지 않는다.
4. 별도 벤치마크·진단·legacy·불완전 기록까지 포함한 **프로젝트 평생 Task별 전체 실행 횟수는 미확인**이다. 삭제/덮어쓰기/미반입분을 복원할 근거가 없다. 확인 범위 내 고유 결과 폴더 수/완료 장부 수를 명시한 F.1–F.3이 검증 가능한 범위다.
5. 같은 조건의 결정론적 회귀 반복은 통계적 독립 물성 표본이나 전체 조건 sweep이 아니다. 확인된 관측 최소/최대와 연구 샘플링 범위를 바꾸어 보고하지 않는다.

## G. 미확인 사항과 다음 검토 대단원

### G.1 필요한 추가 자료/결정

| 미확인 항목 | 필요한 자료/후속 확인 | 현재 처리 |
|---|---|---|
| 후속 연구 변경과 10/07 원문 간 정식 승인 연결 | 입력 변수/정의/단위/범위/분포/적용 Task/적용 버전이 명시된 사용자 결정 기록, 전체 승인 대화 export | pre-compression 개발 승인은 인용하되 최종 연구 effort 방향 철회까지 추정하지 않음 |
| Notion 원문 전체/발표자료 최신 반영 | 두 페이지의 오프라인 전체 export·변경일·교수님 발표 버전 대조 | 저장된 일부 발췌 외에는 미확인. 이번 네트워크 접속 금지 준수 |
| m/μ/k 분포·행동 분포·독립성 | 사용자의 범위/분포 결정, 가능한 조합 및 정보 장벽 규칙 | 단일 scene 값이나 옛 4물성 분포로 채우지 않음 |
| effort의 실물 명령/실측 의미 | 노트북 SDK/driver/firmware 버전, 데이터 경로·단위·힘 교정·분해능 원자료 | simulation position 출력을 보정 실물 힘으로 간주하지 않음 |
| k_eff–MuJoCo E 대응 | 정의된 압축 조건의 force–displacement 원자료, 가상 압축/역매핑 기준 및 검증 | Pa↔N/mm 직접 대입 금지 |
| 실물 질량/속도/마찰 자료 | 별도 PiPER 머신의 결과·프로토콜·시료 목록/배치·센서 자료 | 문헌 MAE/다른 조건 예시를 PiPER 성능으로 승격하지 않음 |
| 최종 fixture/삽입 행동 범위 | 실제 손가락 치수/공차/슬롯 재질/벽·받침 도면과 승인 근거 | 27 mm/28 mm 벽/.95H0/25%는 개발 후보로 유지 |
| Task 평가와 수치 실패 처리 | R_hold·폭 방향/필터·높이 허용오차·r_pos/s_pos·Insertion 식·수치 invalid 처리의 명시 규칙 | 현재 null 점수나 raw 깊이를 연구 성공으로 채우지 않음 |
| 전체 누락 실행 | 과거 checkpoint ZIP/viability 45행/개별 run state·manifest·불완전 output_test의 종료 로그 | 없는데 있다고 기록하거나 이번에 재생성하지 않음 |
| 예측기·선택기·Sobol 완성 상태 | 별도 코드/데이터가 있다면 경로·commit·A/B/교환행 식별자·J 버전·학습 split·모델 artifact | 검색 미확인을 프로젝트 외부 부재로 확대하지 않음 |
| 통계/평가 예산 | 실제 반복 수·C조건별 배분·비열등성 한계·실패/재시도·동결 버전 | 4,572를 최종 확정값/실행 완료로 취급하지 않음 |

### G.2 다음 검토 대단원(제안, 이번에는 실행하지 않음)

1. **단계 B: 연구변수·승인 버전 정합성.** effort 명령/간격 명령/실제 변형을 분리하고 Lift/Push/Insertion 각 변수 셋의 유지·변경·폐기 근거를 승인 기록과 대조한다. 새로운 범위나 점수를 임의로 정하지 않는다.
2. **단계 C: config→코드→생성 XML→실행 원자료 출처 대조.** 스냅샷 해시와 실제 적용 설정, 고정 조건·관측 좌표·기록 시각을 후속 정적으로 검사한다. 실행을 요하는 물리적 검증은 별도 승인 범위로 남긴다.
3. **단계 D: 유효 J와 구조화 데이터 수집의 준비도.** 미해결 물리 문제·실패 처리·점수/분포 동결 후 Sobol 행 구조·모델·C정보 장벽의 요건을 검토한다. 현재 개발 반복을 최종 학습/독립 평가 자료로 자동 전용하지 않는다.

이번 단계 A는 출처·승인 근거·구현 대조 경로·검증 가능한 기존 기록을 식별한 감사다. 연구 방법론이나 승인 상태를 새로 결정하지 않았고, 개발·물리 실험·테스트·외부 조회는 수행하지 않았다.
