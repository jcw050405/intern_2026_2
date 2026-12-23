# 연구 설계 변경 연혁과 근거

정리일:2026-12-20. 연구방향의사용자결정과실제구현·실행결과를분리했다. 기존문서의상단최신항목이과거“현행”표보다우선한다. 아래원본은ZIP의`sources/`아래같은경로에있다. 근거에명시되지않은변경이유는추정하지않는다.

| 날짜 | 결정/변경과 상태 | 이유 또는 당시 확인 사실 | 원본 근거 |
|---|---|---|---|
| 2026-10-07 | Task-aware selective probing,물성3개와C0/C1/C2,직접Sobol을연구방향으로정리 | Task별필요물성을선택측정해정보/측정비용을줄이는연구목적.당시설계와구현완료는구분 | docs/source/연구계획_최종통합_2026-10-07.md,docs/RESEARCH_DECISIONS.md |
| 2026-11-03 | B3–B5 Task점수/행동과기록구조구현승인 | 과거Grasp/Drag개발Task와최종Lift/Push/Insertion정의를구분해실행가능한기반구축 | docs/RESEARCH_DECISIONS.md의11-03항목 |
| 2026-11-09 | zero arm·접촉기준배치,파지력정의와높이/상대상승을후속확정 | 실제초기자세·힘정의·물체배치를문서와맞추려는정합성작업.세부변수의독립인과효과검증아님 | docs/RESEARCH_DECISIONS.md의11-09항목 |
| 2026-11-12 | Insertion관절역할,Joint6좌우기울기,파지력3–6N,파지상실중단/Insert EE–슬롯사전차단해제,삽입후J6복귀 | 당시경로/조기차단과삽입동작의검증을위한단계별승인.실제충돌·수치검사까지제거한것아님 | docs/RESEARCH_DECISIONS.md의11-12항목 |
| 2026-11-14~15 | Insertion제한물성·고정강성·높이확장탐색 | 성공관측영역과동작후보를확인.낮은강성/높이확장은별도실험예외이며정식prior를자동변경하지않음 | docs/RESEARCH_DECISIONS.md의11-14/15항목 |
| 2026-11-15 | 공통m10–200g,k0.3–1.0N/mm,μ0.1–1.0에서D6/N128Saltelli본수집시작.당시LiftF0.3–3N,Pushv0.01–0.05m/s,Insertion슬롯0.95W | 승인범위와실제동결설계를맞춰직접Sobol/MLP공동데이터수집 | docs/RESEARCH_DECISIONS.md,docs/CHAT_HANDOFF_20261116.md |
| 2026-11-16 | 수집중단,Insertion674종료/350대기보존,Lift/Push우선.당시Pushnull210의가정분석 | 원자료를보호하며오류점수의영향과불완전표본문제를구분 | docs/CHAT_HANDOFF_20261116.md |
| 2026-11-17 | A1–A4MLP/직접Sobol및B1–B5C0/C1/C2최적화구현 | 연속Task점수예측과정보제한을지키는행동선택구축.승인된Pushnull은파생점수에만0 | analysis/a1_a4_20261117T103914Z/REPORT.md,analysis/b1_b5_20261117T112513Z/REPORT.md |
| 2026-11-22 | LiftF3–6N시도와압축10%margin제거.이후최종범위0.3–6N으로승인변경 | 기존좁은힘범위의제약과형상페널티를검토.3–6N파일럿에서힘정착실패/반전이관측됐고최종범위는저력까지포함.범위와점수가함께바뀌어단독효과로분리불가 | analysis/lift_revision_resaltelli_20261122T105958Z/REPORT.md,analysis/lift_push_final_20261122T112342Z/REPORT.md,각code_changes.diff |
| 2026-11-22~23 | Lift712행중단후별도승인으로기존ID/seed유지재개.최종Lift/당시Push각1024종료 | 관련Saltelli행의반전집중으로3/최근8안전규칙이발동했던것과수집시스템장애를구분.원본null보존/승인된파생0 | analysis/lift_push_resume_20261123T061755Z/REPORT.md |
| 2026-11-24 | 새단일출력MLP와선택기연결,Oracle98시나리오×2Task×3조건588평가 | 실제선택행동점수와모델예측을분리해확인.실제센서추정기평가아님 | analysis/new_mlp_selection_20261124T111340Z/REPORT.md,validation/ab_independent_20261124T115800Z/REPORT.md |
| 2026-12-06 | Lift모델비교후Hurdle B채택,최종1024재학습.대응평가294중288종료/6중단보존 | 보류RMSE/기록행동Top1regret등을기준으로후속모델선정.완료되지않은6행을임의실패0으로처리하지않음 | analysis/lift_mlp_comparison_20261206T075350Z/LIFT_MLP_ARCHITECTURE_COMPARISON_REPORT.md,validation/lift_hurdle_push_20261206T081004Z/LIFT_HURDLE_FINAL_AND_PUSH_PILOT_REPORT.md |
| 2026-12-06 | Push속도0.05–2.00m/s로확정해새1024행.0.05–3제안폐기.KernelPCA/clustering·출력clip관련후속개발종료 | 명령속도영역검토와기존모델예측/최적화문제점검.명령속도와실제추종속도는구분 | docs/RESEARCH_DECISIONS.md의12-06항목,analysis/desktop_redesign_20261206T043651Z/REPORT.md |
| 2026-12-07 | Push수평EE목표/궤적파일럿및접촉동역학분석 | 목표회전과실제기울기/높이추종·테이블접촉을관측.동역학원인을단일요인으로확정하지않음 | validation/push_trajectory_correction_20261207/PUSH_TRAJECTORY_AND_EE_ORIENTATION_CORRECTION_REPORT.md |
| 2026-12-08 | Push진행률에따라최종+8mm를적용한수평EE버전1024새수집.속도0.05–2.00유지 | 자세/위치추종과접촉문제를다룬상향보정파일럿후고정8mm승인.새독립행동변수로추가하지않음 | docs/RESEARCH_DECISIONS.md의12-08항목,validation/push_upward_compensation_20261208/PUSH_UPWARD_TRAJECTORY_COMPENSATION_REPORT.md,Pushcollection_manifest.json |
| 2026-12-08 | 세Task공통Hurdle B구조확정,Push8mm Hurdle학습.Lift기존Hurdle재사용 | 같은구조와독립가중치를사용하는통일방향.최종Push회귀/순위개선과regret악화를함께보고 | analysis/unified_hurdle_20261208/UNIFIED_HURDLE_MLP_AND_REALWORLD_HANDOFF_REPORT.md |
| 2026-12-17 | Insertion전용슬롯0.95W→0.98W(45mm시편gap42.75→44.10mm).3파일럿후별도1024실행 | 사용자가 승인한 간격 완화. 승인 시 구체적 변경 이유의 원문은 이번 자료에서 확정하지 않음. 슬롯 하나의 독립 인과효과를 검증한 비교가 아니며 나머지 행동·점수·수치 설정은 유지 | docs/RESEARCH_DECISIONS.md의12-17항목,overnight/insertion_20261217/INSERTION_OVERNIGHT_PLAN.md,Insertion최종보고서 |
| 2026-12-18 | Insertion0.98W1024완료,직접Sobol/Hurdle/오프라인선택기완료 | 유효896/null128.물성C2질량점추정선정이나CI불확실.최종연속선택행동의독립물리평가는미실행 | analysis/insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md |
| 2026-12-20 | Insertion기존1024행으로산점도/Heatmap및상위물성2개시각화 | 최종보고서와관측영역확인을위한기초분석.물리/학습/점수/범위변경없음 | analysis/insertion_plots_20261220/summary.json,analysis/insertion_top2_property_plots_20261220/summary.json |

최종 C2는Lift질량/Push테이블마찰/Insertion질량이다. 과거Push질량선택을최종8mm결과로옮겨적지않는다. 최종Saltelli데이터버전이서로다르므로3Task데이터를같은연구설정/동일실행일의반복으로표현하지않는다.
