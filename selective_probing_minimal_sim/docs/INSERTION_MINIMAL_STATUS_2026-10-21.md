# Insertion 최소 실행 시스템 현황 — 2026-10-21

상태: **기하 gate·위치 서보 실행/관측/기록 구현. 실제 삽입은 준비 단계 실패로 미검증.**

[전체 보고서](../validation/insertion_minimal_20261020T160502/REPORT.md), [분석](../validation/insertion_minimal_20261020T160502/analysis.json), [최종 검증](../validation/insertion_minimal_20261020T160502/verification.json).

- 기존 MuJoCo3.13.0, PiPER/flex/접촉/actuator/solver 조건을 유지했다. 고정 fixture geom3개만 추가했다. 기존 Lift/Push/Grasp와 공유 모듈·원시 결과는 보존했다.
- 추가 파일: `minimal_scene/insertion_geometry.py`, `insertion_scene.py`, `insertion_preflight.py`, `insertion_observation.py`, `insertion_task.py`, 개발 config와 테스트3개. 기존 scene/IK/FlexObserver/PushObserver/EpisodeLog 재사용.
- 넓은 슬롯42mm는 실제 명목 손가락 외곽과 각 측2mm 여유에서 산출했다. 입구[.56,.0014,.385]m, 길이80mm, 깊이20mm, 벽 두께5mm. 목표15mm는 받침보다5mm 위다. 모두 개발 fixture이며 최종 연구 치수/물리 교정값이 아니다.
- 열린 접근·닫힘·닫힌 운반/삽입의 표본 FK 검사에서 넓은 슬롯 최소 여유2.485423mm. 27mm 후보는 손가락–벽 최대 약4.986mm 겹침으로 gate 차단. 잠정 높이 .70/.75/.80/.85H0도 같은 명목 gap/방향에서 모두 차단됐다. 변형/상대 미끄러짐까지 포함한 모든 파지의 불가능성 증명은 아니다.
- 실제 native episode8회: 넓은 .5ms5회(초기/반복3, 수정 확인2), 넓은 .25ms1회, 기존 Lift/Push 각1회. 좁은 후보는 별도0step gate 기록이며 충돌 물리 실행은 하지 않았다. 최종 고유 단위 테스트38개 통과.
- .5ms 모두6.16s에 transfer_up 중 전체 도구 접촉 부재로 physical_stop. 파지 정착 후 손목15.770931mm/패드19.075077mm 상승, 물체 중심0.007371mm 상승으로 물체는 테이블에 남았다. 전체 프레임에서 개구 내부 정점0, 슬롯/로봇-fixture 접촉0. 실제 내부 삽입 깊이null. 입구 평면 대비35.261032mm를 삽입 깊이로 해석하면 안 된다.
- .25ms도6.16025s에 같은 준비 실패. 종료 node 바닥 차이 .034293mm, 최대 관통 차이 -.014481mm. **삽입 접촉 수렴성은 측정하지 못했다.** .5ms5회 저장 trajectory는 정확히 같고 기존 Lift/Push도 이전 궤적과 정확히 일치했다.
- 경고/관측 inversion0이나 최대 applied 관통1.011003mm, 기존 Lift 파지 유지 문제와 Push 관통은 여전히 남아 있다. 실제 transfer_over/insert/terminal_observe는 native 검증되지 않았다.
- 자세 관측 최종 수정: 수직 tilt와 전체 회전각을 구분한다. 초기 실행의 `object_tilt_from_initial_rad` 열은 전체 회전각이었다. 원본을 보존하고 최종 실행부터 별도 열로 수정했으므로 비교 시 full object_fit_R에서 재계산해야 한다.
- 15mm/10mm/s는 원본 연구 승인값, 현재 위치 서보는 이번 승인된 개발 기준선이다. effort 제어라고 부르지 않는다. J_Insertion/research_success/최종 허용오차는 pending/null이며 .2s 종료 관측은 release 이후 연구 평가가 아니다.

다음 단계에는 실제 운반 가능한 파지와 손가락–fixture 간섭을 해결할 설계가 필요하다. 파지 방식·그리퍼·fixture 회피 구조·접근 방향 변경은 추가 승인 없이 실행하지 않는다. 현재 기반은 실패·기하 gate·슬롯 좌표/접촉·출처 기록에 재사용할 수 있다. 물성별 비교/Sobol은 아직 시작하지 않는다.
