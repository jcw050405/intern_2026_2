# 원래 행동변수를 유지한 파지 기반 Insertion 검증 — 2026-10-22

**결론: 세 행동 입력·수직 파지 삽입 실행기와 원시 관측을 구현했고, 27mm 개발 슬롯에 대한 기하 경로를 찾았다. 그러나 검증한 조건에서 물리적으로 유효한 15mm 삽입 성공은 확인하지 못했다. 물성별/Sobol 단계로 넘어갈 수 없다.**

원본 접촉 조건은 파지·운반 중 실패했다. 별도 패드 접촉 진단에서는 파지·운반과 수직 삽입이 실행됐지만, 기존 슬롯 접촉에서는 과도한 관통이 발생했다. 더 단단한 슬롯 접촉 진단은 .5/.25ms 및0°에서 tetrahedron 뒤집힘으로 중단됐다. raw 깊이 crossing, 내부 정점 존재, 실행 종료를 유효한 성공으로 올리지 않았다.

## 1. 연구 의도와 승인 상태

제공된 Notion 두 페이지에 실제 접근했다. 첫 페이지는2026-09-17 Grasp/Push/Drag·4물성 문서이며, 변경 페이지(편집일2026-10-08)에 **pre-compression / grasp height / insertion tilt angle**이 명시돼 있다.

- [원래 Notion](https://app.notion.com/p/3de54761e06f8029ad8fe2264409b8b3)
- [변경 Notion](https://app.notion.com/p/3f254761e06f8007b40ded4a74dceafe)
- 로컬 `docs/RESEARCH_DECISIONS.md`와 원본 통합 연구계획에서는 깊이15mm, 삽입/닫힘 목표 각10mm/s가 승인된 값이다.

로컬 문서의 effort 변수 방향과 이번 명시적 사용자 지시가 다른 부분은 **이번 작업의 사용자 지시를 우선**했다. 연구 결정 원문을 덮어쓰지 않았다. 수평 압입 Task는 채택하지 않았다. Notion에 적힌 다른 머신의 센서/실물 결과는 이 desktop에서 검증한 사실로 승격하지 않았다. 선택한20/25%·.95H0·0/5°는 개발 조건이며 연구 전체 범위 승인이 아니다. .95H0와25%는 과거 잠정 높이/압축 예시 범위를 넘어선 상단 파지 개발 후보이므로 본 연구 범위로 자동 확정하지 않는다. 최종 점수 J_Insertion와 research_success는 모두null이다.

## 2. 기존 실패 원인의 활용

기존 `insertion_minimal_20261020T160502` 및 `grasp_cause_20261017T224441`을 재사용했다. 과거 실험을 다시 실행하지 않았다.

- 이전42mm 실행은 물체가 잠시 이륙했다가 되돌아온 뒤6.16s에 기하 접촉까지 소멸한 사례다. 기존 저장 표본의 최대 node-bottom은2.643mm, 테이블 접촉 없는 표본 구간 약5.58–5.90s였다. "테이블에 남았다"는 종료 요약을 계속 지지됐다는 뜻으로 사용하지 않는다.
- 당시 무게.2943N 대비 접촉 지지 상한은5.70s .29175N,5.90s .26032N,6.14s .03349N으로 감소했다.6.15s에는 형상 접촉이 있어도 적용 normal force0이었다. 유한 패드 접촉영역 이탈과 relative slip이 관여하며 actuator saturation 증거는 없었다.
- 기존27mm 후보는 원래 파지 자세의 손가락 외곽 약37mm, 낮게 돌출된 패드 때문에 간섭했다. 높이만 .70–.85H0로 바꾼 고정 자세에서는 해결되지 않았다.
- 기존 Lift도 접촉 compliance/regularization, 상대 이동, 자세 추종·soft finger coupling 문제가 남아 있다. 이를 해결된 것으로 취급하지 않는다.

## 3. 새 기하 구조: 로봇·물체 형상 그대로

현재 distal box(각 손가락 collision_0)의 전체 크기는24×30×5mm, 뒤쪽 box는30×30×5mm다. 로봇/물체 형상을 수정하거나 충돌을 끄지 않았다.

고정 setup으로 손가락을 수직에 가깝게 정렬하고 **앞쪽 패드 중심을 물체 x 중심에 맞췄다**. 원래처럼 두 패드 구간 경계에 걸쳐 잡는 배치를 그대로 쓰지 않았다. 이는 별도 도구나 재파지가 아니라 기존 패드로 상단을 잡는 개발 위치다. 선택하는 세 입력은 여전히 압축·높이·기울기이며, 고정 setup의 전후 정렬을 추가 연구 변수로 확정하지 않았다.

명목 .95H0=28.5mm 패드 기준 높이에서:

- distal pad의 최저점보다 아래로 노출되는 물체 길이: **16.5mm**.
- distal contact face와 변형 전 물체의 명목 겹침: **30×13.5=405mm²/손가락**.
- 뒤쪽 pad는 물체 중심보다 약30mm 뒤에 있어 명목 접촉 면적0(경계 접촉)이다. 하지만 그 뒤쪽 pad는15mm 삽입 경로에서 긴 벽에 부딪힐 수 있다.
- 위 면적은 **명목 형상 교집합**이지 실제 압력 접촉 면적 또는 실물 측정치가 아니다. MuJoCo의 이산 contact count를 면적으로 환산하지 않았다. 접촉점·힘·분포를 원시 저장한다.

이를 위해 단순한 두 평행 벽의 **길이를80→28mm**로 한 개발 후보를 검사했다. 간극27mm, 벽 두께5mm, cavity20mm와 받침을 유지했다. relief cut/외부 파지 장치/물체 지지는 추가하지 않았다. 명목30mm 물체의 중앙28mm를 제한하는 열린 양끝 구조이므로, 전체30mm 길이가 닫힌 홈 안에 들어간다고 표현하지 않는다. 변형으로 x폭이 늘면 끝부분 돌출도 달라진다. 최종 fixture 승인값이 아니다.

| 명목 실제-collider FK 검사 | 결과 |
|---|---|
| 높이 .95H0,0°, 긴80mm 벽 | 뒤쪽 pad 간섭, 최저 signed distance **−1.500mm** |
| 높이 .95H0,0°,28mm 벽 | 통과, 최소 로봇–fixture 거리 **1.002mm** |
| 높이 .95H0,5°,28mm 벽 | 통과, 최소 거리 **1.512mm** |
| 높이 .85H0,5°,28mm 벽 | distal pad 간섭, 최저 거리 **−1.475mm** |

전체 로봇 collision mesh/box/capsule을 `mj_geomDistance`로 검사했고 자체 충돌과 테이블도 확인했다. bounding box만으로 가능 판정하지 않았다. 경로 표본 간격≤1mm/1°이며 연속 충돌 보장은 아니다. 초기 표의 source는 `geometry_summary_v3.json`; 수정된 실제 실행의 nominal/actual-start path gate도 실행 폴더에 보존했다.

초기 구현의 정적 경로 여유가 실제 servo tracking을 보장하지 않아 실제 로봇–테이블 접촉이 발생했다. 이를 guard로 중단하고 **열린 그리퍼20mm 선상승 후 재정렬·접근**으로 경로를 수정했다. 이후 clean 실행에서는 관측된 실제 로봇–테이블/fixture 접촉이0이었다.

최종 가까운 장면은 입구[.510,.0014,.375]m, 받침 상면.355m이며 목표 node-bottom.360m는 받침보다5mm 위다. 기존 초기 물체 중심[.470,.0014,.3655]m에서 들어 올려 약40mm를 운반한다. 원래 far fixture의90mm 운반·50mm 상승 대신, 입구를10mm 낮추고 상승 명령40mm를 사용했다. 평행 벽/받침 배치 조정이며 수평으로 밀어 삽입하는 동작이 아니다. 운반 전후 실제 물체 collision 바닥이 입구 위에 있어야 하는 guard도 추가했다.

## 4. 구현 파일과 입력·관측 정의

기존 Lift/Push/Insertion/shared 모듈은 수정하지 않고 다음을 추가했다.

- `minimal_scene/grasp_insertion_geometry.py`: 세 행동 validate, gap 변환, actual shape 기반 IK/경로/충돌 gate, 앞패드 파지 목표, 실제 닫힘축 회전, 수직 운반 여유.
- `minimal_scene/grasp_insertion_observation.py`: 기존 InsertionObserver 확장. 명령/실제 압축, force-weighted contact height, signed tilt, 상대 이동 및 sidewall node overlap.
- `minimal_scene/grasp_insertion_task.py`: 정착→선상승→접근→닫힘/정착→들기→운반→기울기→정렬→수직 삽입→유지/종료. 원본 접촉 default 및 **명시적 별도 contact diagnostic** 기능.
- `minimal_scene/config/grasp_insertion_development.json`: 원본 접촉을 유지하는 개발 기준선. 진단 설정을 기본값에 넣지 않았다.
- `minimal_scene/test_grasp_insertion.py`: 새18개 테스트. 기존38개와 합계56개.

세 입력은 독립적이다.

1. `precompression_fraction=c`: gap 명령 `30mm×(1−c)`.20%=24mm,25%=22.5mm. 실제 물체 압축률을 강제로 맞추지 않는다. 전체 closing-axis 폭과 material-tagged 상부 grasp-band 폭을 별도로 기록한다. 하부가 팽창하면 전체 압축률은 음수일 수도 있다.
2. `grasp_height_ratio_H0`: 정착된 물체 node-bottom 위 `.03×ratio`에 nominal distal pad 기준 중심을 명령한다. 실제 force-weighted contact centroid는 부분 접촉·변형 때문에 다르다. 예를 들어 진단의 명령28.5mm 대비 실제 초기 centroid 약19.86mm였다. **실제 접촉 중심28.5mm를 달성했다고 주장하지 않는다.** 향후 연구 행동 높이 좌표를 동결할 때 이 차이를 반영해야 한다.
3. `insertion_tilt_deg`: 측정한 gripper closing-axis line을 양의 world-y 방향으로 정규화해 회전하고, 물체 중심을 pivot으로 한다. grasp 기준 자세에 대한 절대 목표를 alignment/insertion까지 유지한다. 실제 물체·그리퍼 각도는 별도 기록한다.

현재 그리퍼는 **위치 서보**다. effort 제어라고 표현하지 않는다. 기존 개발 장면의 kp/force limit와 soft finger equality를 유지했다. 새 fixture와 독립 입력 외에 물체 질량30g, E10kPa, 감쇠, 마찰, solver/integrator/impratio 및 actuator gain은 원본 기준선과 동일함을 컴파일 모델에서 검증했다.

기록은 action/scene config, XML, model, source/config/robot hashes, 환경/seed 없음, initial/final integration state, command path/gate, events, metrics, contacts와 full trajectory를 포함한다. 상태는t, 적용 힘/actuator는t−dt로 구분했다. 실제 contact height는 적용 접촉 위치와 해당 pre-step node-bottom으로 비교한다. normal/tangent/μ/solref/solimp/contact frame/side 출처를 보존했다. raw 데이터를 덮어쓰지 않았다.

깊이는 mouth z−node z이며 **finite aperture 내부 정점의 leading depth**와 단순 입구 평면 깊이를 구분한다. 현재 정의는 전체 면/체적 삽입률이 아니다. actual geometry, deformation RMS, tetra volume ratio/inversion, sidewall node overlap, applied contact penetration을 함께 저장한다. node overlap0만으로 요소·면 관통이 없다고 판정하지 않는다.

## 5. 실제 실행: 총10회, 새 Insertion8 + 기존 회귀2

| 실행 | 조건/목적 | 결과 |
|---|---|---|
| transport_a | 원본 접촉,20%,.95H0,5°,far 배치, 초기 코드 | 상승 중 접촉 소멸8.55s. 초기 실제 table contact도 뒤늦게 확인되어 clean 파지 검증으로 사용하지 않음 |
| transport_b | 원본 접촉,25%,near 배치, 충돌 guard 추가 | 접근 중 table contact .6835s에 중단 |
| transport_c | 같은25%/near, 선상승 경로 수정 | clean 상승 후 운반 중 양쪽 접촉 상실10.954s |
| diagnostic_full_a | **패드만** solref .005/1 비교, 원래 슬롯 .02/1 | raw15mm crossing 후 종료16.164mm. 그러나 최대4.110mm 관통으로 유효 성공 미인정. 기울기 명령 취소 버그도 발견 |
| diagnostic_full_b | 명령 유지 수정 + **패드/슬롯** solref .005/1 | 5°/.5ms, 깊이12.213mm에서 요소 뒤집힘 |
| diagnostic_repeat | 같은 최종5°/.5ms | 실패 시점·모든 저장 trajectory 배열까지 정확히 동일 |
| diagnostic_dt025 | 같은 최종5°/.25ms | 깊이10.821mm에서 요소 뒤집힘 |
| diagnostic_upright | 같은 진단, tilt만0° | 깊이8.433mm에서 요소 뒤집힘 |
| Lift / Push 회귀 | 기존 파일 그대로 각각1회 | 이전 trajectory의 모든 배열과 정확히 일치 |

원본 조건에서 material/mu/gain을 높이는 변경은 하지 않았다.25%는 행동 입력의 개발 후보다. 첫 .20→.25 조건에는 배치 변화와 경로 수정도 있어 단일 효과 비교로 해석하지 않는다. 초기 목표8회에서 관통 진단과 마지막0° 대조 근거로10회까지 수행했고 종료했다. 전체 조합 sweep이나 mesh 변경은 하지 않았다.

### 별도 접촉 진단의 범위

원본 pad/table/slot solref는.02/1이다. 필요성이 확인된 뒤 latest user가 허용한 **별도 generated model**에서 pad .005/1, 이후 slot .005/1을 비교했다. table은 그대로이며 재료 E/감쇠·μ·gain·solver는 바꾸지 않았다. positive solref 시간상수는 정상 compliance와 접선 regularization을 함께 바꾸므로 stiffness 하나의 독립 효과라고 해석하지 않는다. 실제 패드/벽의 교정값도 아니다. 원본 MJCF·기존 연구 모델·기본 config에 영구 적용하지 않았다.

## 6. 정량 결과와 원인 분리

### 파지·운반

원본 접촉의 clean transport_c는 실제 grasp-band 압축 약9.234%, 초기 지지 상한.5880N이었지만 운반 중 normal force와 유효 지지가 감소했다. 최종 한쪽 raw contact가0이어서 중단했다. 최대 applied penetration3.224mm도 남았다. 두 손가락 접촉이 처음 있었다는 사실이나 큰 초기 지지 상한만으로 파지 유지가 증명되지 않는다.

패드-only 진단에서는 초기 grasp-band 압축 약15.402%, 실제 contact centroid 약19.860mm였고 파지·운반이 유지됐다. 물성/gain을 바꾸지 않아도 접촉 설정이 결과에 영향을 준다는 추가 증거지만, 실물 정확성은 미검증이다. 실제 접촉 면적은 이산 contact 로그만으로 확정할 수 없다.

### 실제 삽입·변형·접촉

| 관측 | pad만 진단(버그 수정 전) | pad+slot 진단5°/.5ms | 같은5°/.25ms | 같은0°/.5ms |
|---|---:|---:|---:|---:|
| 마지막 내부 선단 깊이 |16.164mm|12.213mm|10.821mm|8.433mm|
| 최대 applied 관통 |4.110mm|1.196mm|.765mm|1.231mm|
| 최대 관측 변형 RMS |2.547mm|3.000mm|3.185mm|3.133mm|
| 마지막 관측 뒤집힌 tetra 수 |0|7|2|1|
| 최소 관측 volume ratio |.1522|−.06750|−.001726|−.01505|
| 종료 실제 물체 tilt |.823°|3.921°|2.043°|−.750°|
| 종료 실제 gripper world-y tilt |2.331°|4.420°|4.456°|−.126°|

수치적으로 유한하고 경고가0이어도 뒤집힌 요소는 유효한 변형이 아니다. raw15mm에 도달한 pad-only 조건도 material node가 벽 내부에 최대4.094mm 들어가므로 정상 삽입으로 인정하지 않는다(벽 두께5mm). 더 단단한 slot과 기울기 명령 수정은 동시에 적용돼 두 효과를 하나로 귀속하지 않는다.

최종5°/.5ms의 벽 normal force 표본 최대는 좌/우 약.653/.639N이었다. .25ms는 .667/.646N이다. 접촉 조건과 하중을 기록한 simulator 출력이며 교정된 실물 힘이 아니다. 첫 뒤집힘의 최저 volume-ratio 요소 중심은 대략[.49977,.01361,.37550]m로 **입구 모서리 부근**이다.0°에서도 뒤집혀5° 선접촉만의 문제로 단정할 수 없다.

### timestep·재현성

.5→.25ms에서도 같은 정성적 요소 뒤집힘이 발생했다. 중단 시각16.190→16.320s, 마지막 깊이는1.392mm 차이였다. **수렴했다고 판단하지 않는다.** dt를 줄이기만 하면 유효 삽입이 된다는 근거가 없다. 동일 .5ms 반복은 수치 실패까지 bitwise 재현됐다. 이는 정확한 물리라는 뜻이 아니다.

inversion/deformation 상세 확인은 약10ms 및 사건/단계 경계 표본이다. 모든 중간 step의 inversion을 검사했다고 주장하지 않는다. 실제 robot-fixture/table contact guard는 매 step 검사한다. contact/depth/relative-motion raw 자료가 있어 이후 평가 정의를 다시 적용할 수 있지만, 잘못된 물리 결과를 점수 데이터로 쓰지 않는다.

## 7. 코드 오류와 수정 검증

- 새 정적 IK의 완전 upright target에서 손목 특이점이 나타났다. SVD 최저 singular value~1e-9, lateral 잔차~12μm를 확인했다. numerical pose 기준을 위치20μm/각10μrad로 분리하고 실제 잔차를 기록했다. 연구 성공 허용오차나 물리 설정 변경이 아니다.
- 초기 정적 경로만으로 실제 테이블 간섭을 막지 못했다. runtime table guard 추가와 열린 그리퍼 선상승으로 수정했다. 초기 원시 결과는 보존했다.
- 양쪽 접촉을 처음에만 확인하던 부분을 수정해 운반/삽입 중 bilateral-contact 부재와 total-contact 부재를 구분해 중단한다. 지속시간 기반 최종 연구 파지상실 기준은 미확정이다.
- 실제 닫힘축 대신 world-y만 쓰던 초기 tilt를 측정 축으로 수정하고 기록했다.
- measured pose로 다음 단계 명령을 갱신하면서 남은 tilt 명령이 취소되는 오류를 수정했다. grasp reference의 절대 Rtilt를 align/insert까지 유지한다. 실제 물체 각도가 명령과 같다고 가정하지 않는다.
- 직접 실행용 테스트 entry point를 끝으로 이동하고 IK rotation 잔차 assertion도 추가했다.

각 변경은 실패 테스트/RED 로그 후 GREEN으로 확인했다. 최종 **56개 빠른 테스트 통과**(새18,기존38). 독립 정적 검토1회 수행, 검토자는 테스트/물리 실행/파일 변경을 하지 않았다. 자세 고정/weld, gain 증가, 마찰/질량/Young 변경, collision disable, live-state 순간이동은 하지 않았다.

## 8. 실제 PiPER 가능성과 남은 한계

로컬 모델 관절 범위(J1약±150°,J2약0–180°,J3약−155–0°,J4약±105°,J5약±70°,J6약±180°; finger slide 각35mm) 내에서 경로를 계산했다. 실제 sampled joint 범위/출력은 analysis.json에 기록했다. 그러나 실물 gripper collision 형상·pad 재질·force scaling·허용 속도·카메라 state 추정은 검증하지 못했다. 시뮬레이터가 보는 full flex geometry를 실물에서 그대로 얻을 수 있다고 가정하지 않는다.

가능성: 기존 두 손가락/30mm 물체와 단순 평행 벽만으로 nominal 수직 삽입 경로를 구성할 수 있다. 그리퍼/물체 형상이나 행동변수를 제거해야 하는 구조적 필연성은 발견되지 않았다.

미해결: 원본 접촉에서 운반 실패, 큰 soft contact 관통, stiff diagnostic에서 입구 요소 뒤집힘, 수렴 미확인이다. 현재4×4×4 격자의 nominal 간격10mm는 입구 접촉과 큰 변형을 충분히 분해한다고 검증되지 않았다. 정확한 원인을 mesh 해상도/요소 모델/접촉 compliance 중 하나로 단정하지 않는다. 물체의 참 k_eff를 E에 직접 대입하는 대응도 아직 없다.

## 9. 후속 결정과 종료

**원본 물리 모델에서 검증된 성공 조건은0개다.** 코드의 raw-depth completed1회는 유효한 연구 성공이 아니다. 이번 bounded 검증을 종료하고 파지 기반 연구 방향과 세 입력은 유지한다. 수평 Task·새 도구·파지 장치로 바꾸지 않았다.

다음 단계는 입구 접촉만 분리해 contact/mesh/timestep 수렴성과 실물 pad·벽 compliance를 검증하는 것이다. diagnostic solref를 영구 채택하거나 새 mesh/fixture 수치를 연구 조건으로 동결하기 전 근거와 영향을 검토해야 한다. 이번에는 mesh refinement나 모델 핵심 변경을 하지 않았다. 28mm fixture와 .95H0/25% 개발 후보를 연구 최종 조건으로 확정하지 않았다.

후속 물성별/Sobol 생성은 **보류**해야 한다. 모든 조건에서 invalid한 점수를 만들어 강성 순위나C0/C1/C2 성능을 주장할 수 없다. 재사용 가능한 기반은 세 독립 입력, full-pose IK/collision gate, 원본/진단 분리, 명령/측정 분리, 파지/접촉/변형/수치실패 기록 및 provenance다. 기존 Lift retention/Push penetration 문제도 여전히 남아 있다.

재현 예시(출력은 반드시 새 폴더; 현재 기본 원본 접촉은 실패 기준선):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/grasp_insertion_task.py --output validation/NEW_GRASP_INSERTION
```

진단은 이 폴더의 `diagnostic_contact.json`, `diagnostic_contacts_b.json`, `diagnostic_upright.json`을 명시해야 하며 실물/연구 채택 설정이 아니다. 검증10회 종료 후 추가 실행하지 않았다.

근거: `notion_sources.json`, `PLAN.md`, `geometry*`, `source_v1`–`source_v5`, `all_executions.json`, `analysis.json`, `verification.json`, `tests_final.log`, RED/GREEN 로그 및 각 실행의 전체 원시 기록. wall time은 기록/병렬 검증을 포함하며 성능 벤치마크가 아니다.
