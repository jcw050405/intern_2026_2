# PiPER 파지 유지 및 접촉 모델 원인 분석

상태: **승인된 원인 분리 진단 완료 / 영구 물리 설정 변경 없음 / Lift 물리 검증 미완료**.
Run-ID: `grasp_cause_20261017T224441`, simulation desktop, 기존 MuJoCo **3.13.0**.

## 결론

현재 하강은 **로봇 자세의 정착·추종 오차와 물체–패드 상대 미끄러짐이 함께 만든 현상**이다. 상대 미끄러짐에는 soft friction의 regularization, 줄어드는 normal force 및 유한 패드의 접촉 위치 변화가 강하게 관여한다. 그리퍼 position servo와 손가락 간 soft equality도 명령 폭보다 큰 실제 간격을 만들어 파지력 여유를 제한한다. actuator 출력 포화나 flex의 수치적 붕괴가 주원인이라는 증거는 관찰되지 않았다.

처음부터 항상 μFn이 부족했던 것은 아니다. 초기에는 수직 지지 상한이 무게보다 컸는데도 미세 미끄러짐이 있었고, 후기에는 normal force·접촉 상태 변화와 함께 마찰 한계에 도달했다. 이상적인 자세 고정만으로 해결되지 않으며, 마찰계수를 늘리지 않고 friction regularization만 달리해도 상대 이동이 크게 달라졌다. 이는 **현재 모델의 접촉·제어 민감도에 대한 인과 증거**이며 실물 PiPER에서의 정확한 기여 비율은 아니다.

## 1. 재사용·실행 범위

- 이전 `physics_20261017T222101/REPORT.md`, `verification.json`, `docs/PHYSICS_VALIDATION_2026-10-17.md`와 기존 0.5/0.25 ms 데이터를 재사용했다. 새 GPU/CPU 성능 벤치마크는 하지 않았다.
- 이전 **1 ms** 결과의 중심 하강 17.710 mm, pad 하강 6.298 mm, 상대 이동 기여 12.093 mm와 이번 **0.5 ms** 진단값을 구별한다. 기존 0.5/0.25 ms hold 바닥 차이는 0.280605 mm였다. 이번 조건의 timestep은 모두 0.5 ms다.
- 원래 연구 코드와 로봇 모델, 기존 데이터·이전 검증 자료, 가상환경을 보존했다. 신규 코드와 결과는 이 디렉터리에만 있다. 프로젝트 현황 문서의 승인된 추가 기록은 별도 백업·diff·해시로 추적한다.
- **17회 시도: 15회 완료, 2회 엔진 미지원.** 두 전체 episode는 원래 reference와 접촉 설정을 시작부터 바꾼 진단이다. 나머지는 저장된 lift 종료 상태에서 이어 실행한 4초 hold다. solver 오류가 발생한 두 조건은 첫 step에서 거부됐다. 상한 20회 이내에서 종료했으며 추가 sweep은 없다.
- 재료 질량 30 g, bulk elasticity/강성·damping, μ=0.5, actuator gain 및 force/control limit는 고정했다. 연구 Task 전체 구현·성공률 평가·Sobol은 하지 않았다. 접촉·coupling·solver 변경은 조건별 진단 모델에만 있다.

## 2. 재현성과 힘 측정 검산

기존 수정본 Grasp controller를 한 번 재사용하여 0.5 ms 전체 reference를 실행했다. close/lift/hold 종료 qpos/qvel/ctrl/flex vertices는 이전 저장 결과와 **정확히 동일**했다. 이번에는 시간, ctrl, warmstart 등을 포함한 `mjSTATE_INTEGRATION`을 close/lift/hold에서 저장했다. lift 상태에서 원래 hold를 재개한 결과는 uninterrupted 실행과 **최종 전체 integration state까지 정확히 동일**했다. 따라서 재시작으로 인한 오차를 조건 효과로 잘못 해석하지 않았다.

접촉 측정은 canonical `contact.geom/flex/elem/vert`를 사용한다. `mj_contactForce`의 contact-frame force를 frame의 전치로 world에 변환하며, flex가 side 0이면 부호를 반전한다. 양쪽 손가락의 collision_0/1을 모두 포함한다. 공식 API는 출력이 contact frame임을 명시한다. [MuJoCo API](https://mujoco.readthedocs.io/en/stable/APIreference/APIfunctions.html#mj-contactforce)

- 변환한 flex contact force 합과 flex DOF `qfrc_constraint` 합의 최대 차이: 모든 완료 조건에서 **5.855×10⁻¹⁶ N** 이하.
- 질량 가중 Δvelocity/dt와 contact+gravity를 비교한 최대 운동량 balance residual: 기준 hold **4.658×10⁻⁵ N**, 전체 조건 **3.069×10⁻⁴ N**(무게의 약 0.104%). 완전히 0이라고 주장하지 않으며 이산 flex integration의 잔차를 함께 남겼다.
- 힘·contact-frame 상대속도는 적용된 step의 `time_force_s=t−dt`, 갱신 geometry는 `time_state_s=t`로 구분한다. 상대 접촉속도는 해당 constraint의 `efc_vel`에서 읽고, 힘이 있는 접촉의 normal-force 가중 평균도 기록했다. force와 geometry의 시점을 섞어 현재 접촉력이라고 부르지 않았다.
- 접촉의 `Ft·v_pre`는 대부분 음수지만 일부 양수인 표본도 있다. 이 값은 pre-step 속도로 계산한 순간 지표이며 한 step의 실제 일이나 물리적 수동성 검증으로 해석하지 않는다.

현재 table 상면은 world z=0.350 m, flex radius는 0.300 mm다. 기존 보정된 clearance 정의를 유지한다. geometry·contact 상세 기록은 통상 10 ms와 phase 끝이며, 최대 applied penetration은 모든 step에서 집계했다. 경고는 누적 카운터다.

## 3. 실제 접촉과 지지력

### 기준 0.5 ms의 상태 변화

| 지표 | close 끝, table 위 | lift 끝 | hold 끝 |
|---|---:|---:|---:|
| 바닥 clearance | −0.329128 mm | 49.950575 mm | 38.793872 mm |
| finger7 normal force 합 | 0.426490 N | 0.347432 N | 0.300535 N |
| finger8 normal force 합 | 0.387656 N | 0.347905 N | 0.301647 N |
| normal force의 world-z 기여 | −0.006968 N | −0.005988 N | −0.007415 N |
| tangential force의 world-z 기여 | −0.030056 N | +0.299678 N | +0.300927 N |
| 낙관적 수직 지지 상한 | 0.400029 N | 0.341634 N | **0.293618 N** |
| normal-force 가중 접촉 접선속도 | 0.240912 mm/s | 0.652665 mm/s | **9.568156 mm/s** |

물체 무게는 **0.294300 N**이다. normal force는 대체로 수평이고 일부 모서리 접촉은 수직으로 아래를 향하므로 μ×normal 합을 그대로 수직 지지력이라 부르면 안 된다. 각 contact normal의 world-z 성분 n_z를 사용해 상한을 `Σ Fn[n_z + μ√(1−n_z²)]`로 계산했다. 현재 접선 마찰은 등방성 condim=3이다. 이는 **현재 normal force를 고정하고 접촉별 최대 수직 마찰을 동시에 허용한 상한**이다. 모멘트 평형·접촉 간 결합을 무시하므로 상한이 mg보다 크다고 안정 파지가 보장되지는 않는다.

hold 종료 실제 수직 지지력은 **0.293512 N**, 상한/mg는 **0.997684**였다. 모든 힘 있는 손가락 접촉이 Ft/(μFn)≥0.99였으며 terminal slip은 빠르다. 반면 0.5~1초 구간에서는 상한 평균 **0.340133 N**, 접선속도 평균 **0.663561 mm/s**, 포화 접촉의 normal-force 가중 비중은 **20.1%**였다. 즉 초기의 느린 이동을 이미 전체 접촉이 Coulomb 한계라서 생긴 자유 낙하로 설명할 수 없다. 마지막 1초에는 평균 속도가 **3.535559 mm/s**, 포화 비중이 **66.4%**로 커졌다.

기준 hold의 기록된 최소 접촉 개수는 finger7 **22**, finger8 **27**로 접촉이 계속됐다. 하지만 실제 패드 좌표에서 추적한 접촉 인접 material vertex의 접선 이동 중앙값은 네 pad box에서 **5.61~5.87 mm**였다. 단순 world 중심 이동이나 변형만을 미끄러짐으로 오인한 것이 아니다. 일부 표식은 유한 패드의 면 footprint를 벗어났다. 이 표식은 초기 broad-face 접촉의 tetra에서 가장 가까운 동일 material vertex를 추적한 것으로, 이동하는 접촉점 자체를 동일 물질점이라고 가정하지 않는다. footprint 통과도 그 점의 접촉 유지 판정은 아니다.

close 끝에는 아직 table이 지지하므로 파지 접촉력의 존재만으로 공중에서의 하중 지탱을 판단하면 안 된다. 이후 기하학적·탄성 정착과 접촉 위치 변화로 normal force가 줄어든다. 현재 bulk 모델은 elastic + Rayleigh damping이며, 이 현상을 실물 재료의 점탄성 creep이 확인된 것으로 해석하지 않는다.

## 4. 관절·그리퍼 추종

기준 hold에서 wrist는 **432.930138 → 430.917486 mm**로 2.012652 mm 하강했다. pad 중점은 **420.168319 → 413.859680 mm**로 6.308638 mm 하강했고, 손목 회전 변화는 약 2.06°다. pad는 손목에서 떨어져 있어 자세 변화가 높이를 증폭한다.

중심의 변화는 `C=P+Rr`로 정확히 분해된다.

`−11.442899 = −6.308638 (pad 병진) +0.682737 (회전 lever) −5.816998 (상대 이동)` mm.

바닥은 **11.156703 mm** 내려갔으며 중심과의 차이는 형상·회전 변화다. 이 분해는 측정된 운동학적 기여이며 서로 독립인 물리 원인 비율은 아니다.

| 관절 | lift 끝 q−ctrl | hold 끝 q−ctrl |
|---|---:|---:|
| joint2 | −0.002253 rad | +0.001729 rad |
| joint3 | +0.011121 rad | +0.001644 rad |
| joint5 | **−0.036598 rad** | **+0.004969 rad** |

모든 body는 기존 gravcomp=1이다. 팔 자체 중력 미보상만으로 설명할 수 없으며, 외부 물체 하중, 유한 PD servo, 동작 종료 시 속도·자세 정착, 기존 joint frictionloss=0.3의 조합을 고려해야 한다. joint frictionloss의 개별 기여나 실물 정확성은 이번에 따로 보정하지 않았다.

전체 reference의 기록된 hold arm actuator 출력 최대는 **0.416 N·m**, gripper는 약 **0.701 N**로 기존 제한 ±100 N·m / ±10 N보다 훨씬 작았다. 기록된 표본에서 saturation과 ctrl 범위 이탈은 없었다. 출력·tracking 값은 10 ms 수준 표본이므로 모든 중간 step의 출력 최대라고 부르지 않는다. 위치 오차가 있다는 사실과 출력 포화는 다른 문제다.

### 손가락 coupling이 만드는 추가 폭 오차

기준 종료 값은 command u=13.500000 mm, q7=13.802786 mm, q8=−14.350584 mm다. 실제 gap=**28.153370 mm**이며 command 2u=27 mm와 다르다.

`gap−2u = 2(q7−u) −(q7+q8) = 0.605572 +0.547799 = 1.153370 mm`.

첫 항은 position servo compliance, 두 번째는 명시된 `q8=−q7` equality의 유한 stiffness 때문에 생기는 오차다. 초기 lift에서도 equality 오차는 −0.593481 mm였다. 이 coupling은 기존 Menagerie의 soft equality 설정(solref .02/1, solimp .9/.95/.001/.5/2)을 그대로 사용한다. 구현 오타로 단정할 수 없으나 이상적인 기계적 대칭 연결로 해석하면 잘못이다.

actuator 하나가 joint7을 구동하고 joint8은 equality로 연결된다. 종료 gripper actuator 출력은 약 −0.605597 N이고, 두 손가락 contact load를 축약한 Q7−Q8은 약 +0.605160 N이다. **actuator 출력 전체를 한쪽 pad normal force 또는 실물 파지력이라고 간주하면 안 된다.**

coupling solref만 .005/1로 바꾼 별도 hold에서는 coupling 오차 크기가 **0.064187 mm**, 실제 gap은 **27.817445 mm**가 됐고 바닥 하강은 **8.121579 mm**였다. 원래 11.156703 mm보다 줄지만 없어지지 않는다. 원본 actuator gain·마찰·재료는 그대로다. 이는 coupling compliance의 기여 증거이며 실물에 맞는 값의 확정이 아니다.

## 5. 자세 고정으로 분리한 기여

추가 equality나 고gain으로 고정한 것이 아니라 선택한 robot joint를 제거하고 lift 종료의 측정된 body 상대 pose를 XML에 구워 **완전히 welded**한 별도 장치 모델이다. 나머지 관절·물체의 위치·속도는 보존한다. 모델 간 네 pad 위치·자세와 flex geometry가 초기 시각에 일치함을 테스트했다. robot DOF 제거로 관성·접촉 effective mass와 반력이 달라지고, 고정되는 관절 속도는 제거되므로 실현 가능한 PiPER 동작이나 단순 기여율로 해석하면 안 된다.

| 4초 hold 조건 | 바닥 하강 | pad 높이 변화 | 중심 상대 이동의 world-z 기여 |
|---|---:|---:|---:|
| 기존 제어 | **11.156703 mm** | −6.308638 mm | −5.816998 mm |
| 팔 6축 고정, 그리퍼 동적 | **3.427191 mm** | 약 0 mm | −3.459512 mm |
| 그리퍼 2축 고정, 팔 동적 | **46.711953 mm** | −6.152296 mm | −40.457084 mm |
| 팔·그리퍼 모두 고정 | **7.574676 mm** | 0 mm | −7.774357 mm |

팔을 고정해도 상대 미끄러짐이 남는다. 그리퍼를 lift 시점의 **측정된 폭 28.293993 mm**에 고정한 조건은 기존 servo가 이후 접촉 변화에 따라 약 0.141 mm 더 닫히는 동작을 막는다. 이 경우 팔이 움직이는 동안 결국 양쪽 접촉을 잃었다. 그러므로 '그리퍼 위치 고정이면 항상 파지가 좋아진다'는 가정은 틀리며, commanded 27 mm로 순간적으로 닫아 고정한 실험도 아니다. 네 조건의 차이를 더해서 팔/접촉의 원인 비율을 계산할 수 없다.

## 6. Contact compliance·friction solver 민감도

실제 table/pad contact는 geom priority=1에 의해 기본 **solref .02/1, solimp .9/.95/.001/.5/2**를 사용한다. flex에 명시한 .01/1, .95/.99/.0001/.5/2가 자동으로 선택되는 것이 아니다. 이전 관찰을 접촉별 출력으로 다시 확인했다. 이번 변경은 **pad에만** 적용했고 table contact는 그대로 유지했다.

정상 방향 stiffness/damping 효과를 분리하려고 direct solref도 사용했다. 기존 .02/1은 문서의 scaling에서 direct **−2500/−100**과 대응하고 실제 3.13.0의 소형 접촉에서 aref/qacc/force 동등성을 테스트했다. −10000/−100은 stiffness 계수만 4배, −2500/−200은 damping 계수만 2배다. 이는 constraint-space 계수이며 물체 Young's modulus나 보정된 N/m 값이 아니다. elliptic friction 방향에는 spring 항이 없으므로 damping 변경은 접선 regularization에도 영향을 준다. [MuJoCo solver parameters](https://mujoco.readthedocs.io/en/stable/modeling.html#solver-parameters)

| 기존 lift 상태에서 hold만 변경, 팔 동적 | 바닥 하강 | 종료 접촉 접선속도 |
|---|---:|---:|
| 원래 contact | 11.156703 mm | 9.568156 mm/s |
| direct stiffness 계수만 4배 | 9.722206 mm | 1.595864 mm/s |
| direct damping 계수만 2배 | 6.595550 mm | 0.417418 mm/s |
| pad solref .01/1 (두 계수 함께 변화) | 7.143652 mm | 0.508815 mm/s |
| pad solimp만 flex 지정값 | 5.677591 mm | 0.096190 mm/s |
| pad solref/solimp 모두 flex 지정값 | 5.661869 mm | 0.097678 mm/s |
| impratio 10→100만 변경 | 5.679189 mm | 0.121841 mm/s |

모든 행의 μ와 재료, actuator gain은 같다. 반응은 단순 선형·단조가 아니다. 더 큰 수치가 항상 올바르거나 더 좋은 물리 모델이라는 의미가 아니다. pad softness 변경은 normal force, 관통, 형상, 실제 gap과 coupling 하중도 함께 바꾸므로 마찰 효과 하나만의 독립 비교로 보지 않는다.

완전 welded robot에서 다음이 확인됐다.

| 고정 장치 조건 | 바닥 하강 | 중심 상대 이동 | 종료 normal 합 | 종료 slip |
|---|---:|---:|---:|---:|
| 원래 contact | 7.574676 mm | −7.774357 mm | 0.603328 N | 22.297906 mm/s |
| pad solref/solimp 함께 변경 | 0.396254 mm | −0.254324 mm | 1.301774 N | 0.089007 mm/s |
| impratio 100, contact/mu 그대로 | **0.262338 mm** | **−0.240195 mm** | 0.703919 N | 0.112341 mm/s |

고정 장치의 0.5~1초 구간에서 원래 접선속도 평균은 **0.656728 mm/s**, impratio100은 **0.105365 mm/s**였다. 해당 구간 normal force 합은 각각 약 **0.694/0.704 N**로 비슷하다. 초기 transient 이후에도 friction regularization의 영향이 존재한다는 증거다. 원래 모델은 이동·변형·접촉 위치 변화가 누적되면서 normal force와 지지 여유가 더 줄고, 후기에는 빠른 slip으로 넘어간다. impratio100은 이러한 경로도 바꾸므로 terminal force 증가 전체를 직접적인 friction 경도 효과라고만 해석하지 않는다.

공식 문서도 soft elliptic friction의 exact sticking 한계와 impratio의 영향을 설명한다. [Slow slippage](https://mujoco.readthedocs.io/en/stable/modeling.html#preventing-slip)

**NoSlip 실행 불가:** free/welded 두 조건 모두 `FatalError: mj_checkDiscrete: discrete integrator: PGS and noslip not yet supported with flex`로 첫 step에서 거부됐다. 공식 일반 권장사항을 이 장면에 그대로 적용할 수 없다. 엔진을 수정하거나 flex를 제거하거나 integrator를 임의 대체하지 않았다. 이 조건의 처리량·높이 결과는 없다.

### 초기 contact 정착의 영향

hold에서 contact 값을 갑자기 바꾸면 기존 변형 상태에 새 compliance가 작용하는 transient가 생긴다. 이를 확인하기 위해 pad solref/solimp를 **시작부터** 변경한 전체 episode를 하나 추가했다. contact 전 settle/prepose 관절 상태는 원래와 정확히 같았다. close normal force는 약 0.633/0.597 N으로 원래 0.426/0.388 N보다 커졌고, lift 끝 바닥은 **51.305733 mm**, hold 끝은 **45.678466 mm**였다. hold 하강 **5.627268 mm**, 중심 상대 이동 기여 −0.378756 mm로 hold-only 변경의 −0.394771 mm와 비슷한 경향이다. 그러나 초기 변형·도달 높이 자체가 달라지므로 두 경로를 동일 초기 상태 실험이라고 부르지 않는다. 이 결과 역시 50 mm에서 4초 유지 성공이 아니다.

## 7. 관통·형상·수치 한계

기준 hold 최대 applied penetration은 **0.858487 mm**, 관찰된 최소 tetra signed-volume ratio는 **0.965958**이었다. pad 두 설정을 바꾼 hold의 관통은 **0.721282 mm**지만, fixed-pad 두 설정 변경에서는 최소 volume ratio가 **0.946356**으로 더 작았다. 관통 감소와 체적 변형 증가가 동시에 가능하다. 하강이 줄었다고 더 타당한 모델이라는 결론을 내리지 않았다.

완료 15개 조건에서 저장한 상태는 finite, 관찰 tetra 반전 0, 누적 solver warning 0이다. 10 ms 사이의 모든 체적 극값이나 접촉 이벤트를 완전히 관찰한 것은 아니다. 진단별 실제 값은 `analysis.json`과 `comparison.md`에 있다.

이전 0.5/0.25 ms 비교로 기본 비교 timestep을 선택했지만, **이번 변경된 compliance/impratio/coupling 조건 자체의 0.25 ms 수렴성은 측정하지 않았다.** 특히 fixed/impratio100의 0.262 mm를 보정된 정밀도나 잔차 허용치로 확정하면 안 된다. 새 설정은 영구 채택하지 않았다. 실물 패드·coupling·하중 추종·샘플의 힘–변형 및 마찰 자료가 없어 어느 설정이 실물에 맞는지 판정할 수 없다.

## 8. 코드·회귀·보존 기록

신규 파일은 `cause_tools.py`, `run_causes.py`, `analyze_causes.py`, `test_cause_tools.py`, 계획 및 보고서다. 기존 연구 코드의 추가 오타나 측정 오류가 새로 확인된 것은 없다. 이전 scratch-observation 수정은 그대로 재사용했고 원래 controller·연구 XML은 변경하지 않았다. contact priority, soft equality, 유한 position servo의 의미를 명시하는 것이 이번에 필요한 정정이다.

- 도구 구현 전 force 변환/weld 함수 누락으로 테스트 실패를 확인하고 구현 후 통과했다.
- 최종 **6/6 테스트 통과**: force 방향 및 virtual-work 검산, 세 가지 weld의 초기 geometry·flex stiffness/mass·남는 관절/물체 속도 보존, direct-solref 등가성, 이전 측정 시점·회전 table/radius·강체 fit 회귀 3개. `regression_final_v2.log`.
- 재분석에서 기존 replay·restart 정확성, finite 상태, contact force projection, 조건별 bulk stiffness/mass/friction/actuator gain 보존을 assert했다. 원래 elasticity damping 설정도 재사용 모델에서 유지했다.
- 기존 전체 개발 episode 회귀 8개는 이전 통과 결과를 재사용했다. 이번에는 같은 기존 controller의 정확한 replay 및 짧은 hold 검증을 했으며, 8개를 재실행했다고 보고하지 않는다.
- `preserved_hashes.json`은 원본 및 이전 자료 **2,746개**의 기준 hash를 담는다. 승인된 현황 문서 추가 이외의 변경은 금지하고 분석 도구에서 확인한다. 최종 수치는 `verification.json` 참조.
- 현황 문서의 추가 기록 때문에 이전 분석기의 엄격한 전체 문서 hash guard는 현재 파일에서 차이를 검출할 수 있다. 이전 분석기·manifest는 변경하지 않았고, 이번 도구는 백업과 승인된 문서 diff를 함께 검증한다. 기존 simulation 원본과 이전 결과의 변경을 허용한 것은 아니다.
- 난수를 사용하지 않는다. 초기 qpos/qvel/ctrl/time/전체 integration state, effective MJB(hold 조건), 구조 XML, actual contact 파라미터, 설정·버전·명령·원시 CSV/NPZ·실패 trace를 보존했다. hold 조건의 XML은 구조를 나타내며 runtime parameter 변경까지 재현하려면 **effective.mjb와 report.json**을 함께 사용해야 한다.

재분석은 physics step을 실행하지 않는다.

```bash
cd /home/rllab/selective_probing_minimal_sim
OPENBLAS_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B validation/grasp_cause_20261017T224441/analyze_causes.py
```

## 9. 최소 후속 작업

1. **접촉·coupling 의도 확정:** priority가 선택하는 모든 파라미터를 명시하고, 실물 gripper의 연결 강성·pad 형상/재료 및 하중–변형 기준으로 후보를 검증한다. contact solimp나 impratio100을 이번 표만 보고 기본값으로 채택하지 않는다. 접촉 compliance·servo·coupling이 모두 관측 effort–변형 slope에 기여하므로 이를 그대로 물체 k_eff로 간주하지 않는다.
2. **소규모 수치 검증:** 선택한 후보 한두 개에서 0.5/0.25 ms, actual slip/normal force/momentum balance/형상·관통을 비교한다. 임의 mm 허용치를 정하지 말고 실물 측정 해상도와 Task 판정 민감도로 기준을 정한다. NoSlip은 현재 엔진/장면에서 제외한다.
3. **부하 추종과 Lift 종료 조건:** 현재는 명령 wrist 궤적이 끝나면 hold로 전환하며 actual object bottom=50 mm 도달·유지가 보장되지 않는다. 실물 controller가 가능한 범위 안에서 wrist/pad 추종 및 명령–실제 gap/출력 관계를 검증한 뒤, 현재 시각의 물체 바닥·상대 이동을 사용한 Lift 상태 전이를 구현한다. oracle 물성을 action selection에 사용하지 않는다.

영구 물리 파라미터나 로봇 controller의 변경에는 선택 근거·실물 영향·수렴성 증거를 먼저 제시하고 별도 승인을 받는 것이 다음 단계다. 이번에는 원인 분석을 마쳤고 Lift 성공률을 만들기 위한 조정은 하지 않았다.
