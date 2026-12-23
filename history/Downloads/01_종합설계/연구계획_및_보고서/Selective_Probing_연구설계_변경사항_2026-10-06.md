# Task-aware Selective Probing 연구 설계 변경사항 정리
기준 문서: Notion `Task-aware Selective Probing for Deformable Object Manipulation`
기준 시점: 2026-10-02 버전
목적: 기존 연구계획 전체를 다시 쓰는 것이 아니라, 이후 논의에서 기존 설계와 달라진 부분만 전달하기 위한 변경사항 문서

---

## 1. 물성 후보 구성 변경

### 기존
- 후보 물성: 유효 영률 \(E\), 감쇠 \(c\), 그리퍼–물체 마찰 \(\mu_{\mathrm{grip}}\), 책상–물체 마찰 \(\mu_{\mathrm{table}}\)
- 질량과 형상은 공통 정보로 사전에 제공

### 변경 방향
현재 작업 가안은 다음 3개 물성을 중심으로 재구성한다.

1. 질량 \(m\)
2. 유효 압축 stiffness \(k_{\mathrm{eff}}\)
3. 물체–바닥 유효 마찰 \(\mu_{\mathrm{table,eff}}\)

즉,
\[
(E,\;c,\;\mu_{\mathrm{grip}},\;\mu_{\mathrm{table}})
\rightarrow
(m,\;k_{\mathrm{eff}},\;\mu_{\mathrm{table,eff}})
\]

### 변경 이유
- \(c\)는 생활 속 일반적인 manipulation에서 사전에 반드시 알아야 하는 정보로 보기 어렵다.
- \(E\)와 \(c\)는 모두 squeeze/release 계열 probing을 공유하여 둘 중 하나를 생략해도 실제 probing time 절감이 작을 수 있다.
- 실제 스펀지·말랑이 등의 복합 deformable object에서는 정확한 재료 Young's modulus보다, 로봇이 직접 관측하는 force–displacement 관계를 나타내는 \(k_{\mathrm{eff}}\)가 실험적으로 더 자연스럽다.
- 질량은 manipulation 결과에 직접적인 영향을 줄 가능성이 높고, 최근 PhysCaP 연구에서 AgileX PiPER의 joint torque feedback만으로 질량을 추정하는 방법이 제시되었다.
- \(\mu_{\mathrm{grip}}\)는 현재 3-parameter 최소 구성에서는 제외하는 방향을 검토한다.

> 상태: `m / k_eff / mu_table_eff` 3개 구성은 현재 가장 유력한 작업 가안이며, PiPER 질량 resolution과 마찰 추정 실현 가능성을 확인한 뒤 최종 확정한다.

---

## 2. 질량을 사전 입력값이 아닌 probing 대상에 포함

### 기존
- 질량은 공통 정보로 기록하여 모델에 제공

### 변경
- 질량을 unknown physical parameter로 취급하는 방향으로 변경
- PiPER joint torque/effort를 이용하여 probing으로 질량을 추정
- 우선 PiPER의 실제 질량 측정 resolution을 별도 실험으로 검증해야 함

### 참고 연구
- `PhysCaP: Grounding Code-as-Policy Agent with Physics-Informed Exploration`
- arXiv: `2608.21031`
- AgileX PiPER에서 empty grasp와 loaded grasp의 동일 lift trajectory에서 joint torque 차이를 이용하여 mass를 추정
- 논문/프로젝트에서 보고한 mass estimation MAE는 약 38.1 g 수준이므로, 현재 실험의 40 g 내외 물체 및 더 가벼운 스펀지 물체에 그대로 적용 가능한지는 별도 검증이 필요함

### 필요한 선행 실험
PiPER에 알려진 질량들을 반복적으로 장착하고 동일 trajectory를 수행하여 다음을 측정한다.

- bias
- repeatability
- MAE / RMSE
- 질량별 추정값 분산
- 최소 구분 가능한 질량 차이(practical mass resolution)

이 결과를 바탕으로 실제 실험에서 사용할 mass level을 결정한다.

---

## 3. 가벼운 물체에 controlled weight를 추가하는 방법

### 새 아이디어
매우 가벼운 스펀지 물체는 PiPER 질량 추정 noise보다 물체 자체 질량이 작을 가능성이 있으므로, 동일 물체에 내부 무게추를 추가하여 질량 조건을 만드는 방법을 사용 가능하다.

### 설계 원칙
- 외형과 접촉면은 동일하게 유지
- 모든 조건에 동일한 holder/cartridge를 사용
- holder 내부의 추가 질량만 변화
- 추가 질량은 가능한 한 물체의 geometric center 근처에 배치
- 무게추 추가로 stiffness, 접촉면 형상, center of mass가 불필요하게 달라지지 않도록 설계
- mass level 간격은 PiPER의 실제 resolution을 먼저 측정한 뒤 정함

권장 구조:
`same deformable body + same weight holder + different internal payload`

---

## 4. 물체 집합 구성에 대한 수정

### 제안되었던 아이디어
1. Controlled objects
2. Natural / everyday objects

두 그룹으로 나누는 방안

### 현재 모델에 대한 제한
현재 성능 예측모델은 모든 형상에 일반화되는 world model이 아니며, 형상 자체를 충분히 입력으로 표현하지 않는다.

따라서 서로 다른 형상의 생활 물체를 핵심 Sobol/성능모델 데이터에 그대로 섞으면,
- shape가 unmodeled confounder가 되고
- simulation-to-real 및 object-to-object domain shift가 발생하며
- 물성 효과와 형상 효과를 분리하기 어려워진다.

### 수정된 사용 방식
#### Core experiment
- 형상과 크기를 최대한 통제
- 기존 3×3×3 cm 내외 블록 형태를 유지
- mass/stiffness/friction 변화의 효과를 검증

#### Optional external validation
- 형태가 다양한 생활 물체는 핵심 가설 검증 이후 별도 qualitative/robustness test로만 사용
- 또는 향후 shape descriptor를 모델 입력에 추가한 경우에만 동일 모델에서 정식 평가

즉, 다양한 형상의 natural objects는 현재 연구의 주 실험 데이터에 바로 포함하지 않는다.

---

## 5. Sobol 기반 selective probing 규칙

### 기존
- task별 Sobol total-order index 상위 물성 1개를 선택

### 중간 논의
- 일정 threshold를 넘는 모든 물성을 probing
- full calibration의 일정 비율 성능을 달성하는 최소 subset을 선택

### 현재 결정 방향
물성이 총 3개일 경우,
- no probing: 0개
- selective probing: 1개
- full probing: 3개

로 구성하는 것이 가장 단순하고 비교가 명확하다.

2개를 측정하는 별도 조건까지 추가하면 실험 조건만 늘어나며, 본 연구의 최소 selective-probing 검증 목적에는 필수적이지 않다.

따라서 C2는 다시 다음으로 유지하는 방향:
- task별 Sobol total-order index가 가장 높은 물성 1개만 probing

단, 결과 해석을 위해 다음 값도 함께 보고한다.
- 1위 Sobol index
- 2위 Sobol index
- \(S_{T,1}-S_{T,2}\)
- 1위 물성의 상대적 dominance

1위가 압도적이지 않은 task에서 C2가 C1 성능에 접근하지 못하는 결과 역시 유효한 연구 결과로 해석한다.

---

## 6. probing primitive를 물성별로 분리

연구 목적상 각 물성을 얻기 위한 physical interaction이 서로 달라야 한다.

현재 목표 구조:

| Parameter | Probing primitive | 핵심 관측 |
|---|---|---|
| \(m\) | Lift | PiPER joint torque/effort difference |
| \(k_{\mathrm{eff}}\) | Squeeze | gripper displacement + effort/force proxy |
| \(\mu_{\mathrm{table,eff}}\) | Slide / friction-specific probing | object trajectory 또는 tangential interaction |

핵심 원칙:
- 하나의 probing action으로 두 물성을 거의 동시에 얻는 구조를 피한다.
- selective probing에서 parameter 하나를 생략했을 때 실제 실행시간/interaction cost도 줄어들어야 한다.

---

## 7. 마찰계수 probing 방식 재검토

### 기존
- 책상 위에서 짧게 밀기
- joint torque 기반 수평힘과 질량을 이용하여
\[
\mu_{\mathrm{table}}\approx \frac{F_{\mathrm{push}}}{mg}
\]

### 새 후보
물체에 초기 수평속도를 준 뒤 robot contact를 제거하고 자유 감속을 영상으로 관측:

\[
a \approx -\mu g
\]

따라서
\[
\mu \approx -\frac{a}{g}
\]

이 방법의 장점:
- mass를 별도로 알아야 할 필요가 없음
- friction probing이 mass probing과 독립적인 interaction으로 유지됨

### 새로 확인된 문제
초기속도가 너무 낮으면 정지시간과 이동거리가 매우 작다.
예를 들어 \(v_0=0.1\,m/s,\;\mu=0.3\)이면 이상적인 Coulomb model에서
- 정지시간 약 34 ms
- 이동거리 약 1.7 mm

이 정도는 D435i RGB 영상으로 안정적으로 측정하기 어렵다.

### 수정된 측정 방향
가능하면 단순히 '정지까지 걸린 시간'만 측정하지 않고,
- 더 높은 초기속도를 부여하고
- D435i의 고속 depth stream을 사용하여
- 전체 위치 궤적 \(x(t)\)를 fitting

한다.

예:
\[
x(t)=x_0+v_0t-\frac{1}{2}\mu g t^2
\]

여기서 \(x_0,\;v_0,\;\mu\)를 trajectory 전체에서 추정한다.

PiPER가 충분한 초기속도를 안정적으로 부여할 수 있는지는 실제 장비에서 검증해야 한다.

대안 후보:
- 동일 표면의 inclinable plate를 이용한 sliding-on-incline 방식
- PiPER joint torque를 보정하여 constant-speed sliding force를 추정하는 방식

마찰 probing 방식은 아직 최종 확정하지 않는다.

---

## 8. Task 구성 변경 방향

### 기존
1. Grasp
2. Push
3. Drag

### 현재 작업 가안
1. Safe Lift
2. Push / Reposition
3. Constrained Insertion

Drag는 Push와 동일하게 table friction의 영향을 크게 받을 가능성이 있어, task-dependent sensitivity를 보여주기 위해 다른 물리 regime의 task로 교체하는 방향을 검토한다.

---

## 9. Task 1: Safe Lift

### 기존 Grasp
- 목표 높이까지 들어 4초 유지
- 행동변수:
  1. 최종 gripper gap
  2. grasp height
  3. closing speed

### 변경 후보
목표 동작 자체는 유사하게 유지하되 행동변수를 다음과 같이 조정:

1. gripper compression / final gap
2. grasp height
3. lift acceleration 또는 lift motion aggressiveness

`grasp height`는 물체의 전체 높이 \(H_0\) 중 어느 높이에서 두 finger가 물체를 잡는지를 의미한다.

예:
- 0.3 \(H_0\): 아래쪽
- 0.5 \(H_0\): 중앙
- 0.7 \(H_0\): 위쪽

예상 주요 물성:
- mass
- effective stiffness

---

## 10. Task 2: Push / Reposition

### 기존
행동변수:
1. push command distance
2. horizontal velocity
3. contact height

### 문제
command distance는 final position error를 너무 직접적으로 결정할 수 있어 action variable 자체가 score를 지배할 위험이 있다.

### 변경 후보
목표 이동거리는 task condition으로 고정하고 행동변수를 다음과 같이 구성:

1. push velocity
2. contact height
3. lateral contact offset

### lateral contact offset 의미
물체의 정면을 밀 때 centerline에서 좌우로 얼마나 벗어난 지점을 접촉하는지 나타낸다.

- offset = 0: 물체 중심을 밀기
- positive/negative offset: 중심에서 좌/우로 벗어난 위치를 밀기

offset이 생기면 translation뿐 아니라 yaw rotation을 유발할 수 있다.

주의:
- offset 범위를 너무 크게 잡으면 성공/실패를 지배할 수 있음
- 실제 사용 여부와 범위는 simulation pilot test에서 확인
- 필요하면 세 번째 행동변수는 다른 후보로 교체 가능

예상 주요 물성:
- table friction
- mass
- 일부 stiffness

---

## 11. Task 3: Constrained Insertion 구체화

기존 Drag를 대체할 후보 task.

### 목표
말랑한 물체를 자기 폭보다 약간 좁은 opening/gate를 통과시키거나 부분 삽입하여 정해진 위치에 배치한다.

일상적 대응:
- 스펀지를 좁은 수납공간에 넣기
- 부드러운 물체를 packing slot에 넣기
- deformable item을 좁은 opening을 통해 배치하기

### PiPER gripper 충돌을 피하기 위한 구조
완전히 닫힌 구멍에 gripper 전체가 들어가는 구조를 피한다.

권장 fixture:
- 두 개의 평행 rail 또는 U-shaped gate
- 물체만 constriction을 통과
- gripper fingers가 위치하는 방향은 열린 구조로 설계
- gripper는 gate 위쪽에 남고 물체의 아래쪽 부분만 삽입
- insertion depth를 grasp point보다 작게 제한하여 gripper와 fixture가 충돌하지 않게 함

예:
- object width: \(W_0\)
- constriction gap: 대략 \(0.75W_0\sim0.9W_0\) 범위에서 pilot test
- target insertion depth: 대략 \(0.4H_0\sim0.6H_0\)

### 행동변수 후보
1. gripper compression / pre-compression
2. grasp height
3. approach/insertion tilt angle

또는 필요하면 세 번째 변수를 insertion velocity로 교체 가능.

### 평가 후보
- final insertion depth
- target pose error
- release 후 유지 여부
- 과도한 deformation에 대한 penalty

예상 주요 물성:
- effective stiffness가 가장 중요할 가능성이 높음
- mass는 보조적
- table friction은 다른 task보다 영향이 작을 것으로 예상

이 task는 stiffness-sensitive task를 명확히 만들기 위한 목적이 있다.

---

## 12. 연구 framing 관련 유지/수정

최신 \(\pi_0\), \(\pi_{0.5}\) 등의 policy를 반드시 사용해야 하는 것은 아니다.

현재 연구의 핵심은 새로운 manipulation policy 제안이 아니라,

> task 수행 전에 어떤 physical information을 probing할 가치가 있는지, 그리고 probing interaction을 얼마나 줄일 수 있는지를 검증하는 것

으로 유지한다.

따라서 현재 단계에서는 controlled simulation + 성능예측모델 구조를 유지하고,
modern policy 적용은 향후 확장 또는 별도 demonstration으로 둔다.

---

## 13. 현재 선행 검증 우선순위

1. PiPER mass resolution 실험
2. PiPER gripper effort와 실제 compression force의 calibration 가능성 확인
3. friction probing 방식의 측정 오차와 필요한 초기속도 검증
4. 세 task의 pilot simulation에서 action variable이 score를 과도하게 직접 지배하지 않는지 확인
5. 최종적으로 3 physical parameters / 3 probing primitives / 3 tasks / task당 3 action variables 구조 확정

---

## 14. 아직 최종 확정하지 않은 항목

다음 항목은 기존 계획에서 변경 논의가 진행되었으나 아직 pilot test 후 확정해야 한다.

- \(m,\;k_{\mathrm{eff}},\;\mu_{\mathrm{table,eff}}\)를 최종 3개 물성으로 사용할지
- PiPER torque 기반 mass probing이 40 g 이하 영역에서 충분한 resolution을 가지는지
- friction probing을 free-slide trajectory fitting으로 구현할지
- Push의 세 번째 변수로 lateral contact offset을 사용할지
- Drag를 constrained insertion으로 최종 교체할지
- insertion fixture의 gap 및 insertion depth 범위
- Safe Lift의 세 번째 변수로 lift acceleration을 사용할지

이 항목들은 실험 가능성 확인 후 최종 연구계획에 반영한다.
