# Push 최소 실행 시스템 현황 — 2026-10-21

**검증된 상태:** MuJoCo3.13.0 CPU, 기존 PiPER/flex/접촉/actuator 조건을 유지한 최소 Push 실행기·관측·기록 기능 구현. [전체 보고서](../validation/push_minimal_20261021T003613/REPORT.md), [오프라인 분석](../validation/push_minimal_20261021T003613/analysis.json), [최종 보존·검증](../validation/push_minimal_20261021T003613/verification.json).

- 새 파일: `minimal_scene/push_task.py`, `push_observation.py`, `config/push_task_development.json`, `test_push_task.py`, `test_push_observation.py`. 기존 IK/Push 장면과 Lift의 FlexObserver/EpisodeLog를 재사용했다. 기존 실행기와 공유 모듈은 변경하지 않았다.
- 정착→실제 도구 접촉까지 접근→밀기→실제 전체 로봇 접촉 해제→0.3초 관측→종료. 도구/테이블/다른 로봇 접촉, 명령·실제 이동, 부호 있는 해제 후 이동, 변형·관통, joint/actuator/패드·손목 상태, 수치 오류를 분리 기록한다. 상태 t와 직전 applied force t−dt를 구분한다.
- 실제 episode **6회**: 새 Push 0.5ms 3회, 0.25ms 1회, 기존 Lift 1회, 기존 Push 1회. 재실행 없음. 빠른 테스트 **21개**, 기존 Push native 회귀 테스트 통과. 0.5ms 3회의 모든 저장 trajectory 배열 및 Lift의 이전 대비 trajectory가 정확히 일치했다.
- 0.5ms: 명령 70mm, 실제 손목 70.142489mm, 물체 Δx 66.545739mm, Δy -0.321676mm, 목표 평면 오차 3.469206mm. 접촉 1.826s, 해제 5.7435s, 실제 해제 후 관측 0.3s, 이후 Δx -0.005980mm. 조기 상실/재접촉/다른 로봇 접촉은 관측되지 않았다.
- 0.25ms: Δx 66.564677mm, 목표 오차 3.449886mm. 0.5ms 대비 Δx 차이 0.018937mm, 오차 차이 -0.019320mm. 개발 조건의 민감도 관측이며 최종 수렴 허용기준은 아니다.
- 경고·기록된 tetra inversion 0이지만 최대 applied 접촉 관통 약 **1.168mm**, collision 바닥은 테이블 대비 최소 **-0.817mm**로 남아 있다. 실물 접촉 정확성은 검증되지 않았다. Lift 종료 바닥 39.213644mm와 파지 유지 문제도 그대로다.
- 독립 검토에서 개발 프로토콜 상수 validator 누락을 수정했고, warning 상태의 오류 분류 순서도 수정·회귀 검증했다. 물성/마찰/gain은 조정하지 않았다.

**평가 미확정:** 70mm/0.3초는 개발 조건이다. `observation_completed`는 실행 완료이며 성공 판정이 아니다. 무접촉/해제 없음/재접촉/조기 상실은 분리 기록하며 해당 실패 분기는 단위 테스트로 확인했다. 연구 위치 허용오차, tipping/off-table 판정 및 Q_pos/J_Push/research_success는 pending/null이다. 최종 연구 조건·Sobol·Insertion은 구현하지 않았다.

**다음 단계 제안:** Insertion 계획에서 공통 기록·접촉 분류·실제 이벤트 시계·수치 실패 분류를 재사용한다. 슬롯/fixture와 평가 기준은 별도 결정이 필요하다. 실물 접촉 데이터와 미해결 contact compliance/관통·Lift 유지를 따로 검증해야 한다.
