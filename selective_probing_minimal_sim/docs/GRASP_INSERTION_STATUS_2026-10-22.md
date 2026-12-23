# 원래 파지 기반 Insertion 현황 — 2026-10-22

**상태: 실행/관측 기반과27mm 개발 슬롯의 기하 경로 구현. 검증한 조건에서 유효한15mm 삽입 성공은 확인하지 못함. 물성별/Sobol 생성 보류.**

[전체 보고서](../validation/insertion_grasp_20261022T123200/REPORT.md), [정량 분석](../validation/insertion_grasp_20261022T123200/analysis.json), [최종 검증](../validation/insertion_grasp_20261022T123200/verification.json).

이번 사용자 명시 지시와 실제 접근한 Notion 변경 문서에 따라 **pre-compression / grasp height / insertion tilt angle**을 독립 입력으로 복원했다. 로컬 이전 effort 변수와의 차이는 현재 작업 승인으로 명시하며 RESEARCH_DECISIONS 원문은 덮어쓰지 않았다. 수평 압입 Task는 채택하지 않았다.15mm/10mm/s는 로컬 승인값,25%/.95H0/0·5° 및 새 fixture는 개발 후보이지 최종 연구 범위가 아니다.

- 추가 파일: `grasp_insertion_geometry.py`, `grasp_insertion_observation.py`, `grasp_insertion_task.py`, 기본 개발 config, 새 테스트 모듈. 기존 Lift/Push/Insertion/shared 코드와 robot/assets/환경·원시 데이터 보존.
- 앞쪽 distal pad를 사용해 상단 파지하고, 단순 두 평행 벽 길이를80→28mm로 조정했다. 명목 노출16.5mm, 접촉 가능한 명목 교집합405mm²/손가락. 뒤쪽 pad는 긴 벽에서 간섭하지만 짧은 벽에서는 벗어난다.27mm 간극,5° 경로의 nominal 실제-collider 최소 여유1.512mm. 이는 sampled FK이며 실제 추종 보장이 아니다.
- 원본 접촉에서는 파지/운반 실패. 초기 접근 table contact를 확인해 guard와20mm 열린 선상승 경로를 수정했다. clean25% 명령에서는 상승 후 운반 중 bilateral contact 소멸. 명령 gap22.5mm와 실제 압축은 다르다.
- 별도 생성 장면에서만 pad solref .005/1 비교 후 파지·운반이 유지됐다. 원본 slot .02/1은 raw깊이16.164mm에 도달했으나 최대4.110mm 관통으로 성공 미인정. 기울기 명령을 다음 단계에서 취소하던 오류도 수정했다.
- pad+slot .005/1 비교와 수정된5° 명령은 .5ms 깊이12.213mm/7개 tetra 뒤집힘, .25ms10.821mm/2개 뒤집힘으로 중단.0°도8.433mm/1개 뒤집힘. timestep 수렴을 확인하지 못했다. 진단 contact 설정은 물리 보정값/영구 채택값이 아니다.
- 실제 native10회(새 Insertion8,기존 Lift/Push 각1); 빠른 테스트56개 통과. 동일5°/.5ms의 실패 궤적이 정확히 재현됐고 Lift/Push도 이전 trajectory와 정확히 일치했다. 기존 Lift 유지 문제와 Push 관통은 미해결이다.
- 압축 명령25% 대비 pad-only 진단의 실제 grasp-band 압축 약15.4%, 명령 높이28.5mm 대비 실제 force-weighted centroid 약19.86mm였다. 실제 각도·상대 이동·normal/tangent force·element volume/관통과 source/config/state를 원시 저장했다. 실제 면적/실물 힘/완전한 삽입을 point count나leading-depth만으로 확정하지 않는다.

다음은 slot 입구 contact/mesh/timestep 수렴성과 실물 pad·벽 compliance에 범위를 좁혀야 한다. 그리퍼/물체 형상, 질량/E/감쇠/마찰, gain/solver는 바꾸지 않았고 새 도구/파지장치/teleport/collision disable은 사용하지 않았다. 물성 범위·점수·최종fixture·진단 접촉의 영구 채택은 미확정이다. 원본 모델 성공조건0이며 물리적으로 잘못된 결과를 연구 데이터로 사용하지 않는다.
