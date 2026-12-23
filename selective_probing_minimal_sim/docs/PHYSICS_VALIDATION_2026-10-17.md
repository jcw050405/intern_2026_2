> **2026-11-08 현행화 안내 — 역사 검증 기록 보존**
> 아래 수치와 조건은 제목 날짜 당시의 실행 사실이다. 당시의 “최종/미승인/미실행” 문구를 현재 전체 프로젝트 상태로 해석하지 않는다.
> 현행 승인: m10–200g, k_eff0.4–1.0N/mm, μ_table0.1–1.0 모두 균등분포; Insertion 파지 높이0.50–0.90H.
> 이후 research 접촉·보정판 solref=.004가 도입됐고, 현재 초기 arm qpos는zero다. 최신 zero-pose 대표3회는 모두 IK 오류로 실패하여 후속 파일럿/수집은 미실행이다.
> Lift의 미세 슬립·근소 높이 미달 추가 개선은 사용자 지시로 중지됐다. 이 문서의 과거 권장사항이 새 실행 승인을 뜻하지 않는다.
> 최신 내용: [연구설계](RESEARCH_DECISIONS.md) · [기술 현황](SIMULATION_TECHNICAL_STATUS.md) · [통합 인수인계](CHAT_HANDOFF_LATEST.md). 원래 보고서/원자료 링크와 본문은 그대로 보존했다.

# PiPER + 3D flex 물리 진단 결과 — 2026-10-17

상태: **측정 수정 및 소규모 검증 완료 / 연구용 물리 타당성 미확정**.

상세 보고서: [validation REPORT](../validation/physics_20261017T222101/REPORT.md).
기계 판독 결과: [analysis.json](../validation/physics_20261017T222101/analysis.json), [verification.json](../validation/physics_20261017T222101/verification.json).

기존 MuJoCo 3.13.0 환경·원본 코드·데이터·GPU benchmark를 보존했다. 수정본은 `validation/physics_20261017T222101/working/minimal_scene/`에만 있으며 원본 실행에는 적용하지 않았다. GPU 확대, Drag 복구, 최신 세 Task 전체 구현, Sobol 수집은 하지 않았다.

- post-step geometry 시점 혼합을 scratch 관측으로 수정했다. 1 ms Grasp의 보정된 lift/hold 끝 바닥은 49.913257 / 32.410463 mm. 압축·Grasp 저장 입력/관절/정점 궤적은 전후 정확히 동일하다.
- 하강은 측정 오류만으로 설명되지 않는다. hold 중심 하강 17.710070 mm는 pad 병진 −6.297576 mm, 손목 회전 lever +0.680095 mm, 물체 상대 이동 −12.092589 mm로 분해된다.
- 실제 table/pad 접촉은 geom priority=1 때문에 flex 지정값 대신 기본 solref=0.02,1 및 solimp=0.9,0.95,0.001,0.5,2를 사용했다. 마찰은 의도대로 0.5다. 접촉 softness 변경은 물리적 의미가 달라져 수행하지 않았다.
- 1/0.5/0.25 ms Grasp hold 끝 바닥은 32.410463 / 38.793872 / 39.074477 mm. solver 강화 영향은 약 0.1 mm였고 하강은 남았다. 1 ms 유지 결과로 연구 평가를 진행하기에는 민감도가 크다. 기본 설정을 일괄 변경하지 않았다.
- 단위 테스트 3개, 기존 회귀 테스트 8개 통과. 최종 세 episode endpoint 검증 통과. 관찰 상태에서 NaN/Inf·tetra 반전 및 누적 solver warning은 없지만 물리 타당성을 입증하는 것은 아니다.

다음 권장 범위는 실물 기준 및 contact compliance의 의도를 확인하고 명시적으로 검증하는 작업이다. gain/마찰/재료의 임의 조정이나 미승인 연구 파라미터 확정은 없었다. 상세 보존 범위, dt 비교 한계 및 후속 승인 대상은 보고서에 기록했다. 기존 연구 의사결정 문서는 변경하지 않았다.
