# POSTECH 종합설계 — 새 ChatGPT용 통합 인수인계

## 2026-12-18 Insertion 0.98W 최종 수집 및 Hurdle

0.98W Insertion Saltelli 1,024행을 별도로 종료했다. 유효 J 896행, 원본 null 128행이다. 직접 Sobol C2는 mass_kg, Hurdle B 상태는 complete이다. [통합 보고서](../analysis/insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md)


최종 Insertion 유효 896행(0점 868, 부분 6, 1점 22), 원본 null 128행. C2 질량의 ST 1.05333, 물성 1·2위 차이 95% 구간 [−0.04166, 2.98220]. Hurdle B 보류 R² 0.85564, MAE 0.01120, RMSE 0.05820이며 양수 보류행은 5개·순위 비동률 쌍은 6개다. 2026-12-18 18:20 KST에 자동 분석과 선택기가 완료됐다. C0/C1/C2 대표 예측 기대 J는 0.61394/0.94992/0.83859다. 독립 실물·연속 행동 물리 평가는 미실행이다.

## 2026-12-17 Insertion 0.98W 신규 수집 시작

**[최신 인계]** 2026-12-17 사용자가 Insertion을 재개했다. 0.98W 파일럿 3회 검증 후 별도 정식 1,024행을 시작했다. 기존 0.95W collection, Lift/Push 결과 및 모델은 보존한다. 2026-12-18 04:00 KST에 사용자 타이머에서 실제 5시간 한도를 확인하고 이어서 수행한다. [야간 진행 상태](../overnight/insertion_20261217/INSERTION_OVERNIGHT_PROGRESS.md) · [파일럿 검증](../validation/insertion_slot098_pilot_20261217/verified_pilot.json) · [신규 수집 상태](../data_collection/insertion_saltelli_slot098_20261217/progress.json)

> **최신 사용자 결정은 [RESEARCH_DECISIONS.md](RESEARCH_DECISIONS.md), 데스크톱 구현은 [SIMULATION_TECHNICAL_STATUS.md](SIMULATION_TECHNICAL_STATUS.md)의 2026-12-06 절을 확인합니다.** 신규 Push 속도 범위는 0.05–2.00 m/s이고 파일럿·수집은 각각 승인 대기입니다. 아래 본문은 11월 9일 이전 인계 기록입니다.

정리일: **2026-11-09** (문서 갱신; 최신 실행 기록은2026-11-08). 프로젝트: `/home/rllab/selective_probing_minimal_sim/`, Ubuntu 시뮬레이션 데스크톱 `rllab-pc`.

## 2026-11-09 다음 Codex 세션 시작점 — 최신 승인/대기 우선

**이번 작업은 MD 갱신만 수행했다.** 코드·설정·데이터 수정, 실험·테스트·수집 실행은 없다. 현재 코드 hash는11-08 IK 안정화 verification 기록과 일치하고, 확인 시 수집/Task Python 프로세스는 없었다. 아래 과거 ‘최신’ 표기는 해당 날짜의 역사이므로 이 절보다 우선하지 않는다.

| 구분 | 반드시 인계할 상태 |
|---|---|
| **사용자 승인·구현 대기** | Lift 파지 높이 **0.40–0.80H**, Push 접촉 높이 **0.40–0.80H**. 코드는 아직 각각0.30–0.70H/0.20–0.80H다. |
| **변경 방향 승인·정의/구현 대기** | Insertion 좌우 끝 깊이를 각각 구해 **덜 삽입된 쪽**으로 평가할 계획. 끝의 정점·좌표계·삽입축과 예외 처리는 미정이다. 현재 코드는 단일 leading depth이며 새 평가를 구현하지 않았다. |
| **사용자 승인·구현·과거 검증 완료** | 초기 arm/ctrl=zero, qvel=0. Insertion **파지 후 상대 상승60mm·슬롯0.95W(42.75mm)** 유지. 물성/나머지 행동/정보 제한/예산 등 기존 승인 유지. |
| **미해결·확인 필요** | P05가 파지력 부족 때문에 실패했는지 저장 기록으로 인과 확인 필요. summary가 확정하는 것은 상승 중 접촉 상실과 물리 실패 J=0이며 직접 원인은 미확정. |
| **미실행·보류** | 새 높이 범위·새 평가의 구현/검증, 새 설계와 기존3072입력 정합성, 본수집·MLP·Sobol. 기존 준비collection은 이전 범위로 만들어져 새 승인 반영 완료가 아니다. |

### 최신 검증 위치와 결과

기준 루트는 `validation/ik_stabilization_20261108T223757/`이며 `final_results.json`/`verification.json`과 **각 실행의 source_frozen·config/action·summary·trajectory**를 우선한다. 총23회 원인별 재검증의 기록을 보존했고, 조건별 최신10개는 유효J8(0점2)·IK0·numerical_invalid0·안전 불가2였다. 과거 회귀47개 통과를 이번 세션에서 새로 실행한 것으로 쓰지 않는다.

| 조건 | 저장 종료 상태 | J | 검증 루트 아래 경로 | 해석 |
|---|---|---:|---|---|
| REP_LIFT | completed | 1.000000000 | `round5_lift/REP_LIFT` | 평가 완료 |
| REP_PUSH | completed | 0.610543187 | `round1/REP_PUSH` | 평가 완료 |
| REP_I60 | completed | 1.000000000 | `round5_insertion/REP_I60` | 기존 깊이 정의로 평가; 직립 삽입 성공 보증 아님 |
| I60_P01 | physical_stop | null | `round2/I60_P01` | 기존 0.30H; 추종 오차로 작업대 접촉, 새 승인 범위 밖 |
| I60_P02 | completed | 1.000000000 | `round3/I60_P02` | 0.70H; 새 Lift 상한0.80H 검증은 아님 |
| I60_P03 | geometry_blocked | null | `round1/I60_P03` | 기존 0.20H; 고정 orientation/형상 간섭, 새 승인 범위 밖 |
| I60_P04 | completed | 0.382693943 | `round1/I60_P04` | 평가 완료 |
| I60_P05 | completed_physical_failure | 0.000000000 | `round4/I60_P05` | 상승 중 양측 접촉 상실; 파지력 부족 인과 확인 필요 |
| I60_P06 | completed | 1.000000000 | `round4/I60_P06` | 기존 깊이 정의로 평가; 회전/관통 검토 필요 |
| I60_P07 | completed_physical_failure | 0.000000000 | `round4/I60_P07` | 상승 중 양측 접촉 상실 후 유효 물리 실패 평가 |

대표 Insertion과 P06은 기존 평가 J=1이지만 최종 물체 회전은 약29°이고 최대 관통은 .779/2.008mm다. **새 좌우 끝 평가를 통과했거나 직립 삽입 성공으로 검증됐다는 의미가 아니다.** P01(.30H)/P03(.20H)은 새 승인 범위 밖의 역사 조건이다. 사용자 결정대로 P01 제어/P03 orientation을 유지했고, 새 범위에서 안전 문제가 해결됐는지는 미검증이다.

P05 기록: 200g/.4N/mm/μ=1, 파지명령.3N/.50H/−10°; 정착 측정 합.287645N, force_settled=true. 상승 중 양측 접촉 상실 후 fully_out=true, 실제 해제+.3초 평가로 J=0. **파지력 부족 확정과 구분**하고, 다음 조사에서 접촉력·마찰·중량 지지·상대 미끄러짐·추종을 시간상 비교한다. 자세한 근거와 코드 위치는 기술 현황의2026-11-09 절을 따른다.

준비용 collection `data_collection/saltelli_ik_recovery_prepared_not_ready_20261108T223757_v3/`는 ready=false·실행0이고 기존 v2/v3 결과를 승계하지 않았다. 원래3072개 표본은 이전 높이 범위이므로 새 범위에 맞는 데이터로 재해석·재매핑하거나 오류 행을 삭제/J=0으로 대체하지 않는다. 차기 코드 작업에서 범위·평가 정의·검증/정규화·구조화 표본·collection/fingerprint 버전의 정합성을 먼저 결정한다. 이번 문서 지시는 코드 변경/표본 재생성/본수집 승인이 아니다.

### P01–P07 기록 재생 (새 물리 실행 아님)

```bash
cd /home/rllab/selective_probing_minimal_sim
RUN=validation/ik_stabilization_20261108T223757
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py \
  "$RUN/round2/I60_P01" "$RUN/round3/I60_P02" \
  "$RUN/round1/I60_P03" "$RUN/round1/I60_P04" \
  "$RUN/round4/I60_P05" "$RUN/round4/I60_P06" "$RUN/round4/I60_P07"
```

각 창을 닫으면 다음 기록으로 넘어간다. 안전 중단 기록을 정상 동작 영상으로 표시하지 않는다. 아래 기존 문서 본문과 날짜별 이력은 삭제하지 않고 보존한다.

---

※ **2026-11-08 당시 최신: IK·경로 안정화** — `validation/ik_stabilization_20261108T223757/`의 final_results.json/verification.json과 기술 현황 맨 위 절을 먼저 읽는다. 총23회 원인별 재검증을 보존했다. 최신10조건에서 IK0/수치오류0, 유효J8, 안전 불가2(P01 추종·P03 형상)다. 대표 Lift1/Push.610543/Insertion1; P02=1,P04=.382694,P05/P07=정상 물리 실패0,P06=1. 대표/P06 Insertion은 최종 회전 약29°와 관통 .779/2.008mm가 남으므로 J=1을 정상적인 직립 삽입으로 간주하지 않는다. 초기 zero·파지 후60mm·slot=.95W·관절 제한·점수·물성/행동 범위 유지. 환경 작업면은 Lift40mm/Insertion80mm 높이는 경로 엔지니어링 변경을 적용했다. 사용자 결정으로 P01 기존 제어/P03 고정 orientation 유지, EE 피드백/회전 우회는 하지 않았다. 새 source/config/원본3072표본의 준비용 collection은 생성하되 실행0·not_ready다. **본수집·학습·Sobol 미실행.** source snapshot이 다른 과거 검증을 새 코드 실행인 것처럼 승계하지 않는다.

※ **추가 최신 결과: Insertion 상대 상승60mm 검증** — 설정 `.04→.06m`, zero/slot=.95W/점수·물성·IK 유지. `validation/insertion_lift60_20261108T221351/`에 대표1+극단7=8회 원자료를 보존했다. 대표는 Transport 최소 여유18.158mm·벽 접촉0·최대 물체 회전6.184°(수행구간)로 개선됐지만 이후 Align 계획 IK로 J=null. 극단7개 중 P02 Lift J=1, P04 Push J=.383083873; 나머지는 접근/기울임 IK 또는 작업대 접촉 안전중단이다. 전체 IK5/안전중단1/유효J2/numerical_invalid0. **본수집 준비 미완료·3,072회 미실행.** 상세는 기술 현황 맨 위 절과 새 run manifest/audits/summary를 따른다. 아래 대표 J=1 Insertion은 과거40mm 실행이다.

※ **최신 업데이트 — 2026-11-08 Task 복구**

**[사용자 승인]** 초기 arm=[0,0,0,0,0,0] 유지, 필요한 최소 IK/경로 복구, Insertion gap=.95W(42.75mm). **이번 지시는 3,072회 수집을 금지**한다.

**[실제 검증 완료]** 대표 Lift J=1 (`validation/task_recovery_20261108/lift`), Push J=.606440875 (`.../push_workspace/push`), Insertion J=1 (`.../refined/insertion`)이 IK/수치 오류 없이 평가 완료됐다. 복구 전 zero_home 대표3개 실패와 이번 정상 평가를 구분한다. 7회 Task 시도의 실패·성공 기록과 각각 다른 source_frozen/fingerprint를 모두 보존했다. 회귀 테스트47개 통과. 원자료4930개 파일 메타데이터 보존 확인.

**[미해결]** Insertion은 평가 leading depth16.794mm지만 물체가 약90.45° 회전했고 최대 관통 .823mm다. J=1을 곧은 정상 삽입으로 해석하지 않는다. Push는 +x66.469mm 이동·목표오차4.514mm, 실제 release+.3s 평가. 전체 행동/물성 범위와 실물 타당성은 미검증이다. collector.prepare는 원본 base_config를 복사하므로 새 output만 만들어도 새 자세/배치가 반영되지 않는다. **본수집은 시작하지 않았다.**

변경 원인·코드·재생 명령과 실제 결과는 [SIMULATION_TECHNICAL_STATUS.md](SIMULATION_TECHNICAL_STATUS.md)의 맨 위 복구 절을 먼저 읽는다. 아래 과거 정리 절의 “새 실험 없음/대표 모두 실패/slot=.9W” 상태는 복구 전 기록이다. 최신 사용자 지시가 항상 우선한다.

상태 표기: **[사용자 승인] [코드 구현 완료] [실제 검증 완료] [검증 실패] [미실행] [추정/가설] [미확인]**. 단계가 구현됐어도 성공 검증/데이터 채택을 뜻하지 않는다.

## 1. 연구 개요

**[사용자 승인]** 연구명: **Task-aware Selective Probing for Deformable Object Manipulation**.

로봇이 모든 물성을 측정하는 대신 Task별 중요한 물성 하나만 probing하여, 비슷한 조작 성능을 더 적은 probing 비용으로 얻을 수 있는지 연구한다.

- H1: 물성의 중요도는 Task에 따라 다르다. 시뮬레이션의 실제 J에 대한 직접 Sobol total-order로 판단한다.
- H2: top-1 물성만 측정하는 C2가 무측정 C0보다 낫다.
- H3: C2가 전부 측정하는 C1에 가까운 성능으로 probing 시간을 줄인다.
- **[미검증]** 위 가설은 아직 입증되지 않았다. 신경망/행동 최적화/조건별 평가도 실행되지 않았다. RL/ACT/VLA나 일반 world model 연구로 바꾸지 않는다.
- Task는 **Lift / Push / Insertion**. Grasp/Drag는 과거 개발 이력이다. Lift는 파지·중력·형상 유지, Push는 테이블 접촉 이동, Insertion은 좁은 슬롯 삽입·변형의 상이한 물성 의존성을 평가한다.

## 2. 승인된 연구설계

### 2.1 물성·행동·점수

**[사용자 승인, 현재 research_spec.py와 일치]** 독립 균등분포:

| 물성 | 범위 | 주의 |
|---|---|---|
| m |10–200g = .010–.200kg|입력/기록 단위 구분|
| k_eff |.4–1.0N/mm|MuJoCo Young(Pa)와 별개|
| μ_table,eff |.1–1.0|테이블 유효 마찰|

μ_grip=.5, damping은 통제 물리값이지 probing/선택 입력이 아니다. 과거 .01–1 또는 .1–2 log-uniform은 현행 범위가 아니다.

**아래 행동표는 기존 구현·과거 검증에 사용한 범위다. 최신 Lift/Push 승인 범위는 위2026-11-09 절이며 구현 대기다.**

| Task | 기존 구현·과거 검증 행동 3개 | 고정 목표 |
|---|---|---|
| Lift |파지력 .3–2N; 높이 .30–.70H; 가속도 .05–.20m/s²|물체 바닥50mm, 최초 도달 후4s|
| Push |속도 .01–.05m/s; 높이 .20–.80H; offset ±.15W|물체 중심 +x70mm|
| Insertion |파지력 .3–3N; 높이 **.50–.90H**; 기울기 ±10°|삽입 깊이15mm, gap=.95W, 삽입/닫힘10mm/s|

파지력 행동은 **양쪽 손가락 접촉 정상력의 합[N]**이다. MuJoCo position actuator 출력이나 실물 effort를 이 물리량으로 대체하지 않는다. 가상 압축 강성은 **양면 정상력의 평균, 즉 한 면 압축력**으로 추정한다.

```text
ε = max_t max(0, (W0−W(t))/W0), δ = max(0, ε−.10)
Q_shape = (1+exp(−.08/.03)) / (1+exp((δ−.08)/.03))
J_Lift = R_hold × Q_shape
J_Push = (1+exp(−.005/.002)) / (1+exp((d−.005)/.002))
J_Insertion = clip(depth/.015,0,1) × Q_shape
```

**이 depth는 현재 코드의 단일 leading depth다. 새 좌우 끝 평가 정의는 아직 검토·구현 대기이며 위 식/과거 J에 소급 반영하지 않았다.**

d/depth는 m. Push 낙하·Insertion fully-out은0. Push/Insertion 평가 시점은 **실제 접촉 해제 후 .3s**이며 단순 명령 종료가 아니다. Lift 목표 미도달은 hold=0. **[사용자 승인] Lift의 미세 slip·근소 높이 미달 추가 개선은 중지**했고 점수·허용오차를 느슨하게 바꾸지 않는다.

정상 물리 실패도 실제 평가가 완료됐으면 원래 J(0 포함)가 유효하다. IK/실행 오류, numerical_invalid, calibration_failed는 **J=null**이다. 불완전 평가·위험 충돌을 0점 성공 데이터로 바꾸지 않는다. J 유효성은 물리 보정·최종 데이터 채택과 다르다.

### 2.2 정보 장벽·MLP·최적화

**[사용자 승인, 전체 구현/실행 미완료]**

| 조건 | 측정 정보 | 행동 선택 |
|---|---|---|
| C0 |없음|미측정 세 물성을 평균한 1,000개 조합의 기대 예측점수|
| C1 |3개 전부 실제 추정|추정된 1개 조합; oracle 참값 아님|
| C2 |Task별 Sobol 물성 top-1만 추정|미측정 두 물성을 평균하는100개 조합|

같은 Task별 Mini-batch MLP 점수 예측기·행동 영역·검색 예산을 사용한다. C2 top-1은 전체6입력이 아닌 **물성3개 중** 선택한다. 미측정 simulator truth를 행동 선택에 유출하지 않는다. C0/C2 조합은 Saltelli 학습 표본과 별개다.

Multi-start Gradient Ascent의 기존 승인: [0,1] 정규화, 시작점8개, Adam lr=.03, 시작점당 최대50회. 현재 `minimal_scene/` 상위 코드에 해당 학습·최적화 전체 파이프라인은 확인되지 않았다. MLP 구조/학습 세부와 평가 실행표는 별도 구현·승인 자료 확인이 필요하다.

### 2.3 데이터·평가 예산

**[사용자 승인]** N=128,D=6,calc_second_order=False. A/AB_0…AB_5/B 순서의8행 block, Task별1,024행, 3Task 총3,072행. **같은 실제 J 데이터**를 직접 Sobol과 모델 학습에 공동 사용한다.

| 용도 | 계획 | 현재 상태 |
|---|---:|---|
|학습·직접 Sobol 공동 데이터|3,072|입력 존재, 수집 미완료|
|개발 검증|441|미실행|
|독립 평가|882|미실행|
|초기 합계|**4,395**|계획 예산이며 완료 횟수 아님|

독립 평가는 Task별98 공통 시나리오 × C0/C1/C2 ×3Task라는 기존 기준을 유지한다. 학습용·개발용·독립 평가를 혼합하지 않는다. 오류 행 삭제나 J=0 대체 후 정상적인 직접 Sobol을 계산하면 안 된다.

실물 m/k/μ 추정과 분해능은 별도 검증 사항이다. T_probe는 첫 접촉부터 추정 가능 시점까지라는 사용자 기준을 유지하되 겹치는 probing/재시도 시간 합산은 임의로 정하지 않는다. 실제 PiPER/CAN/ROS2와 실물 질량 실험은 **다른 노트북**에서 수행한다. 이 데스크톱에 해당 환경을 설치/복구하지 않는다.

## 3. MuJoCo 구현 구조

### 3.1 모델·물성·접촉

- **[코드 구현 완료]** Menagerie `robot_models/mujoco_menagerie/agilex_piper/{piper.xml,assets/}`. 모델/base/actuator를 최근 초기 배치 작업에서 바꾸지 않았다. 현재 Git HEAD `4d038b3feae26ec82b46a4d586379114012a8ac7`, 이번 읽기 status는 clean. 프로젝트 루트 자체는 Git이 아니다.
- **[코드 구현 완료]** `build_piper_scene.py`: PiPER MJCF에 table과 3D flexcomp grid를 추가한다. 현재 주 profile squishy=45³mm, grid4³(64정점), radius=.3mm, Poisson=.2,damping=.01s. doll/wood profile이 있어도 같은 검증 수준으로 취급하지 않는다.
- mass는 kg로 flexcomp.mass에 넣는다. `research_spec.mass_matches`의 공통 기준은 `abs(actual−requested) <= 1e−12+1e−8*abs(requested)`이며 요청/XML/compiled flex 질량을 구분해 기록한다. .9g XML 반올림만 허용하고 의미 있는 적용/단위 오류는 거부한다.
- `material_calibration.py`: gravity-free 판 압축, 실제 재료 정점 폭 감소와 양면 평균 정상력으로 N/mm 기울기를 fit한다. 실제 압축률2–10%, 양측 접촉, 최소8표본; 목표 상대오차 **<5%**, 최대3 trial. 초기 E는 단면/길이 근사이며 실제 fit 후 E를 갱신한다. 실물 재료 보정은 아니다.
- current research contact override는 table/pads/slot 및 보정판 solref=.004/1. flex 자체 contact의 .01/1과 혼동하지 않는다. priority 때문에 실제 선택되는 rigid contact 설정이 중요하다. μ_grip=.5 유지.
- dt는 collector에서 L/P=.0005s,I=.00025s. 기본 research config의 공용 dt=.0005를 Insertion의 모든 기록에 적용된 값으로 읽지 않는다.

### 3.2 초기화·배치·IK

**[사용자 승인·실제 검증 완료]** zero arm=[0,0,0,0,0,0], arm ctrl 동일, qvel=0, 기존 finger qpos=[.035,−.035]m. `validation/piper_initial_pose_selected.json`의 실제 arm 값과 일치한다. capture 당시 승인 flag=false보다 이후 사용자 명시 승인이 우선하며 원본 파일은 바꾸지 않았다.

- 원래 기본 Viewer는 `scene.xml`을 keyframe 없이 읽어 qpos0로 시작한다. 예전 Task의 `[0,1.57,−1.3485,0,0,0]`은 **home/development_open keyframe**이지 사용자 기본 자세가 아니다.
- 현재 `config/research_b3_b5.json`의 initial_pose가 `scene_settings → initial_arm_qpos → build_scene → research_initial`로 전달되고 runner가 그 key를 선택한다. **initial_pose가 없는 과거 config는 여전히 legacy key로 fallback**한다. 과거 config를 그대로 새 초기조건 검증에 사용하지 않는다.
- `initial_layout.home_state`도 같은 승인 qpos로 FK를 계산한다. Lift는 open distal pad 파지영역, Push는 전면5mm 앞, Insertion은 기존 수직 orientation 기준 접촉영역에 맞추고 table/slot을 함께 평행이동한다. fixed reference height L/P=.55,I=.8은 환경 위치 기준이며 행동 height 범위가 아니다.
- `solve_vertical_pose`/`solve_offset`: 위치[m]+회전 cross-error를 쌓은6D DLS, 정규화1e−5, 갱신±.1rad, 각각60/80회, norm<1e−5 및 관절 clipping.
- `solve_pose`:400회, 위치<2e−5m/회전<1e−5rad, 정규화1e−6, 갱신±.08rad, 관절 제한. 최근 배치 작업은 이 수치·orientation을 바꾸지 않았다.
- Lift 상승101점을 **같은 q_cmd seed**로 미리 계산하며 첫 offset=0도 IK를 다시 계산한다. 목표 위치는 실제 EE지만 orientation은 Rgrasp다. 공통 pose_segment는 이전 경로점 해를 다음 seed로 사용한다.
- **[한계]** keyframe를 원하는 모습으로 정했다고 수렴이 좋아지는 것은 아니다. zero 초기 σ_min≈7.83e−10, 조건수≈2.24e9, joint2/3은 제한 경계다.

### 3.3 저장·오류·수집

각 episode는 새 디렉터리에 config/action/calibration/provenance/scene.xml, CSV·contacts/events JSONL, trajectory.npz, summary 및 integration state를 저장한다. `state time t`와 적용 힘 `t−dt`를 구분한다. 기록된 qpos/ctrl/EE/정점/상대 위치/접촉 정상력을 분석하며 actuator 출력은 접촉력으로 대체하지 않는다.

`collect_preliminary.py`는 정상 기록된 IK·보정·수치·예상 가능한 초기화 오류를 J=null로 종료하고 다음 행으로 간다. 미완성 출력·unexpected programming error·입력 불일치·저장 장애는 전체 중단한다. 완료 행은 재실행하지 않는다. flock,10GiB 디스크 여유, source/config fingerprint, frozen ID/값/행순서/A-B 교환 구조 검사를 유지한다.

**[중요한 구현 공백]** `prepare()`는 원본 collection의 base_config.json을 그대로 복사한다. 원본/v3 base에는 initial_pose/initial_layout이 없고 현재 research config에만 있다. **새 output 경로만 지정해서는 zero 초기조건이 적용되지 않는다.** 새 수집 전 승인된 초기조건을 frozen base에 명시하고 manifest와 일치시키는 준비가 별도로 필요하다. 이번에는 코드를 고치거나 collection을 만들지 않았다.

## 4. 최신 구현 현황

**[최신 실제 실행]** `validation/zero_home_validation_20261104/`의 대표3회. `verification.json`과 각 Task의 scene/summary/trajectory/traceback을 이번에 직접 확인했다.

|Task|실제 실행 범위·오류|EE 최대 이동|물체 최대 이동|J/판정|
|---|---|---:|---:|---|
|Lift|settle 후 approach 경로 생성 실패; 파지 전|0mm|.621mm|null/검증 실패|
|Push|닫힘·height align 후 lateral_align 경로 실패; 접촉 전|약0mm|.888mm|null/검증 실패|
|Insertion|접근·파지·상승 후 transport 경로 실패|37.789mm|35.974mm|null/검증 실패|

**[실제 검증 완료]** 모든 첫 프레임은 zero arm/일치 ctrl/zero qvel/열린 finger다. 세 정적 초기 관통0, 기록상 warning/inversion/robot-table contact0. **[미검증]** 새 자세에서 유효 Task 평가·극단 표본·학습 데이터·물리 타당성. 경고가 없다는 것만으로 물리가 옳다고 판단하지 않는다. inversion 검사는 상세 기록 시점에 수행되어 표본 간 완전성도 과장하지 않는다.

zero 초기 배치(m):

|Task|물체 중심|작업대 중심|초기 wrist–물체 중심 거리|
|---|---|---|---:|
|Lift|(.174529,.001416,.212120)|(.274529,.000016,.179120)|119.890mm|
|Push|(.218318,.001416,.212120)|(.318318,.000016,.179120)|163.594mm|
|Insertion|(.174986,.001416,.190111)|(.274986,.000016,.157111)|120.765mm|

초기 EE=(.054955516,.001416474,.203410921)m. Insertion mouth=(.214986,.001416,.192111)m. 손목 원점과 finger 접촉면은 다르므로 위 중심 거리를 파지 간격으로 읽지 않는다.

**[이전 조건의 검증]** `home_gripper_front_20261104`: Lift J1,Push8.438e−15,Insertion IK. `home_contact_frames_20261104_r1`: Lift IK,Push8.440e−15,Insertion J.0204527. 이들은 **옛 arm 초기 자세**이며 zero 결과와 섞지 않는다. 이전 Insertion의 양의 J도15mm 성공을 뜻하지 않는다.

## 5. 주요 오류와 해결 이력

### 5.1 첫 상승 IK와 힘 부족 가설

**[실제 확인]** v3 lift_0056–0063은 force_settled=true/양측 접촉 유지 후 **첫 offset0 IK**에서 실패했고 rise 프레임이 없다. 실제–seed 차이는 max joint 약.025–.035°, 위치 오차 약.180–.245mm였다. 정상0047/48/55는 관절 추종 오차가 더 컸어도 상승 경로를 실행했다.

실패 seed q5≈−.0001803 또는−.0038274rad, 조건수≈53,313/2,511; 정상 비교≈362/332/209. **[추정/가설]** 특이점+위치/seed 불일치+고정 orientation+DLS가 결합된 수렴 문제. **[미확인]** 내부 반복의 clipping·최종 위치/회전 잔차, 전역적 도달 불가능성. seed orientation은 이미 Rgrasp에 가까우므로 “초기 회전 오차가 커서”라고 단정하지 않는다.

파지력이 이후 상승을 유지하기에 부족할 가능성은 별개지만, **상승 명령이 나가기 전 실패한 IK의 직접 원인이라고 입증하지 못했다.** 실제 상승 후 접촉 상실 사례와 구분한다. 바꾼 seed/orientation의 독립 첫-IK 진단은 제안됐을 뿐 이번에 실행하지 않았다.

### 5.2 질량 검사와 수집 중단

v2 lift_0008: 요청.119501299886kg, XML .1195013kg, 차이≈1.13967e−10kg가 옛 절대1e−10 검사에 걸렸다. **[코드 수정·경량 검증 완료 이력]** 공통 절대+상대 기준으로 완화하고 원값은 바꾸지 않았다. IK/numerical/calibration 실패는 null, 시스템 실패는 전체 중단이라는 경계와 예상하지 못한 오류 전파를 명확히 했다.

### 5.3 압축 전달·관통

첫 `extreme_pilot_7cases_20261104`는10g/k=.4 보정에서 압축.476mm,관통10.228mm,fit0으로 실패해 Task0회였다. 보정판 solref .02→.004 승인 단일 trial에서 압축4.733mm,관통1.666mm,fit234,측정 k=.928662가 됐다. 이것은 **E=25000Pa에서의 비교이며 목표.4 보정 성공이 아니다.**

후속 `precollection_validation_20261104` full calibration C01=.400663655(목표.4),C02=1.023088061(목표1)는±5% 통과. 현재 metadata contact_solref_s와 실제 .004가 일치한다. 실물 재료/접촉 검증은 여전히 미확인이다.

과거 k=.01의 `soft_material_20261103T190152` 대표3개는 모두 .070s 초기 settle의 tetra inversion으로 종료했고 J=null이었다. 현행 k범위는.4–1이므로 이 극저강성 시험을 현재 prior 실패율로 섞지 않는다.

### 5.4 최신 zero-pose IK

- Lift: approach `solve_pose`, 목표(.054959506,.001392997,.203410778),최종 결합 err≈7.54e−4.
- Push: lateral_align의 첫.9mm 목표점(.054955516,.002316474,.203410921),err≈8.99e−4.
- Insertion: 상승 후 transport 목표(.075011839,.000988573,.241199698),err≈9.62e−5. summary phase='lift'는 다음 경로 생성이 phase 전환보다 먼저 실패한 결과다.

**[확인]** 현재 IK가 수렴하지 못했다. **[추정]** 초기 특이점·관절 제한·orientation이 관련된다. 정확한 내부 수렴 메커니즘/불가능성을 로그 없이 확정하거나 예외만 숨기지 않는다. IK·관절 제한·orientation·마찰/강성·actuator 변경은 추가 승인 없이 하지 않는다.

## 6. 최신 실험 상태

### 6.1 실제 경로와 파일럿

|경로|상태/의미|
|---|---|
|validation/failure_evaluation_20261103T201659/|대표 행동값 기준. Lift J.9745,Push 요소반전/Jnull,Insertion J.0201600(15mm 실패)|
|validation/calibration_solref_004_single_20261104/|단일 보정판 비교; 추가 E update 없음|
|validation/precollection_validation_20261104/|옛 극단7개 계획: P01=1,P02/03=0,P04=.877963,P05=8.303e−15,P06 Insertion IK,P07 미실행|
|validation/home_gripper_front_20261104/|옛 초기 자세, 전면5mm 배치 대표3회|
|validation/home_contact_frames_20261104/|정적 준비 실패만 있음; Task 실행 아님|
|validation/home_contact_frames_20261104_r1/|옛 초기 자세, 접촉 프레임 재배치 대표3회|
|validation/zero_home_validation_20261104/|**최신 zero 자세 대표3회 모두 IK**|
|validation/piper_initial_pose_selected.json|사용자가 기록한 기본 Viewer 실제 qpos. arm=zero, 저장 당시 finger=closed; Task는 기존 개방폭 유지|

최신 요청의 극단3개: Lift200g/1/1,Push10g/.4/.1,Insertion200g/.4/1은 **전부 미실행**이다. 과거 극단7개와 혼동하지 않는다. 새로운 zero-pose collection도 없다.

### 6.2 기존 Saltelli — 모든 원본 보존

|data_collection 아래 경로|완료 확정|유효 J|J=0|IK|미완료|
|---|---:|---:|---:|---:|---|
|saltelli_20261103T205659|3|1|0|2|없음|
|saltelli_preliminary_v2_20261104|8|2|1|6|lift_0008|
|saltelli_preliminary_v3_20261104|67|51|40|16|lift_0067|

원본3회는L/P/I各1회. v2/v3의 완료는전부Lift, numerical_invalid 완료행은0. v3에는 v2 완료8개가 **과거 source provenance로 승계**돼 중복 합산하면 안 된다. v3 신규 완료는59개, 남은 전체 시도3005개. v3 summary60개는 신규0008–0067이며 미완료1개를 포함한다.

**[실제 확인, 정리 시점]** collector/Task/replay 프로세스 없음. 원본 phase=halted_existing_failure,v2=halted_system_error,v3=interrupted. v3는 이전 사용자 지시로 안전 종료됐다. 이번 정리에서는 process/lock/progress를 변경하지 않았다.

세 collection의 design 파일별 hash는 모두 동일하다. samples.jsonl SHA256:
`bb70f165f10c9c505f12da38abe7b91e31979a4d399919d758cc24784ff16a9c`.
모든3072 ID/순서/A-B 교환 구조를 보존하며 재생성하지 않는다. 현재 source fingerprint는 과거 manifest와 달라 그대로 재개할 수 없다. 오류 행이 있는 불완전 구조에서 직접 Sobol을 하지 않는다. 과거51 유효J도 새 zero-pose 데이터로 승계하지 않는다.

## 7. 프로젝트 작업 구조

### 7.1 실환경·의존성

주 Python=`/home/rllab/selective_probing_sim/.venv/bin/python`, MuJoCo3.13.0,NumPy2.5.3. 주 venv SciPy 메타데이터는 없지만 원본 `sampler_packages/scipy-1.16.3.dist-info`가 존재한다. **새 표본 생성 없이 고정 설계를 읽는 수집/재개에는 SciPy 생성 기능이 필요 없다.** 이번에는 패키지 설치/변경하지 않았다.

루트 Git 없음. 모델 하위 Git 하나만 존재. 절대 mesh 경로와 작업 디렉터리를 확인한다. 심볼릭 링크는 실험 sandbox의 robot_models 연결 및 GPU venv 실행 파일 등이며 정리 중 따라가지 않았다.

|경로|역할/보존 이유|
|---|---|
|AGENTS.md|장비·승인·보존·정보 장벽 규칙|
|docs/RESEARCH_DECISIONS.md|현행 승인 기준; 역사 원문도 보존|
|docs/SIMULATION_TECHNICAL_STATUS.md|소스와 저장 결과에 근거한 현재 상태|
|docs/source/|최초 연구/시뮬레이션 원문·SHA; 현재 승인과 구분|
|docs/PHYSICS_VALIDATION_2026-10-17.md, LIFT_MINIMAL_STATUS_2026-10-21.md|역사 측정·실패 증거; 최신 문서 안내를 추가|
|docs/CODEX_HANDOFF_LATEST_2026-11-03.md, CODEX_ANALYSIS_REPORT.md|과거 인수인계/감사; 최신 초기조건·수집 상태를 덮어쓰지 못함|
|minimal_scene/|활성 runner/관측/보정/수집/재생·과거 개발 코드와 테스트|
|minimal_scene/config/|재료/행동/초기화 설정; 저장 run의 최종 입력이 우선|
|minimal_scene/results/|15개 과거 CSV/JSON 원자료; 실행 횟수로 행 수를 세지 않음|
|minimal_scene/model/|생성 XML 및 최소 scene; legacy CLI 기본 경로로 참조됨|
|validation/|모든 실패·진단·대표·보정·source snapshot; 기본 보존|
|data_collection/|원본 design·version·rows·episodes·progress·calibration·오류|
|benchmarks/|CPU/GPU 비교·격리 source 사본·GPU venv; 학습 데이터 아님|
|output_test/|중간 Lift 기록 9개; summary/trajectory 없는 부분 실행, 완료 run 아님|
|robot_models/|원본 모델·mesh·라이선스·Git; 필수 보존|

주요 함수: `research_tasks._run/run`, `research_spec`의 bounds/scores/servo/mass_matches, `build_scene`, `initial_layout.home_state/apply_home_contact_layout`, `calibrate/compression_trial`, `solve_vertical_pose`, `solve_offset`, `solve_pose/pose_segment/grasp_target/collision_gate`, `sim_observation/PushObserver/InsertionObserver`, `EpisodeLog`, `PreliminaryCollection/PreliminaryExecutor`.

`lift_task.py`, `push_task.py`, `grasp_insertion_task.py` 공개 CLI는 research runner로 연결되지만 파일 내부의 과거 함수까지 모두 현대 구현이라고 보지 않는다. `insertion_task.py`와 Drag는 현재 수집의 진입점이 아니다. **grasp_development.py와 push_development.py는 활성 IK dependency라서 이름만 보고 아카이브하면 안 된다.**


정리 전 전역 인벤토리(심볼릭 링크 제외):

|영역|일반 파일|논리 용량|
|---|---:|---:|
|minimal_scene|101|2.03MiB|
|data_collection|4,371|5,961.26MiB|
|robot_models|147|42.34MiB|
|benchmarks|13,136|636.09MiB|
|output_test|9|11.78MiB|
|docs|17|0.34MiB|
|validation|3,086|5,674.10MiB|
|[root files]|2|0.01MiB|

별도 심볼릭 링크 82개는 따라가지 않았고 삭제하지 않았다. 디렉터리 수는 루트·심볼릭 링크를 제외한 값이다.

추가 활성 파일 역할: `execution_failures.py`는 명시적 IK/보정/초기화 예외, `viewer_lifecycle.py`는 GL thread 종료, `initial_pose_capture.py`는 수동 실제 자세 저장, `saltelli_design.py`는 고정 A/AB/B 설계 생성/직렬화(재실행 금지), `insertion_scene.py`는 슬롯 XML, `insertion_geometry.py`는 aperture/depth 계산, `episode_log.py`는 새 경로의 원자료 기록이다. `compression_probe.py`, `friction_contact_probe.py`, `table_slide_probe.py`, `piper_integration_probe.py`는 개발 진단 진입점이다. `test_*.py`에는 실제 physics episode를 실행하는 테스트도 있으므로 전체 test discovery를 무조건 가벼운 읽기 검증으로 취급하지 않는다. 이번 정리는 어떤 테스트도 실행하지 않았다.

### 7.2 명령어 — 허용 범위를 먼저 확인

아래 재생은 저장된 qpos를 복원하며 물리 실험을 재실행하지 않는다. 이번 정리 중에는 Viewer도 열지 않았다.

```bash
cd /home/rllab/selective_probing_minimal_sim
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py \
  validation/zero_home_validation_20261104/lift \
  validation/zero_home_validation_20261104/push \
  validation/zero_home_validation_20261104/insertion
```

기존 replay 카메라는 lookat=[.49,0,.39]로 고정돼 새 접힌 자세가 화면 가장자리일 수 있다. 마우스로 카메라를 조정하고 실제 qpos를 확인한다. 화면 배치만으로 초기 각도가 틀렸다고 결론내리지 않는다. raw scene을 기본 Viewer로 여는 것과 `research_initial`/기록 qpos를 복원하는 것은 다르다.

```bash
# FK/qpos/ctrl 읽기 전용 확인. Task/physics 실행 아님.
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/initial_pose_capture.py --inspect-only
# 기존 수집 상태 읽기만 한다. collector를 시작하지 않는다.
python3 -m json.tool data_collection/saltelli_preliminary_v3_20261104/progress.json
```

실제 Task 재실행 명령 형태는 `research_tasks.py --task TASK --config 검증된_입력.json --output 새_고유경로`다. **현재 실행 승인 아님.** 기존 output을 재사용하지 않는다. collector도 현재 초기조건과 gate가 해결되지 않아 실행용 명령을 제시하지 않는다. `collect_saltelli.py`를 새 설계 생성용으로 실행하지 않는다.

### 7.3 이번 정리의 A/B/C 분류와 삭제 내역

**[실제 확인]** 정리 전 일반 파일20,869개, 디렉터리2,268개(루트 제외), 논리 용량12,926,775,625B≈12.04GiB. 심볼릭 링크는 별도 집계하고 따라가지 않았다. 전체 파일의 SHA256을 정리 전후 비교하며 허용 문서 갱신 외 실험/코드/설정/Git 변경을 검증한다.

|분류|대상|판정/조치|
|---|---|---|
|A 반드시 보존|승인 문서·원문·활성 코드/설정·로봇 assets/Git·모든 원자료/실패/calibration/design/provenance|보존; 원자료·로그·source_frozen의 중복도 재현에 필요|
|B 아카이브 후보|Drag 개발 runner/config/tests, 옛 insertion_task/preflight|현재 research runner의 직접 진입점 아님. 단 tests/README의 참조가 있어 이동 전 경로 검토 필요. 삭제/이동하지 않음|
|B 아카이브 후보|과거 CODEX_HANDOFF/분석 MD, minimal_scene의 과거 안내 MD|현행 지침과 다르지만 기록·출처 가치 있음. docs 아래 정확히 동일한 MD 중복은 없음. 삭제/이동하지 않음|
|B 아카이브 후보|benchmarks의 격리 sandbox/GPU venv|활성 Task에서는 쓰지 않지만 benchmark 재현에 필요. REPORT/계획과 함께 완전 보관할 때만 사용자 결정. 삭제하지 않음|
|A/B 주의|minimal_scene/model,results,output_test,실험 source 사본|기본 보존. 생성 XML은 legacy CLI가 참조하고 raw 결과는 재생성하면 원자료가 아님|
|C 안전 삭제|현재 minimal_scene/__pycache__/*.pyc 11개|대응 .py, CPython magic, 비심볼릭, manifest 비참조 확인·대상 사전 출력 후 삭제|

삭제한 캐시만 논리109,516B(106.95KiB), 할당131,072B(128KiB)다. 다른 venv/보존 run의 캐시는 건드리지 않았다. `minimal_scene/README.md`와 `진행기록.md`는 각각 동일 내용79사본이 있지만 대부분 실행 sandbox 사본이므로 자동 제거하지 않았다.

삭제 파일은 모두 `minimal_scene/__pycache__/` 아래이며 다음과 같다:

```text
build_piper_scene.cpython-312.pyc
grasp_development.cpython-312.pyc
viewer_lifecycle.cpython-312.pyc
insertion_geometry.cpython-312.pyc
insertion_scene.cpython-312.pyc
push_development.cpython-312.pyc
push_observation.cpython-312.pyc
episode_log.cpython-312.pyc
insertion_observation.cpython-312.pyc
insertion_preflight.cpython-312.pyc
sim_observation.cpython-312.pyc
```

## 8. 향후 작업

1. **최우선:** 승인된 zero 자세에서 실패한 정확한 IK 입력과 경로를 진단한다. 실제 q/명령 q/목표 pose/위치·회전 잔차/특이값/관절 clipping을 분리한다. 현재 로그에 없는 내부 반복을 확정적으로 묘사하지 않는다.
2. **추가 승인 필요:** IK seed·감쇠·반복·orientation/경로 전략, 초기 자세 변경, 관절 제한, actuator/마찰/강성/slot 형상 변경. 결과를 유리하게 만들기 위한 튜닝·실패 삭제는 금지한다. Lift 미세 슬립·근소 높이 부족 개선은 별도 우선과제가 아니다.
3. **조건부 미실행:** zero 대표3개 → 극단3개(L200g/1/1,P10g/.4/.1,I200g/.4/1) → 모두 정상 평가 시 새 collection3072라는 승인 순서. 현재 대표 단계 실패 때문에 뒤 단계를 시작하지 않는다. 앞으로의 지시·수정 범위를 다시 확인한다.
4. **재수집 전 준비:** 원래3072 design을 그대로 쓰되 새로운 frozen base에 승인 초기조건을 명시하고 코드/설정 fingerprint를 보존한다. 과거 v2/v3 결과는 새 배치의 학습/Sobol로 승계하지 않는다. 미완성 경로를 덮어쓰거나 무한 재시도하지 않는다.
5. **연구 평가 전:** 물리적 파지/Push 이동/유의미한15mm Insertion 및 실물 접촉·재료·힘 보정 검증. solver warning0·양의J만으로 검증 완료라 하지 않는다. 오류로 누락된 Saltelli 행의 처리 없이 직접 Sobol을 하지 않는다.
6. **새 대화 첨부:** 우선 이 문서와 `AGENTS.md`, `RESEARCH_DECISIONS.md`, `SIMULATION_TECHNICAL_STATUS.md`. 필요한 원자료는 최신 `verification.json`,선택한 Task summary/config/scene/trajectory/traceback,자세 선택 JSON과 해당 source_frozen을 추가한다. 12GiB 전체를 먼저 업로드할 필요는 없다.

이번 정리는 새 실험·코드 변경의 승인이 아니다. 실제 확인한 파일과 사용자가 새로 승인한 범위 안에서 이어가고, 자료 부재·실물 작업·연구설계 변경만 필요한 경우에 질문한다.
