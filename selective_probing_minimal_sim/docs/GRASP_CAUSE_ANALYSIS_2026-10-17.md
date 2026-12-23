# PiPER 파지 유지 원인 분석 — 2026-10-17

상태: **원인 분리 진단 완료 / 영구 물리 설정 미변경 / Lift 타당성 미확정**.

[상세 보고서](../validation/grasp_cause_20261017T224441/REPORT.md) · [정량 분석](../validation/grasp_cause_20261017T224441/analysis.json) · [검증 기록](../validation/grasp_cause_20261017T224441/verification.json)

기존 MuJoCo 3.13.0과 PiPER+3D flex를 유지했다. 이전 0.5/0.25 ms 검증을 활용해 0.5 ms에서 17회 시도(15개 완료, NoSlip 미지원 2개)를 수행했다. 원본과 이전 결과는 보존했고 GPU·Task 전체 구현·Sobol은 수행하지 않았다.

- 기준 0.5 ms hold의 바닥 하강 **11.156703 mm**는 이전 1 ms의 17.502794 mm와 구별한다. pad 병진 −6.308638 mm, 중심 상대 이동 기여 −5.816998 mm가 함께 있다.
- 팔만 고정해도 바닥 하강 3.427191 mm가 남고, 팔·그리퍼를 모두 고정해도 7.574676 mm 하강한다. 그리퍼를 측정된 lift 폭에 고정한 채 팔이 움직이면 접촉을 잃는다. 고정 장치는 이상적 counterfactual이며 실물 PiPER의 수행 능력이 아니다.
- 기본 contact에서 초기 지지 여유가 있어도 slip이 존재하며, 후기에는 normal force가 줄어 마찰 한계에 도달한다. 유지 종료 수직 지지 상한 **0.293618 N < mg=0.294300 N**. 접촉 유지 자체가 파지 유지가 아니다.
- 실제 gap 28.153370 mm와 명령 27 mm의 차이는 servo 기여 0.605572 mm와 soft finger-coupling 기여 0.547799 mm로 분해된다. 관찰 출력에서 actuator saturation은 없었다.
- μ·mass·bulk elasticity·gain을 바꾸지 않은 fixed-pad impratio100 진단의 하강은 0.262338 mm였다. contact compliance 및 soft friction regularization에 민감한 모델임을 보여주지만 새 설정의 물리 타당성이나 timestep 수렴을 보증하지 않는다.
- discrete+flex는 PGS/NoSlip을 지원하지 않아 해당 solver 진단은 첫 step에서 거부됐다. 엔진을 수정하거나 flex를 제거하지 않았다.

신규 도구의 핵심 회귀 테스트 6개 통과. 기존 controller replay 및 full integration-state 재시작은 정확히 재현됐다. 영구값 채택은 하지 않았다. 다음은 실물 기준을 이용한 contact/coupling 검증과 선택 후보의 timestep 비교, 부하 추종·actual height 기반 Lift 전이 구현이다. 미승인 연구 파라미터와 연구 의사결정은 유지한다.
