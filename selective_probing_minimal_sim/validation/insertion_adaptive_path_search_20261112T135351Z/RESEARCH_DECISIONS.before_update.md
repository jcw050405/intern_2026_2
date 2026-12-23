# 승인된 연구설계 — 현행 기준 (2026-11-09 문서 갱신)

## 2026-11-12 최신 승인 — 최신 Insertion 지정 극단20회

**[사용자 승인·실행완료, 설계변경없음]** 제한관절/Joint6복귀·파지상실중단비활성·Insert EE–슬롯사전차단해제의최신코드를그대로사용해사용자지정I01–I20만6worker로실행했다. 새validation은 `validation/insertion_joint6_return_extremes20_20261112T084512Z/`. 새Saltelli본수집/추가반복은실행하지않고기존기록을보존한다. 이전1회한정승인은그요청의범위이며이번지정20회승인과구분한다.

## 2026-11-12 최신 승인 — Insertion Joint6 기울기 복귀

**[사용자 확정·구현, 실제복귀미도달]** 기존Insertion Insert완료뒤Joint6을0rad로복귀하는tilt_return단계를추가한다. Joint1/4명령0, Joint2/3/5는삽입완료명령을유지하며Joint6만회전한다. 이후기존release/evaluate를실행한다. θ±15도기존행동변수외별도연구변수는없다. 기존경로·물리·관절제한·수치검사및파지상실중단비활성은유지한다. 대표조건80g/.5Nmm/μ.5/5N/.70H/+10도1회만실행했고Insert중기존수치오류로복귀미도달이므로실제복귀성공을확인한것은아니다.

## 2026-11-12 최신 승인 — Insertion Insert의 EE–슬롯 사전 차단 해제

**[사용자 승인·구현]** Insertion Insert에서 손가락/그리퍼–슬롯 예상 간섭을 기록하되 진입 차단에는 사용하지 않는다. 다른 Task와 Insertion 접근·파지·78mm상승·운반·Joint6기울기·정렬 경로, 제한관절IK, 물리·수치·관절제한 및 실제충돌검사는 유지한다. 파지상실 중단은 계속 비활성이다. 동일80g/.5Nmm/μ.5/5N/.70H/+10도 대표조건1회 재실행만 승인했으며 신규본수집/극단추가실행은 하지 않는다.

## 2026-11-12 최신 사용자 승인 — Insertion 관절 역할 및 파지 상실 중단 제거

**[사용자 확정·구현]** Insertion은Joint1/4 명령을0rad로고정하고Joint2/3/5만으로평면위치·초기pitch를제어한다. Joint6은Tilt에서만목표기울기로변경하고이후유지한다. 이전world+x Cartesian6D자세IK 대신 실제Joint6 모델축을사용한다. 파지접촉/힘정착의실패중단과물체이탈에따른진행차단을제거하고, 초기명목형상에서고정한경로를계속실행해마지막기존깊이점수를평가한다. 접촉·힘관측/servo는유지하며로봇충돌·수치·관절제한검사는완화하지않는다. Lift/Push 및Insertion의기존물성/행동범위·78mm/.95W/15mm/끝정점점수는유지한다.

**[승인 실행 범위]** 80g/.5Nmm/μ.5, 힘5N/높이.70H/+10도 대표조건1회만실행했다. 추가대표/극단/본수집은시작하지않는다. 실제서보각은명령0과별도로기록한다.

## 2026-11-12 사용자 승인 — Insertion 파지력·좌우 기울기

**[사용자 확정·구현]** Insertion 힘은 양면 정상력 합3–7N, 기울기는±15°로 변경한다. 기존 닫힘축(대략world+y) 주변 앞뒤 기울기를 **world+x 회전축의 좌우(y–z) 기울기**로 바꾼다. +각도는 물체 윗부분이−y로 기울어지는 부호다. 높이.50–.90H, 상대상승78mm, 슬롯.95W, 목표15mm, 기존 고정 초기끝 정점집합과 깊이/형상/fully-out 점수 및 물리·안전설정은 유지한다. 기존 Lift/Push 범위는 변경하지 않는다.

**[실행 범위]** 사용자 지정10개조합×±15°=20개만 `validation/insertion_lateral_extremes20_20261112/`에서 실행 완료했다. 기존Saltelli 본수집/표본은 이전 승인 조건의 원자료로 보존하며 새 조건과 혼합하지 않는다. Push null276개 재실행 및 신규3,072회 수집은 하지 않는다. Push 최저 접촉 높이 조사 결과는 범위 변경 승인이 아니며 사용자가 새 범위를 결정한다.

## 2026-11-10 본수집 명시 승인 및 시작 (최신 결정)

**[사용자 명시 승인·실행 중]** Saltelli D=6, N=128, calc_second_order=False, Task별1,024/총3,072회 본수집을 승인했다. 현재 범위는 Lift 힘.3–3N/높이.55–1.00H/가속도.05–.20, Push 속도.01–.05/높이.50–.90H/offset±.15W, Insertion 힘1–5N/높이.50–.90H/기울기±10도다. 공통 물성·zero arm·Push 초기닫힘·Insertion 상대78mm/.95W/15mm/양끝깊이·기존 물리 및 안전검사는 유지한다. 아래 과거의 본수집 미승인/미실행 지시는 이번 승인으로 대체됐다.

**[신규 버전·기존 자료 보존]** `data_collection/saltelli_main_20261109T151700Z/`에서6worker로 시작했다. 원 Saltelli의 ID/A/B/AB/정규화 좌표를 유지해 현재 범위로 별도 설계를 준비했고 source/config/design fingerprint를 확인했다. 오류/null 행은 삭제·대체·0변환하지 않는다. 실행 시작은 전체 결과의 유효성이나 Sobol 분석 완료를 뜻하지 않는다.

## 2026-11-09 후속 확정 — Lift 높이 및 Insertion 상대 상승

**[사용자 확정·구현]** Lift height_ratio는 **.55–1.00H**, Insertion 파지 후 EE **상대 상승은.078m(78mm)**로 변경한다. Lift 파지력.3–3N/가속도.05–.20, Push 설정, Insertion 파지력1–5N/높이.50–.90H/±10도/슬롯.95W/목표15mm/양 끝 깊이 점수는 유지한다. 새 시뮬레이션·I03 임의 수정·본수집은 이번에 실행하지 않는다. 기존 저장 설정과 표본은 보존하며 최신 범위로 재해석하지 않는다.

## 2026-11-09 파지력 후속 승인 — 최신 범위

**[사용자 명시 승인·구현]** Lift 파지력은 **0.3–3.0N**, Insertion 파지력은 **1.0–5.0N**이며 양쪽 손가락 접촉 정상력의 합이다. Push 및 모든 Task의 높이 .50–.90H, 나머지 물성·행동·점수·물리 설정은 유지한다. Task별 독립 균등5개/총15개 새 validation 실행만 승인했고, 기존20개 파일럿·Saltelli 입력/기록은 보존한다. 본수집은 시작하지 않는다. 기존 prepared v2는 이전 force bounds/source fingerprint의 기록이며 조용히 재해석하거나 재개하지 않는다.

## 2026-11-09 후속 사용자 명시 결정 — 아래 이전 현행 표보다 우선

**[사용자 승인]** Lift 파지 높이와 Push 접촉 높이는 모두 **0.50–0.90H**다. Push는 arm zero를 유지하고 finger qpos/ctrl을 닫힌 상태로 맞춰 시작하며, 닫힌 형상으로 초기 배치를 계산하고 실행 중 닫기 동작을 생략한다. Lift/Insertion의 개방 초기 상태, 물성·나머지 행동·점수·timestep/solver·안전 검사와 Insertion60mm/.95W/양 끝 깊이 평가는 유지한다.

**[사용자 Viewer 판단]** P02 정상 동작을 확인해 기존 문제 제기를 철회했다. P01은 파지력 부족에 의한 정상 물리 실패이며, P04–P07도 정상적인 시뮬레이션으로 판단했다. 재분석 요구가 아니다. 기존 점수·원자료를 소급 수정하지 않는다.

**[수집 경계]** 무손실 저장·계산 재사용·최대6 worker/단일 coordinator 구현과 최소 성능 검증 및 신규 표본 준비는 승인됐다. **3,072회 본수집은 미승인·미실행**이며 이전 표본/기록은 보존한다. 구체적인 구현·검증은 기술 현황의 collection_optimization 절을 따른다.

> **우선순위:** 최신 사용자 명시 승인 → 유지되는 기존 승인 → 제안/미확인 → 역사 자료.
> 이 문서는 연구설계 기준이다. 구현·실행 사실은 [기술 현황](SIMULATION_TECHNICAL_STATUS.md), 새 대화의 시작점은 [통합 인수인계](CHAT_HANDOFF_LATEST.md)를 읽는다.
> 아래 현행 절이 뒤의 역사 원문보다 우선한다. 과거 `0.01–1`, `0.1–1`, `0.1–2 log-uniform`, Insertion `0.70–0.85H`, 예산 `4572/4956` 등은 현행값이 아니다.

## 2026-11-09 최신 사용자 결정 — 승인과 구현 상태 구분 (최우선)

이번 지시는 **기존 MD 세 파일의 갱신만** 승인한다. 코드·설정·실험 데이터·fingerprint·Saltelli 입력을 수정하지 않으며 새 시뮬레이션/수집/테스트를 실행하지 않는다. 아래 최신 승인 내용이 뒤의 과거 범위보다 연구 방향에서 우선하지만, **실제 구현 완료를 뜻하지 않는다.**

| 항목 | 최신 사용자 승인/결정 | 현재 코드·기록 | 상태 |
|---|---|---|---|
| Lift 파지 높이 | 기존0.30–0.70H → **0.40–0.80H** | `research_spec.ACTION_BOUNDS['lift']`는 아직0.30–0.70H | **사용자 승인·구현 대기·신규 범위 미검증** |
| Push 접촉 높이 | 기존0.20–0.80H → **0.40–0.80H** | `research_spec.ACTION_BOUNDS['push']`는 아직0.20–0.80H | **사용자 승인·구현 대기·신규 범위 미검증** |
| Insertion 평가 깊이 | 좌우 끝의 깊이를 각각 계산하고 **덜 삽입된 쪽**을 사용하도록 변경할 계획 | 현재는 aperture 안의 정점 중 최소 z로 구한 단일 `inside_leading_depth_m` | **변경 방향 승인·정의 검토 필요·구현 대기** |
| P05 실패 원인 | 파지력 부족에 의한 물리 실패인지 저장 기록 확인 필요 | 최신 summary는 `bilateral_contact_lost_lift`, J=0 | **원인 확인 미해결; 파지력 부족으로 확정하지 않음** |
| Insertion 파지 후 상대 상승 | **60mm 유지** | `execution.insertion_lift_m=0.06` | **사용자 승인·구현 완료·실행 기록 존재** |
| Insertion 슬롯 내부 폭 | **0.95W 유지**; 45mm 물체에서42.75mm | `INSERTION_SLOT_WIDTH_RATIO=.95`, fixture.width_ratio=.95 | **사용자 승인·구현 완료·실행 기록 존재** |

**Insertion 정의 검토 필요:** ‘좌우 끝’의 좌표계/추적 방식과 정점 집합, 삽입축과 기준면, 물체 변형·회전 시 끝 판정, 한쪽 끝의 aperture 이탈·정점 없음·음수 깊이 처리 등을 정해야 한다. 세계 x/y나 특정 모서리를 임의로 확정하지 않는다. 15mm 목표, shape 항, 해제 후0.3초 평가, fully-out 등 기존 규칙을 추가 승인 없이 함께 바꾸지 않는다. 현재 식/과거 J는 기존 깊이 정의에 따른 기록으로 보존하고 새 기준 점수인 것처럼 해석하거나 덮어쓰지 않는다.

**설계와 데이터 정합성은 구현 대기:** 기존 3,072개 입력과 준비 collection은 이전 높이 범위로 만들어졌다. 새 승인 범위에 맞는 표본이라고 재해석할 수 없으며, 새 Lift 상한0.80H도 기존 극단 검증으로 검증된 것이 아니다. 과거 ID·값·순서·A/B/교환행과 fingerprint는 보존한다. 새 범위의 규약·검증·정규화·표본 설계/수집 버전·fingerprint 반영은 차기 코드 작업에서 검토할 항목이며, **이번에는 표본 재생성·재매핑·재수집을 승인하거나 실행하지 않는다.** 변경 전후 데이터·평가 버전을 혼합하지 않는다.

그 밖의 m=10–200g, k_eff=.4–1.0N/mm, μ_table,eff=.1–1.0 및 독립 균등분포, 다른 행동 범위, C0/C1/C2 정보 제한, MLP·최적화·예산 등 기존 승인은 유지한다. P01 기존 제어/P03 고정 orientation 유지 결정도 존속한다. 새 높이 범위가 해당 오류를 해결했다고 주장하지 않는다. **3,072회 본수집은 미실행·보류**다.

## 현행 1. 연구 목적과 승인 상태

**[사용자 승인]** POSTECH 종합설계: **Task-aware Selective Probing for Deformable Object Manipulation**.
Task별 물성 중요도가 다른지(H1), top-1 물성만 측정한 C2가 C0보다 좋은지(H2), C1에 가까운 성능으로 probing 비용을 줄이는지(H3)를 검증한다. 가설이 입증됐다는 의미는 아니다. 현재 Task는 Lift / Push / Insertion이며 Grasp/Drag는 과거 개발 이력이다.

## 현행 2. 물성·행동·힘 정의

**[사용자 승인, 코드 일치 확인]** 세 물성은 독립 균등분포다.

| 물성 | 범위 | 단위/해석 |
|---|---|---|
| m | 10–200g = 0.010–0.200kg | 물체 총질량 |
| k_eff | 0.4–1.0 | N/mm, 가상 압축 프로토콜의 힘–실제 변위 기울기 |
| μ_table,eff | 0.1–1.0 | 물체–테이블 유효 마찰 |

μ_grip=0.5와 damping은 통제 물리 설정이며 독립 측정/선택 입력이 아니다. k_eff를 Young(Pa)에 직접 대입하지 않는다. 강성 가상 보정의 ±5% 기준, 실제 압축률 2–10%, 유효 표본 최소 8개는 유지한다. 이는 실물 보정 완료를 뜻하지 않는다.

**아래 행동표는 2026-11-08까지의 기존 승인 및 현재 코드 범위다. 높이 범위의 최신 승인은 위 2026-11-09 절이며 아직 미구현이다. 과거 수치와 실행 재현을 위해 아래 값을 보존한다.**

| Task | 기존 승인·현재 코드 행동 3개 | 고정 목표 |
|---|---|---|
| Lift | 총 파지 정상력 0.3–2.0N; 높이 0.30–0.70H; 상승 가속도 0.05–0.20m/s² | 물체 바닥 50mm, 최초 도달 이후 4초 유지 |
| Push | 속도 0.01–0.05m/s; 접촉 높이 0.20–0.80H; 측방 offset −0.15–+0.15W | +x로 물체 중심 70mm, 실제 접촉 해제 후 0.3초 평가 |
| Insertion | 총 파지 정상력 0.3–3.0N; 높이 **0.50–0.90H**; 기울기 −10–+10° | 깊이 15mm, 삽입/닫힘 속도 10mm/s, 슬롯 gap=0.95W (45mm 물체: 42.75mm) |

Task의 파지력은 **양손가락 접촉 정상력의 합[N]**이다. actuator 출력/실물 effort를 보정된 접촉력으로 간주하지 않는다. 강성 측정은 이와 별개로 **양면 정상력 평균(한 면의 압축력)**을 사용하며 두 배로 바꾸지 않는다. 현재 주 연구 물체는 명목 45mm cube이며 profile의 기본질량과 표본 질량을 구분한다. 다른 형상 profile의 존재가 동등한 연구 검증을 뜻하지 않는다.

## 현행 3. 기존 승인·현재 구현 점수와 실패 분류

**Insertion depth 정의의 최신 변경 계획은 상단 구현 대기 절을 따른다. 아래 식과 기존 실행 점수는 아직 좌우 끝 평가를 구현한 결과가 아니다.**

```text
ε = max_t max(0, (W0 − W(t))/W0)
δ = max(0, ε − 0.10)
Q_shape = (1+exp(−0.08/0.03)) / (1+exp((δ−0.08)/0.03))
J_Lift = R_hold × Q_shape
J_Push = (1+exp(−0.005/0.002)) / (1+exp((d−0.005)/0.002))
J_Insertion = clip(depth/0.015,0,1) × Q_shape
```

**[사용자 승인]** d와 depth는 m 단위다. Lift 미도달은 hold=0이며, Push 낙하/Insertion fully-out은 각각 0이다. Push/Insertion은 실제 접촉 해제 후 0.3초를 확인한다. **Lift 미세 슬립·근소 목표 높이 미달 추가 개선은 중지**한다. 이를 이유로 점수·성공 허용오차를 변경하지 않는다.

- 정상 물리 실패: 수치적으로 유효한 실제 평가가 완료되면 원래 점수(0 포함)를 기록한다. 실패 이름만으로 0을 만들지 않는다.
- IK/예상 가능한 실행 실패: execution_error, J=null.
- 수치 오류/element inversion: numerical_invalid, J=null.
- 목표 강성 보정 실패: calibration_failed, J=null.
- 위험 충돌·평가 시점 미확인·중단 기록은 평가 완료로 위장하지 않는다. 저장·무결성·시스템 장애는 전체 중단한다.
- 유효 J는 점수 계산 자격이며, 실물 타당성·Task 성공·최종 학습 데이터 채택을 보증하지 않는다.

## 현행 4. C0/C1/C2 정보 장벽과 행동 최적화

**[사용자 승인; 전체 파이프라인 미실행]** 같은 Task 점수 예측기와 행동 영역·검색 예산을 사용하고 제공 물성 정보만 다르게 한다.

| 조건 | 측정 정보 | 행동 선택의 물성 조합 |
|---|---|---|
| C0 | 0개 | 세 미측정 물성을 적분/평균한 1,000개 조합 |
| C1 | 3개 모두 실제 추정 | 추정된 1개 조합; oracle 참값 아님 |
| C2 | Task별 직접 Sobol total-order의 물성 top-1만 추정 | 나머지 물성 불확실성을 평균하는 100개 조합 |

C2는 전체 6입력 중이 아닌 **물성 3개 중 top-1**을 선택한다. 미측정 참값을 행동 선택에 넣지 않는다. C0/C2 행동 선택용 조합과 Saltelli 설계는 별개다.

Task별 Mini-batch MLP로 J_hat=f_task(물성3,행동3)를 학습하고, 동일한 데이터로 직접 Sobol을 계산한다. Multi-start Gradient Ascent: [0,1] 정규화, 8개 시작점, Adam lr=0.03, 시작점당 최대 50회라는 기존 승인을 유지한다. **코드/학습/최적화 실행 완료를 뜻하지 않는다.** MLP 구조·학습 세부 및 독립 평가의 구현/검증은 별도 확인이 필요하다.

## 현행 5. 표본·개발·평가 예산

**[사용자 승인]** Saltelli N=128, D=6, calc_second_order=False. A/AB_0…AB_5/B의 8행 block, Task별 1,024행, 총 3,072행이다.

| 용도 | 계획 횟수 | 현재 실행 상태 |
|---|---:|---|
| 학습 + 직접 Sobol에 공동 사용 | 3,072 | 표본 존재; 수집 미완료/Task 복구 검증 중 |
| 개발 검증 | 441 | 미실행 |
| 독립 평가 | 882 | 미실행 |
| 초기 계획 합계 | **4,395** | 계획 예산이며 완료 횟수 아님 |

독립 평가는 Task별 98개 공통 시나리오 × C0/C1/C2 × 3Task = 882라는 기존 기준을 유지한다. 개발 441의 세부 실행표는 승인 자료와 대조한 뒤 구현하며 임의 재설계하지 않는다. 파일럿·과거 개발 이력을 이 계획 데이터로 혼합하지 않는다.

누락 J를 0으로 대체하거나 오류 행을 제거해 정상적인 직접 Sobol을 계산하지 않는다. 기존 3,072개 표본의 ID·값·순서·A/B/교환행을 유지한다. 초기 자세/배치가 달라진 결과는 과거 v2/v3와 별도 버전으로 보존하고 **새 배치의 학습/Sobol 데이터로 과거 결과를 승계하지 않는다.**

## 현행 6. 최신 사용자 지시와 남은 승인 경계

**[추가 사용자 승인 — PiPER IK/경로 안정화]** 기존 DLS를 우선 유지하며 seed·경계 처리·line-search·대체 경로의 최소 수정과 대표/극단 재검증을 수행한다. 관절 제한·IK 최종 허용오차·점수·물성/행동 범위를 느슨하게 하지 않는다. **본수집은 시작하지 않는다.**

**[이번 조사 중 사용자 명시 결정]** P03은 **고정 Push orientation 유지, 안전 불가 조건으로 보고**한다. P01은 **기존 제어 유지, 안전 불가로 보고**한다. P01 접근 EE 피드백 보정은 승인되지 않았고 도입하지 않았다. 이 결정은 행동 범위 축소나 오류 J=0 대체 승인이 아니다. 두 조건을 임의로 제거한 Saltelli/Sobol 분석도 허용하지 않는다.

**[추가 사용자 승인 — Insertion 60mm 검증]** 파지 후 EE 상대 상승 거리를 40mm에서 **60mm**로 변경한다. 절대 z 지정이나 연구 행동변수 추가가 아니다. zero 초기 자세, 슬롯 .95W, 목표 깊이15mm, 기존 행동 범위·점수·접촉 검사를 유지한다. 대표 Insertion 1개와 명시된 극단 조건7개를 별도 검증하며 **3,072회 본수집은 실행하지 않는다**. 결과는 기술 현황과 새 validation 원자료를 따른다.

**[사용자 승인]** 공통 초기 arm qpos는 **[0,0,0,0,0,0] rad**, arm ctrl과 일치, qvel=0, 손가락 기존 개방폭 [0.035,−0.035]m 유지. 이는 연구 물성 입력/점수 변경이 아니라 실행 초기조건이다. 세부 구현·실패 결과는 기술 문서에 둔다.

**[최신 사용자 승인 — 2026-11-08 Task 복구 지시]** Insertion 슬롯 내부 유효 폭을 **0.90W → 0.95W**로 변경한다. 삽입 깊이 15mm, 행동변수·점수는 유지한다. zero 초기 자세를 유지하면서 과거 정상 동작 경로를 조사하고 필요한 최소 IK·경로 수정 및 대표 소규모 검증을 수행할 수 있다. 관절 제한·안전 조건을 완화하거나 물성·점수를 변경하는 권한은 아니다. **이번 지시에서는 3,072회 수집을 시작하지 않는다.** 과거 문서 정리 전용 제한과 전 단계 통과 후 자동 수집 지시는 이 최신 작업 범위보다 우선하지 않는다. 실제 복구 결과와 미해결 사항은 기술 현황을 따른다.

실제 PiPER 힘·질량 추정 분해능, 마찰 probing, 카메라 정렬, 실물 재료/접촉 보정, 통계적 비열등성 기준 등은 시뮬레이션 코드의 존재로 해결됐다고 간주하지 않는다. D435i 정렬은 승인 연구 의도이나 현재 기록은 simulator truth이며 실물 센서 실험은 별도 노트북 작업이다.

---

<details>
<summary>역사 원문 보존 — 아래는 갱신 전 기록이며 상단 현행 기준보다 우선하지 않음</summary>

# Current research decisions — source: 2026-10-07 final integration

**Source of truth**: `source/연구계획_최종통합_2026-10-07.md`, especially sections 0, A1–A9, B1. The source's appendix contains historical versions. Its phrase "final" means the latest consolidated handoff, NOT completed experiments or full approval of all numerical proposals.

## Goal and hypotheses — user-confirmed direction
Research title: **Task-aware Selective Probing for Deformable Object Manipulation**.

Question: can the robot measure only the **task's Sobol-total-effect top-ranked physical property** while approaching full-probing task performance and reducing real probing time?
- H1: the importance/ranking of properties changes by task; assess direct Sobol sensitivity of simulated task scores.
- H2: selected 1-property probing (C2) improves task score over no probing (C0).
- H3: C2 maintains performance close to full probing (C1) while reducing probing cost.
- Do not assume H1/H2/H3 are proven. Equivalence/noninferiority margin, statistical criteria, actual experimental repeats remain pending.
- This is NOT a general world model or an ACT/VLA/RL policy-learning project.

## Current tasks and properties — user-confirmed direction
Current tasks: **Lift**, **Push**, **Insertion**. `Drag` is superseded. `Safe Lift` has been renamed `Lift`.

Current property candidates:
- `m`: payload mass (kg or g); to be estimated via PiPER joint effort and matched lifting, pending real resolution results.
- `k_eff`: effective compression stiffness (N/mm or N/m); estimate from compression force–displacement slope if force scaling is calibrated. An effort–displacement slope is only a proxy until calibrated.
- `mu_table,eff`: effective object–table kinetic friction coefficient, dimensionless; practical probing methodology not yet settled and depends on hardware-speed work.

Excluded from selection/prediction as independently probed properties: `c` (damping), `mu_grip` (gripper friction). These remain controlled simulator physical settings where needed; do not automatically delete their physical effects. Compression-release *recovery observation as a probe* has been explicitly removed.

Controlled physical samples: near-identical ~30×30×30 mm deformable blocks. Distinct everyday object shapes are NOT part of the core quantitative dataset without a shape model; optional later external qualitative/robustness check only. Same body + same carrier + varied internal mass is a **candidate**, not yet validated or approved as manufactured samples.

## Comparison conditions — confirmed
- C0: measure **zero** of m/k_eff/mu_table; choose a task action by expected score across all three uncertain properties.
- C1: actually estimate **all three** properties; do not treat as oracle access to true values.
- C2: measure task-specific Sobol total-effect **top one** property; integrate expected score over uncertainty in the other two.
- For all, use the same score prediction model, action space and search budget; only the supplied property information differs. True simulation labels may be logged for scoring/evaluation but may not leak into action selection.
- Sobol influence and the value of measuring a property are different; comparative experiments H2/H3 are indispensable.

## Confirmed task goals
**Lift**
- Desired object bottom height: 50 mm above the tabletop.
- Hold duration: 4 s after reaching that height.
- Historical nominal vertical lift speed: 20 mm/s. Its relation to a newly proposed acceleration control parameter needs specification.
- Shape-preservation score: below or equal 10% compression receives no deformation penalty; use inherited approved shape score formula below.

**Push**
- Desired displacement of object center: 70 mm.
- Contact tool: outside of closed gripper.
- Final object center measured 0.3 s after actual release of contact, not merely after the command finishes.
- Position-score sigmoid form approved; numerical shape coefficients `r_pos`, `s_pos` NOT approved.

**Insertion**
- Goal: partial insertion plus minimizing unnecessary deformation.
- Approved insertion depth 15 mm.
- Target insertion and gripper-closing speeds: 10 mm/s each; actual force-mode semantics and transition to holding remain to be verified.
- Use gripper **effort command**, rather than compression-rate command, as the first proposed action variable direction; concrete numerical range is pending.
- No automatic regrasp as an assumed part of the main task.

## Task score details and approval states
Lift inherited approved score:

```text
compression(t) = max(0, [W0 - W(t)] / W0)
epsilon = max_t compression(t)
delta = max(0, epsilon - 0.10)
Q_shape = [1 + exp(-0.08/0.03)] / [1 + exp((delta-0.08)/0.03)]
J_Lift = R_hold * Q_shape
```

- If target height is never reached, score zero. `R_hold` is the achieved fraction of the 4-second holding interval.
- Compression 10% tolerance and `0.08 / 0.03` shape-score parameters are inherited approved values; do not silently replace actual object width by commanded gripper opening.

Push approved score form:

```text
Q_pos(d) = [1 + exp(-r_pos/s_pos)] / [1 + exp((d-r_pos)/s_pos)]
J_Push = Q_pos(d)
```

- `d`: distance from actual object-center position after 0.3 s post-contact-release to fixed target center.
- Object falling off table gives score zero.
- `r_pos` and `s_pos` remain **unspecified**; old 5 mm/1–2 mm illustrative values are not approved.

Insertion:
- **Approved objective**: insertion success + low unnecessary deformation.
- Proposed but **NOT approved**: 27 mm slot, partial depth score, position/angular smooth penalties with 3 mm / 5° scales, 10% deformation tolerance and 18% penalty inflection, 0.3 s after gripper release, product of three score terms. Do not encode as immutable score without user approval.

## Proposed action variables — NOT automatically approved
Latest proposal bundle (source A4.2):

| Task | Variables | Latest proposed values | Status |
|---|---|---|---|
| Lift | gripper effort, grasp height, upward acceleration | 0.5–3.0 command units; 0.30–0.70 H0; 0.05–0.20 m/s² | whole latest bundle awaiting approval; height interval existed in older approval |
| Push | push speed, contact height, lateral offset | 10–50 mm/s; 0.20–0.60 H0; -0.15–+0.15 W0 | latest bundle awaiting approval, though first two intervals existed in older approval |
| Insertion | gripper effort, grasp height, entry inclination | 0.5–3.0 command units; 0.70–0.85 H0; -10° to +10° | effort-variable direction approved, height provisionally held, numerical range/inclination awaiting approval |

Insertion inclination means rolling object left/right about gripper-closing axis to enter with a lower corner first; not yaw. Proposed 27 mm slot must be physically checked for gripper interference, and is not approved.

Historical Grasp/PUSH/Drag motion control parameters in simulation files are for the *old development setup*; do not quietly merge with these latest action-variable proposals.

## Property ranges / prior distributions
- Mass: **range & distribution undecided**; user will provide.
- Effective table friction: **range & distribution undecided**; user will provide. Old 0.1–1.0 uniform is not current default.
- Effective compression stiffness: `0.1–2.0 N/mm` log-uniform is **an assistant's proposal awaiting approval**, not user-approved. Also E (Pa) != k_eff (N/mm); the MuJoCo `young` field cannot receive k_eff directly.
- Old `E=5–1000 kPa, c=0.001–1 s, mu_grip=0.1–1.5, mu_table=0.1–1.0` belonged to replaced 4-property design. Keep only as legacy source context.
- Standard Sobol sampling assumptions and feasibility constraints must be established before sampling. Do not delete infeasible sampled rows afterwards without accounting for distortion.

## Probing methods / approval
- Mass: matched unloaded/loaded PiPER joint effort lift, PhysCaP-style gravity / Jacobian estimation. Empirical PiPER mass resolution has **not** been supplied in this source.
- Stiffness: measure force/effort **while compressing**, with displacement; do not restore the 5-second recovery observation from the deprecated `c`-probing plan. Proposal: 2 mm/s, to 10% total width compression, fit 2–10% section; this *new k method bundle is not yet approved* even though some old E-probing movement values had prior approval.
- Table friction: short pushing and object-motion observation; whether a free-deceleration estimator is suitable awaits speed measurements; no new free-deceleration strategy is declared approved.
- The preferred probing-time boundary communicated by the user: `T_probe = time estimate becomes available − first object contact`. Handling C1 overlapping actions, failure, retries, return time, etc. remains to be finalized; do not sum independent step durations twice or claim shorter time based solely on number of measured properties.

## Simulation / model and sensitivity pipeline — confirmed direction
1. Draw structured `(theta, u)` samples: theta = (m, k_eff, mu_table), u = 3 task-specific action variables (if latest 3-variable proposals are retained), hence provisional D=6.
2. Run MuJoCo, record true task score `J` along with inputs, configuration and seed.
3. Use the **same score dataset** for direct Sobol total-effect computation and fitting `J_hat = f_task(theta,u)`.
4. Select C2 property as top **among 3 physical properties**, not top among all 6 inputs.
5. For each candidate action `u`, maximize expected predicted score over unknown properties conditioned on what C0/C1/C2 actually measured. Integrate uncertainty, do NOT plug in only mean physical parameters.
6. Develop, freeze the model/score/sampling/selection criteria, then run independent simulation and real evaluations for H2/H3. Do not tune from final evaluation results.

Provisional recalculation if 3 physical + 3 action parameters are retained:
- SALib-style Saltelli count, N=128, `calc_second_order=False`: N × (D+2) = 1,024/task, three tasks = **3,072** jointly used for Sobol/model training.
- Development: 300 (retained older start budget).
- Independent evaluation: 1,200 (retained older start budget).
- Total: **4,572**. This is a conditional arithmetic update, not evidence that 3,072 episodes have been run.
- Old D=7 starting plan: 3,456+300+1,200=4,956, preserved as history, not today's current 3-property count.

## Important literature anchors and limits
- PhysCaP (2026): idea for joint torque-based mass sensing; reported approximately 38.1 ± 26.0 g MAE under its conditions. **Not** PiPER's experimentally verified mass resolution in this project.
- PokeFlex: comparison values for practical force–compression slopes; does not establish our sample distribution.
- Wiggle and Go!, Poke and Strike: active probing/information-value framing. They do not guarantee Sobol top-1 probing is optimal.
- See the full source section A8 for papers and precise scope of citations.

## Numbered research decision ledger
Source B1 retains items 1–20. Do not renumber them or mark pending tests completed. Important: items #1 mass resolution, #2 maximum velocity, and dependent friction #7 await separately collected results. #3 gripper force conversion/resolution remains unverified. #4/5 and #10–16 include approval-pending proposals. #6 excludes recovery probing; #8 excludes c and mu_grip as inferred input properties; #9 confirms current three tasks.

## Explicit user decisions 2026-11-02 / B3–B5 implementation authorization 2026-11-03

This section supersedes conflicting earlier pending/proposal labels above; historical text is preserved. Core physical samples:45³mm132.75g squishy and50×60×50mm35g silicone doll;50³mm77.82g wood separate robustness. Uniform physical domains:m10–200g,k_eff.1–1N/mm,mu_table_eff.1–1. Lift:grip command.3–2N,height.3–.7H,acceleration.05–.2m/s²;50mm/4s;J=R_hold×approved10%-tolerance shape sigmoid. Push:speed10–50mm/s,height.2–.8H,offset±.15W;distance is not an action;70mm object goal,+.3s after release;sigmoid r5mm/s2mm,fall0. Insertion:grip command.3–3N,height.7–.85H,tilt±10°,gap.9W,depth15mm/speed10mm/s;+ .3s after release;J=clip(depth/15mm)×sameShape,fullyout0,no extra pose score.

User also approved D435i common front-face/EE alignment and the6D/Task Saltelli N128/1024Task/3072total pipeline,development441/independent882/4395initial budget,98 common scenarios/Task across C conditions,Task mini-batch MLP,0/3/1 information barrier,1000/1/100 property combinations,8-start Adam lr.03/max50 with[0,1] normalization and same action domains/settings. These pipeline/sensor parts are NOT implemented or executed by B3–B5. No unmeasured actual truth may enter action selection.

User explicitly confirmed on2026-11-03: the grip-force research action is the SUM of the two fingers' contact normal forces, in N. Lift.3–2N and Insertion.3–3N are bilateral totals, not per-finger values and not position-actuator outputs. Active research config/CLI now enforce sum. This resolves the earlier pending question. The virtual k_eff compression protocol separately records per-face compression force; it is not silently doubled by the task-action convention.


## Explicit user decision 2026-11-03 — softer stiffness prior

User-confirmed; supersedes the earlier0.1N/mm lower bound: independent uniform physical domains are mass10–200g, effective stiffness0.01–1.0N/mm, table friction0.1–1.0. Gripper friction remains the controlled value0.5. The representative material-change request targets k_eff0.01N/mm and table friction1.0 while preserving each saved task's mass, geometry, action, actual timestep and controller. k_eff is mapped through the existing virtual compression calibration, not assigned directly to Young's modulus. No change to action domains, scores or permission to collect Saltelli/training/evaluation datasets.

</details>
