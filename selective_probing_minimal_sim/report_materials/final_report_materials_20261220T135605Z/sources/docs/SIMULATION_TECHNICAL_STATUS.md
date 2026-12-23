# MuJoCo 기술 현황 — 2026-11-09 문서 갱신

## 2026-12-18 Insertion 0.98W 최종 수집 및 Hurdle

0.98W Insertion Saltelli 1,024행을 별도로 종료했다. 유효 J 896행, 원본 null 128행이다. 직접 Sobol C2는 mass_kg, Hurdle B 상태는 complete이다. [통합 보고서](../analysis/insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md)


최종 Insertion 유효 896행(0점 868, 부분 6, 1점 22), 원본 null 128행. C2 질량의 ST 1.05333, 물성 1·2위 차이 95% 구간 [−0.04166, 2.98220]. Hurdle B 보류 R² 0.85564, MAE 0.01120, RMSE 0.05820이며 양수 보류행은 5개·순위 비동률 쌍은 6개다. 2026-12-18 18:20 KST에 자동 분석과 선택기가 완료됐다. C0/C1/C2 대표 예측 기대 J는 0.61394/0.94992/0.83859다. 독립 실물·연속 행동 물리 평가는 미실행이다.

## 2026-12-17 Insertion 0.98W 신규 수집 시작

**[파일럿 검증 완료·정식 수집 실행 중]** 45 mm 시편의 실측 충돌면 간격이 3회 모두 44.10 mm였다. 저장 궤적과 입력 대응, J 재계산을 검증했고 파일럿 J는 0, 0, 1이다. 신규 수집은 6-worker headless 서비스로 시작했다. 정식 결과, Sobol, 학습 및 선택기 산출은 수집 후 진행한다. [야간 진행 상태](../overnight/insertion_20261217/INSERTION_OVERNIGHT_PROGRESS.md) · [파일럿 검증](../validation/insertion_slot098_pilot_20261217/verified_pilot.json) · [신규 수집 상태](../data_collection/insertion_saltelli_slot098_20261217/progress.json)

## 2026-12-08 공통 Hurdle 학습과 최신 이전 패키지 완료

Lift, Push, Insertion 모두 동일한 Model B(Hurdle) 아키텍처를 사용하며, Task별 데이터와 학습 가중치는 독립적으로 관리한다. Lift는 기존 체크포인트를 유지했다. Push는 고정 8 mm 1,024행의 별도 B를 학습했고, 같은 보류 208행에서 M0 대비 RMSE 0.21345→0.18594, 평균 Top-1 Regret 0.02600→0.03680이었다. C2는 Lift 질량, Push 테이블 마찰계수다. 새 이전본의 Hurdle 체크포인트 두 개와 C0/C1/C2 여섯 건을 MuJoCo·ROS 없이 검증했다. Insertion은 구조가 확정됐고 학습 및 C2 선정은 미실행이다. [비교 보고서](../analysis/unified_hurdle_20261208/UNIFIED_HURDLE_MLP_AND_REALWORLD_HANDOFF_REPORT.md) · [최신 이전 패키지](../deployment/lift_push_selector_unified_hurdle_20261208.tar.gz)

## 2026-12-08 고정 8 mm Push 수집과 당시 M0 이전본

고정 8 mm Push Saltelli 1,024회에서 유효 J 772회, 원본 null 252회를 기록했다. 당시 이전본의 모델은 Lift Hurdle B와 Push M0이며 직접 Sobol의 C2는 각각 질량과 테이블 마찰계수다. 최신 8 mm Push 자료의 선형 PCA는 미실행이다. 새 이전 패키지는 MuJoCo·ROS가 없는 NumPy 환경에서 C0/C1/C2 여섯 건을 확인했다. Viewer 좌상단에는 저장 행동변수와 물성 입력을 각각 3개 표시한다. [실물 구현 인계](LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md) · [Push 8 mm 결과](../analysis/push_compensation8_20261208/artifacts/PUSH_COMPENSATION8_REPORT.md) · [이전 패키지](../deployment/lift_push_selector_hardware_20261208.tar.gz)

## 2026-12-08 Push 상향 보정 파일럿과 Viewer 간소화

수평 자세를 유지한 채 Push 목표 Z를 명령 진행률에 비례해 올렸다. 0.75H의 0.05·0.10·0.20 m/s에서 신규 12회와 저장 기준 3회를 비교했고 모두 완료됐다. 후보는 속도별 6·9·9 mm이며, TCP와 link6의 수평 편차는 감소했지만 동시에 수평인 조건은 확인되지 않았다. 이 보정은 파일럿 실행 경로에 있다. 공통 재생 화면은 Task, 시간, J와 직접 점수항만 표시한다. 기존 접촉 계측 기록은 보존했다. [파일럿 보고서](../validation/push_upward_compensation_20261208/PUSH_UPWARD_TRAJECTORY_COMPENSATION_REPORT.md)

## 2026-12-07 Push 접촉 동역학과 공통 Viewer

수평 목표 Push의 기존 네 조건을 동일 설정으로 계측했다. 최초 순간에는 하향 마찰 반력이 있었지만 Push 시간 대부분에서 반력은 위 방향이었고, 평균 물체 접촉 모멘트는 joint5의 하향 회전과 반대 방향이었다. 제어는 유지했다. 기존 Viewer의 `--contacts`로 원본 솔버 힘과 과거 기하 복원 정보를 구분해 볼 수 있다. [접촉 동역학 보고서](../validation/push_contact_dynamics_20261207/PUSH_CONTACT_DYNAMICS_ANALYSIS_REPORT.md)

## 2026-12-07 Push EE 수평 목표 검증

동결 Push 수집기의 위치 목표는 세계 +X 수평 이동이었고, 회전 목표는 홈 자세의 +4.999° 전방 상향각이었다. 저장된 저속·고속 실패에서 실제 위치·자세 추종 오차와 그리퍼 근위 패드–테이블 접촉을 확인했다. 별도 파일럿 버전에서 원위 패드 중심 높이를 유지하고 수평 목표를 적용했다. 동일 조건의 저속·높은 접촉점 회차는 유효 J로 완료했고 1.989 m/s 회차는 해제 관측 중 접촉이 남았다. 새 격자 9회 중 8회 완료, 0.20 m/s·0.65H에서 1회 환경 접촉. 운영 설정과 과거 자료는 유지했다. [Push 궤적 보고서](../validation/push_trajectory_correction_20261207/PUSH_TRAJECTORY_AND_EE_ORIENTATION_CORRECTION_REPORT.md)

## 2026-12-06 Lift·Push 최종 시뮬레이션과 선택기

새 Push 본수집 1,024행 완료. 유효 원본 J 225행과 원본 null 799행을 보존했다. Lift 최종 Hurdle 학습본과 기존 직접 Sobol을 재사용했고, Push의 신규 직접 Sobol·선형 PCA·MLP 비교와 공통 선택기를 완성했다. 이전 압축을 분리 경로에서 풀어 오프라인 6개 조건을 확인했다. [통합 보고서](../analysis/final_lift_push_20261206T111110Z/FINAL_LIFT_PUSH_SIMULATION_AND_SELECTOR_REPORT.md) 및 [신규 실행 설정](../data_collection/push_saltelli_final_20261206T111110Z/collection_manifest.json).

## 2026-12-06 데스크톱 재생·Push 신규 버전

[당시 실행 기록과 검증](../analysis/desktop_revision_20261206/REPORT.md)

- Lift 최종 Model B는 동결 설정으로 1,024행을 재학습했다. 기존 98개 Oracle 시나리오의 294개 대응 입력을 실행에 배정했고, 도구 세션 종료로 6개가 중단되어 288개가 완료됐다. 288개는 기존 회차의 초기 integration state 및 행동 이외 설정과 대응했다. 중단 기록을 따로 보존했으며 운영 모델은 동결 상태다.
- Push는 `push_0480` 고정 조건의 0.05, 0.10, 0.20, 0.50, 1.00, 2.00 m/s 파일럿이 각각 완료됐다. 2.00 m/s 명령의 실제 Push 구간 최대 손목 속력은 0.656 m/s, 최대 위치 추종 오차는 61.24 mm였다. [통합 보고서와 기본 Viewer 재생 명령](/home/rllab/selective_probing_minimal_sim/validation/lift_hurdle_push_20261206T081004Z/LIFT_HURDLE_FINAL_AND_PUSH_PILOT_REPORT.md)
- 최신 사용자 지시로 표준 재생 경로를 원래 MuJoCo 수동 Viewer인 `minimal_scene/replay_episode.py`로 되돌렸다. 기존 scene, 상세 PiPER 메시, 물체, 카메라, 렌더링, 조작 및 저장 시각 기반 복원에 Lift·Push의 최종 J 구성항만 좌상단에 추가했다. 단계와 상태는 원래 위치에 표시하며, 미기록 점수 항은 N/A다. 소프트웨어용 로봇 단순화 Viewer는 당시 산출물로 보존한다.
- RTX 2080 Ti의 기본 OpenGL 경로에서 같은 Lift 궤적의 동결 원본 59.85 FPS, J 항 추가 버전 59.99 FPS를 측정했다. Push는 59.99 FPS였다. 두 회차의 표시 프레임 flex 좌표 오차는 0 m였고 scene·summary·trajectory는 기존 봉인 해시와 일치했다. [측정값](../analysis/desktop_viewer_restored_20261206/fps.json)
- 향후 승인된 Insertion Viewer도 같은 표시 원칙을 따른다. 승인된 점수 버전의 좌우 깊이·유효 깊이·깊이 항·형상 항·fully_out과 평가 상태를 기록에서 확인하여 최종값과 프레임 진단을 구분한다. 이번에는 Insertion 소스와 결과를 보존했다.
- `analysis/desktop_revision_20261206/push_source`와 `push_base_config.json`에 새 명령 속도 0.05–2.00 m/s를 반영했다. 기존 높이와 오프셋을 유지했다. 소스 복제본은 Push에만 선택적으로 매 물리 스텝의 손목 상태·속도 CSV 콜백을 연결할 수 있다. Saltelli D6/N128 전처리는 정적으로 검증했으며 본수집은 승인 대기다.
- Kernel PCA·관련 clustering, sigmoid 출력 변경 및 Hard Clip/Linear + Clip 비교는 종료했다. 해당 산출물과 기존 점수 및 행동 투영 규칙을 보존한다.

## 2026-11-16 추가: Push null→0 가정 분석(정식 점수 정의 미변경)

**[사용자 요청·가정 분석 완료]** 원본 null210개를 그대로 보존하고 분석 배열에서만0을 부여한 `J_hyp = 원래 J(유효814개), 오류 시0(210개)`의 Sobol을 계산했다. 기존 물리적 Task J가 아니라 실행 오류까지 벌점으로 포함한 별도 지표다. 이번 요청은 원본 결과 수정, 연구 점수/C2 확정, 시뮬레이션 재개 승인이 아니다.

D6/N128/1024행 A/AB/B 대응 검증, S1 Saltelli/ST Jansen, 완전 블록 bootstrap20,000회·seed20261116. ST는 높이.534993821, 질량.394851264, 테이블마찰.388043558, offset.329396879, 강성.157834515, 속도.054367545다. 물성 순위 점추정은 질량>마찰>강성이지만 질량−마찰 차이는.006807706에 불과하며 bootstrap top1 빈도는질량52.54%/마찰47.46%다. **이 가정만으로 Push C2가 질량으로 확정됐다고 기록하지 않는다.** 원래 직접 물리점수의 Push Sobol은 여전히 미완료다.

근거: `analysis/push_null_zero_hypothesis_20261116T050625Z/`의 analyze.py/sobol_results.json/push_inputs_scores.csv/sobol_bootstrap.npz/verification.json/rank_uncertainty.json. 원본91,191개파일 크기·mtime와 사용 파일 해시 불변 확인. 신규 MuJoCo 실행0회, collector중단유지. 아래 본문에서‘null대체금지’는 원자료/정식분석에 적용하며, 이번 명시적 가정 분석과 구분한다.

## 2026-11-16 최신 사용자 결정·중단 완료·분석 결과

**[사용자 확정]** Lift·Push를 우선 연구하고 Insertion은 그대로 보존한다. 신규배정/자동재개/350개Insertion실행/새시뮬레이션/원자료변경·삭제/Push210개재실행금지. **이절과 `docs/CHAT_HANDOFF_20261116.md`가아래의과거‘현행/진행중/미실행’표현보다우선한다. 아래날짜별본문은당시기록이며삭제하지않는다.**

**[승인·실제반영]** 공통독립균등m10–200g/k_eff.3–1N/mm/μ_table.1–1,그리퍼μ=.5고정. Lift(.3–3N,.55–1H,.05–.20m/s²),Push(.01–.05m/s,.55–.90H,±.15W),Insertion(3–6N,.50–.90H,±15°). zero arm,Push초기닫힘/+X70mm/해제+.3초,Insertion제한관절/78mm/하강.6/슬롯.95W/15mm양끝점수,파지상실중단및InsertEE–슬롯사전차단비활성유지. 실제동결설계·config/action대응검증.

**[실행종료·미완료분보존]** `data_collection/saltelli_main_20261115T052708Z/`는11월16일13:33:59KST중단완료,collector/worker0. 총2722종료/350대기/2428유효/294null;Lift1024유효(J1=321/J0=690/부분13),Push1024종료(814유효/210null;J1/J0없음),Insertion674종료(590유효=J0 587+부분3/84null)/350대기. null과대기를혼동하지않는다.

**[Lift분석완료·C2선정]** 1024실제점수(J0포함),D6/N128/A–AB6–B순서검증,물성 ST 질량.877629285>강성.0538940035>테이블마찰2.52595e−9로Lift C2=질량. 나머지행동ST는파지력.465679320/높이.107778262/가속도2.07703e−5. S1및점별95%CI는인계파일/JSON참조,완전블록20,000회bootstrap seed20261116. 음의S1/1초과ST구간을자르지않았다. 실물검증완료나MLP학습완료를뜻하지않는다.

**[Push미해결·분석보류]** null210=실제robot_environment_contact89+메시반전88+release_not_observed33,IK/기타0. 영향블록70/128,완전유효58. null대체/누락행제외Sobol미실행. 후속수정·동일입력재시도는별도승인이필요하며버전동등성없이기존814와혼합금지,물리/제어/점수변경시전체Push신규버전필요성을검토한다. 현재어떤후속실행도하지않았다.

**[자료·검증]** `analysis/main_review_20261116T044748Z/`에읽기전용분석코드/점수/설계해시/S1·ST/신뢰구간/24개Viewer정밀입력·경로·명령보존. 3072설계와2722종료행의입력·점수·보정·receipt대응,24개재생asset해시/CRC/배열/mesh검사통과. 원본91,191개파일크기/mtime불변. `docs/CHAT_HANDOFF_20261116.md`에Real-world준비와작업제한포함. 과거실험/연구본문은하단보존한다.

## 2026-11-15 최신 승인 Saltelli 3,072회 본수집 시작

**[사용자 확정·구현]** 공통 독립균등 물성은 m10–200g/k_eff0.3–1.0N/mm/μ_table0.1–1.0이며 그리퍼μ=.5는 고정이다. Lift(.3–3N,.55–1.00H,.05–.20m/s²), Push(.01–.05m/s,.55–.90H,±.15W), Insertion(3–6N,.50–.90H,±15°)을 적용했다. research_spec.py의 강성·Push 높이 범위 및 기본 Insertion 하강비율.6, research_tasks.py의 일반 실행 하강 적용, config/research_b3_b5.json의 명시적 .6 설정만 변경했다. Joint 역할·zero초기자세·78mm상승·슬롯.95W·15mm양끝점수·물리·접촉·검사·무손실기록은 유지한다. 관련 기존 검사66개 통과, 점수/force servo AST 동일성 확인. 과거 고정강성 탐색은 정식 범위 변경 이전의 별도 기록이다.

**[실제 시작·결과 대기]** `data_collection/saltelli_main_20261115T052708Z/`에서 coordinator PID996533,6worker,각BLAS/OMP1thread,독립session으로 시작했다. 기존 정규화 Saltelli A/B/AB와 ID를 새 범위에 다시 매핑한 신규3072행(N128/D6/2차제외/Task당1024),seed는Lift20261103/Push20261104/Insertion20261105다. 이전 결과 상속/혼합 없음. source/config/design fingerprint와 행 순서·블록교환·실제 범위 검증 완료. launch_preflight.json 및 launch_verification.json에 근거 저장. 완료/실패/유효J 결과는 collection_monitor로 현재 조회해야 한다.

**[운영]** collection_control.py start/stop/resume와 collection_monitor.py status/list/show/replay를 재사용한다. LATEST_MAIN_COLLECTION은 새 경로를 가리킨다. episode예산80MiB 기준 총출력240GiB+10GiB보유량 대비 시작 여유약272GiB, 기존 사전/행별 디스크 guard 유지. stop은 신규배정을 중지하고 실행중worker를 마친 뒤 종료하며 resume은완료행을재실행하지않는다. Jnull은0으로대체하거나다른표본으로교체하지않는다. 최종데이터유효성/Sobol가능여부는아직미확정이다.

## 2026-11-15 Insertion 고정 강성 15조건 탐색 완료

**[사용자 승인·별도 탐색, 정식 범위 미변경]** 균등분포 하한 변경 대신 목표 k_eff=.40/.30/.20/.10/.05N/mm 각각에 A1=(6N,.50H,−15°), A2=(4.5N,.70H,0°), A3=(3N,.90H,+15°)를 적용한 15회만 실행했다. 모든 질량180g/테이블μ=.9/하강비율.6이다. 정식 강성 prior [.4,1]은 유지하며 research_spec/material_calibration/collect_saltelli/collect_parallel/research_tasks의 명시적 fixed_stiffness_probe 검증·전달로 이번 고정 입력만 보정 범위 예외를 허용한다. 보정 compression_trial·Task 경로/물리·점수의 AST 동일성과 관련 검사50개 통과를 확인했다.

**[실행·검증]** 6worker/545.937745초. 실제 보정값은 목표 순서대로 .4087357271/.3062768764/.2051412679/.1029063643/.0511118855N/mm이며 모두 기존±5% 허용오차 내다. K1_A1 completed/J1, K1_A3·K2_A2·K2_A3 completed/J0, K1_A2 transport/early_fixture_contact_transport/physical_stop/Jnull이다. numerical_invalid/Jnull 10개는 tetrahedron inversion: K2_A1·K3_A2·K3_A3 lift, K3_A1 grasp_settle, K4_A1–A3·K5_A1–A3 초기 settle이다. J0을 평가 완료된 삽입 성공으로 해석하지 않으며 파지 상실 조기중단은 재활성화하지 않았다.

**[보존·근거]** `validation/insertion_fixed_stiffness15_20261115T044852Z/`에 설계/실제 입력·보정·config/action/summary·trajectory·results.csv·final_summary.json·verification.json·소스 사본을 보존했다. 15개 모두 완료 hash/NPZ CRC/재생 필수 배열·유한값/입력 대응 검사 통과, 보정cache10hit/5miss. K1_A1은 Q_depth=Q_shape=1, 평가 양끝 깊이19.7238/20.0379mm다. 과거 데이터/연구 범위 미수정, 신규 Saltelli 본수집 미실행이다.

## 2026-11-15 Insertion 행동 중심 제한 탐색 및 마찰 확인

**[사용자 승인·실행 종료, 정식 연구 범위 미변경]** 물성은 원래 m10–200g/k_eff0.4–1.0N/mm/μ_table0.1–1.0의 독립 균등분포에서 seed2026111403으로 사전 추출한 공통 P01–P06을 사용했다. 초기6후보36회 뒤 미실행 단계를 재배정해 높이1.00/1.10/1.20H 후보18회를 추가했다. 실제54회/최대72회, 모든 후보 동일6물성 비교, 새 물성 확인 단계는 J1유망후보가 없어 생략했다. 2026-11-15 00:02:37 KST 종료, 수집 wall-clock 합계3723.10초, 종료기록상5시간 잔여49%. 1,024회/3,072회 신규본수집 미실행이다.

**[검증된 결과·전역 비존재 증명 아님]** J1=0/54(0%), 유효 평가33개 중J1=0%(C09는유효평가0개여서후보내비율미정의), 부분점수1/54(1.85%), J0=32/54(59.26%), Jnull=21/54(38.89%). 최고부분점수 C01_P02=.1387907271, 유효깊이2.081861mm. null은tetrahedron inversion14개(grasp_settle5/lift6/transport1/insert2), Insert실제robot_environment_contact3개, release_not_observed3개, early_fixture_contact_transport1개다. 파지높이1.00–1.20H의 유효J0도 정상삽입성공으로 간주하지 않았다. 공식행동범위/점수/물리/관절/충돌검사/마찰코드는 변경하지 않았다. 9후보는6N/.50H/−15°/.6,6/.70/0/.6,4.5/.90/0/.6,3/.70/+15/.6,6/.90/0/.8,6/.70/−15/.4,6/1.00/−15/.8,4.5/1.10/+15/.8,6/1.20/−15/.8이다. 마지막값은공통하강비율이며네번째독립행동변수가아니다.

**[마찰 독립성·검증]** 실제컴파일/접촉기록에서 물체–테이블 접선μ는표본값(0.1–1), 물체–그리퍼는고정0.5다. 테이블/네손가락pad priority1, flex priority0, condim3, 명시적pair0(exclude만존재). development.json의μ_grip=.5를상속하며 research_tasks.scene_settings는μ_table만표본으로갱신하고 build_piper_scene이각geom에설정한다. 테이블μ=.1/.835722/.998229접촉기록에서도그리퍼μ=.5유지확인. 새54행의고정공통입력대응/완료hash/XML마찰/코드동일성검증통과, 보정cache48hit/6miss, 시스템오류0.

**[보존·근거]** 초기36회는 `validation/insertion_action_search_20261114T135757Z/`, 추가18회와합쳐진CSV/검증은 `validation/insertion_action_height_extension_20261114T144314Z/`의 all_trials.csv/verification.json/final_summary.json에저장했다. 추가폴더의calibrations/calibration_locks는초기폴더공통cache의symlink이므로두폴더를함께보존한다. 기존128회물성탐색은행동6N/.50H/−15°/하강.6을전부고정한별도연구기록으로그대로보존했다.


## 2026-11-14 Insertion 물성 범위 탐색 — 관측 후보, 정식 범위 미변경

**[사용자 승인·탐색 종료]** J=1 관측 빈도 약50%를 목표로 물성 범위를 조정한 별도 validation을 실행했다. 기존 물성/행동의 정식 범위·제어·점수·물리 설정·과거 원자료는 변경하지 않았다. 신규 Saltelli 본수집은 실행하지 않았다.

**[검증된 관측, 조건부 결과]** 파지력6N·높이0.50H·기울기−15°·기존 하강 명령의60%를 고정했다. 질량164.375–200g, 목표 강성0.4–0.5125N/mm, 테이블 마찰계수0.83125–1.0을 각각 독립 균등 추출한 새 확인40개(seed2026117455)는 J1=22/40(55%, Wilson95%구간39.83–69.29%), 부분점수5, J0=0, Jnull=13이었다. 유효 평가27개 중 J1은81.48%다. **오류를 포함한 전체 실행당 유효 J1 관측 빈도이며, 오류 없는 물리 평가의 성공률50%가 확인된 것은 아니다.** null은실제 robot_environment_contact 안전 중단(Insert4·tilt_return9)이며 J0으로 대체하지 않았다. J1 22개는 기록상 정상 파지·운반·삽입 경로를 만족했다.

**[실행·중지·무결성]** 전체 탐색128회/6worker/10938.06초(약3시간2분), 목표 관측 기준 충족으로 종료했다. 종료 기록상5시간 잔여량25%로20%한도 미도달이다. 수집기·관측용 guard 프로세스가 모두 종료됐고, 확인40개의 고정 입력/설계 대응·완료 파일 hash·소스 동일성을 검증했다. 후보 범위를 공식 연구 분포에 채택한 상태는 아니다. 근거: `validation/insertion_property_probability_search_20261114T035712Z/report_summary.json`, `all_trials.csv`, `goal_definitions.json`, 배치별 design/rows/trajectory 및 calibration.


## 2026-11-12 최신Insertion 지정극단20회 완료

**[실행완료·코드변경없음]** `validation/insertion_joint6_return_extremes20_20261112T084512Z/`, 사용자지정20개입력/6worker/1368.678초. completed1(I19,J0),geometry_blocked12,numerical_invalid5,physical_stop2; J>0/J1=0,J0=1,Jnull=19. IK0. 수치오류는I03/I04/I09/I10(grasp_settle),I20(tilt)의tetrahedron반전이다. 사전차단은Insert경로작업대간섭10개와복귀경로fixture간섭2개(I13/I14)이며Insert EE–슬롯예측차단을재활성화한것은아니다. I07/I08은복귀후release_not_observed로미평가중단됐다.

**[복귀·보존]** 실제tilt_return프레임과완료기록은I07/I08/I19에존재한다. 목표0rad대비복귀구간종료실제각은각−.863/+ .883/−.851도다. I13/I14는복귀시도metadata만있고경로사전차단으로실제진입0프레임;그외15개는복귀미도달. 20개모두scene/summary/trajectory존재·CRC/finite검사및입력↔action/config/보정대응검증을통과했다. 각episode/정밀입력/오류/재생명령과기존기록보존검사는동일validation의results_with_inputs/final_summary/final_verification에보관했다. 기존114988개기록의크기·mtime유지확인;새본수집없음.

## 2026-11-12 Joint6 복귀 구현 및 직전 중단원인 확인

**[확인된직접원인]** 직전 `insertion_insert_precheck_off_20261112T074402Z`는align25.75075초완료→insert32.510초에record()의inverted_tetrahedra=2조건으로FloatingPointError('Observed tetrahedron inversion')를발생시켰다. numerical_invalid/Jnull이며IK/접촉안전중단이아니다. Insert예측gate통과및실제진입으로사전차단해제가적용됐음을확인했다. 메시반전의물리적인과는분리확인하지않았다.

**[구현·검증상태]** insertion_joint_ik.return_segment는J6만0으로복귀시키고삽입완료J2/3/5명령을유지한다. research_tasks는Insert완료→tilt_return→release/evaluate를연결하고복귀target/actual/status를기록한다. FK검사5개통과. `validation/insertion_joint6_return_20261112T080435Z/episodes/insertion/I01/`에서동일대표조건1회만실행: 같은32.510초/Insert/메시반전으로numerical_invalid/Jnull, 복귀·해제·평가미도달. J6목표Tilt10도/복귀0도, 실제Tilt종료9.10049도/중단10.08846도, 복귀actual은null(not_reached)이다. 전체3260프레임(time/phase/qpos/vertices/reference)이직전실행과bitwise동일. 기존기록과추가실행금지유지. 증거는같은폴더previous_stop_audit/return_stage_result/final_verification과원episode에보존했다.

## 2026-11-12 Insertion Insert 사전 차단 해제·대표1회 재실행

**[구현]** collision_gate의allow_tool_fixture 기본값False를유지하고Insertion Insert에서만True로호출한다. Tool–fixture예측거리는기록하지만진입차단에서제외한다. Table/self/다른robot기하·IK허용오차와실제런타임/수치검사는유지한다. 정적저장경로단위검사1개통과, 추가물리파일럿없음.

**[실제결과]** `validation/insertion_insert_precheck_off_20261112T074402Z/episodes/insertion/I01/`: 같은대표조건1회만실행, 이전실행과Insert이전2584프레임의time/phase/qpos/vertices/reference가bitwise동일. Insert25.75075초진입, EE–슬롯현재접촉기록없음. 물체–슬롯벽접촉은29.510초부터기록됨. Insert32.510초에tetrahedron2개반전으로numerical_invalid/Jnull, release/evaluate미실행. 마지막저장깊이L−3.49526/R−.304921/effective−3.49526mm이며정상평가깊이가아니다. 최종물체best-fit RPY(도)17.4235/2.2414/1.08399. 369.998초실행/3260프레임전체보존. 실제접촉유지·물리반응을완화한실험이아니며 수치무효이후의추론은하지않는다. 원자료·재생·접촉/자세분석·보존검사는같은validation에저장.

## 2026-11-12 Insertion 제한관절 구현 및 대표1회

**[구현]** insertion_joint_ik.py 신규: Joint1/4=0명령, Joint2/3/5 제한IK(x,z,초기pitch), Joint6-only Tilt 및모델관절제한내경로. research_tasks.py는Insertion만이계획기를사용하고초기명목형상기반접근/78mm상승/운반/기울기/정렬/15mm삽입목표를계산한다. Insertion의양면접촉상실/초기힘미확립/힘정착실패에따른종료와object-below-mouth/outside-aperture진입차단은제거했다. 기존물리·수치·로봇/환경충돌조건은유지한다. 실제/명령Joint1–6을metrics와trajectory에기록한다. 단위검증4개는FK-only, 추가물리실험이아니다.

**[대표1회 실제결과]** `validation/insertion_joint_roles_20261112T072041Z/episodes/insertion/I01/`, 입력80g/.5Nmm/μ.5/5N/.70H/+10도, 실제보정.5087598432N/mm. 279.831초실행, simulation25.75075초/2584프레임. 접근·파지·상승·운반·tilt·align도달. insert경로사전검사에서link8_collision_1–insertion_wall_right 간섭(최소−.087658mm)으로geometry_blocked/Jnull; insert·release/evaluate미실행. IK/수치오류없음. Joint1/4명령전구간0, 실제최대절대값.0006851254/.0002231216rad(기존서보편차), 90도회전없음. Tilt종료J6실제9.10049도/목표10도, 물체좌우기울기9.64910도. Joint6모델축은home에서world(.9961964,−.00000246,.0871358),world+x와약5도차이다. 전체trajectory/phase_joint_summary와기존자료보존근거는동일validation에보관했다. 재실행없음.

## 2026-11-12 Push 기존748개 조사 및 Insertion 지정20회

**[확인]** 기존main의 Push 유효748개 전부 summary/events/metrics 및 동결실행소스와 일치하는 매0.5ms 충돌검사 근거에서 정상평가·실제접촉·robot-table충돌없음·IK/수치오류없음을 만족했다. 최저 `push_0342`=.5035670913755894H=22.6605191119mm(H45mm), J=.2634850157444633. 이는 저장된 이산 검사 기준의 최소 관측값이며 새 안전하한 제안/범위 변경은 아니다. 전체관절/접촉의 연속시간 무충돌 보증으로 확대하지 않는다. 근거는 신규validation의 push_audit/audit.json이다.

**[구현·실행]** research_spec.py의Insertion force3–7/tilt±15, research_tasks.py의world+x회전축·tilt_target.json 기록, 기본config의Insertion힘1.5→3N만 변경했다. zero/상대78mm/슬롯.95W/기존정점·점수/timestep·solver·안전검사 유지. `validation/insertion_lateral_extremes20_20261112/`에서 지정20개만6worker로1121.352초 실행 완료: 유효J0 6개, 수치오류6개, IK실행오류4개, 경로사전차단3개, 실제안전중단1개. J>0/J1 없음. null14개는0으로 바꾸지 않았다. 상세 입력·깊이·회전·파지·간섭 및trajectory 검증은 같은폴더 results_with_inputs/final_summary와원episode를 따른다. 기존자료는크기·mtime 보존검사, 변경전source와새fingerprint는별도보관했다. 새로운본수집/Push재실행 없음.

## 2026-11-10 Saltelli 본수집 시작 및 조회 CLI

**[실제 실행 중]** `data_collection/saltelli_main_20261109T151700Z/`, coordinator PID592362, 독립 세션592362,6worker/headless/worker당BLAS·OMP1. 시작 시 총3,072 pending, 초기6개 Lift 실행을 확인했다. 최신 범위와Insertion상대78mm, source/config/design fingerprint 일치. 예전 prepared v2/validation은 보존한다. 실행 중 source/config는 변경하지 않는다.

**[구현·비물리 검증]** `collection_monitor.py`는 status/list/show 및 완료marker·receipt·SHA256·trajectory 무결성 확인 후 기존 replay_episode.py 호출을 제공한다. 기본collection은 `data_collection/LATEST_MAIN_COLLECTION`. `collection_control.py start|status|stop|resume --collection PATH`는 독립실행·PID생성시각 확인·중복방지·안전drain/재개를 제공한다. coordinator의 원자적 receipt/완료marker/worker상태와 resume 무결성 검사 보강. 기존52개 단위검증과 최종monitor10개가 통과했으며 별도 물리파일럿은 실행하지 않았다. 정상물리실패J0와실행/안전/수치오류null은 구분한다. 안전stop은 신규배정중단 후 현재최대6개를 마치며 강제종료명령이 아니다.

**[근거]** `validation/main_collection_launch_20261109T151000Z/`에 수정 전 source, 기존 파일stat, 테스트와 준비/실행 확인을 보존한다. 아래 과거 미착수 문구는 그때의 기록이다. ETA는 실제 완료율로만 추정하며 초기Lift 편중/재개 후처리량의 불확실성을 표시한다.

## 2026-11-09 두 설정 변경 및 기존 I03 저장 기록 분석

**[구현·새 시뮬레이션 미실행]** research_spec.py의 Lift 높이=.55–1.00H, config/research_b3_b5.json의 insertion_lift_m=.078m. 실행기는 실제 파지 후 wrist 위치에 이 상대 거리를 더하고, 이후 운반/정렬은 갱신된 실제 위치를 사용하므로 다른 경로 상수 변경은 하지 않았다. 기존 I03 기록은60mm 조건으로 그대로 보존했다.

**[확인]** `validation/lift_insertion_extremes10_20261109T141542Z/episodes/insertion/I03/`은29.137s insert에서 robot_environment_contact로physical_stop/Jnull, 평가 미완료. 정적path_insert gate는통과(최소robot-fixture여유.117mm)했지만 마지막current robot_fixture_contacts=1, robot_table=0. 저장최종integration state를 mj_setState/mj_fwdPosition만으로 복원(시간적분0, 정점오차0)하면 insertion_wall_left–link7_collision_0 접촉거리−1.824µm를 재현한다. 양면물체접촉27/30, 물체–오른쪽슬롯벽4개, 슬롯바닥0. 마지막 적용힘은 한step이전29.13675s이며 패드정상력합4.992108N; 새로생긴robot-fixture 접촉의 적용힘은 저장돼있지 않아 추정하지 않는다.

**[명령/종료]** 마지막wrist목표world(.1499623,.000546148,.313402535)m, 하강삽입10mm/s/총정상력5N. 계획종점z=.303759957m 미도달, release/평가미실행. IK오류/traceback없음. 최종arm qvel최대.062658rad/s, 명시대기phase없음. 실행기는 안전예외→최종상태저장→return으로끝났으며 로봇의정지대기를계속시뮬레이션한 것이 아니다.

**[추정/미확인]** 계획gate의고정gap30.1225mm 대비실제jointgap38.1362mm, EE위치추종오차1.5619mm가확인돼명목경로와실제기하차이가접촉에기여했을가능성은있지만 원인별인과는분리하지않았다. 78mm로해결되는지도미검증. 증거정리는 `validation/i03_record_analysis_20261109T145847Z/analysis.json`, 원자료는미수정.

## 2026-11-09 Lift/Insertion 지정극단10회 완료

**[지정10회만 실행·설정/코드 변경 없음]** `validation/lift_insertion_extremes10_20261109T141542Z/`: 사용자 지정 L01–L05/I01–I05 입력, seed2026110910은 provenance용이며 난수 추출 없음. 기존6worker/강성 보정cache/기록/점수/안전 검사 재사용. inputs.csv/design/samples.jsonl, results_with_inputs.csv/json, final_summary.json, final_verification.json 및 모든 episode trajectory 보존. 전체445.374s(7분25.4초).

L01/L03/L05 physical_stop/Jnull, L02 completed_physical_failure/J0, L04 completed/J1. I01 completed_physical_failure/J0, I02/I03 physical_stop/Jnull, I04 completed/J0, I05 completed_physical_failure/J0. IK/수치/시스템 오류0. 안전 중단 사유는 원기록에 보존하고 추가 원인 분석/재실행 없음. 10개 모두 실제 scene/summary/trajectory 존재·재생 가능. 이전20개858파일·이전15개698파일·본수집준비170파일 hash 전후 동일. Push/3,072회 본수집 실행 없음.

## 2026-11-09 grip_range_random15 — 새 파지력 범위15회 완료

**[구현·실행 완료]** `research_spec.py`의 Lift 힘만 .3–2→.3–3N, Insertion 힘만 .3–3→1–5N로 변경했다. 양면 정상력 합 정의 및 나머지 설정/점수는 유지했다. `validation/grip_range_random15_20261109T134858Z/`에 seed2026110915, 독립 균등 L/P/I 각5개의 입력(inputs.csv/design/samples.jsonl), 보정·episode원자료 및 results_with_inputs.csv/json, final_summary.json, final_verification.json을 보존했다. 추가 재실행·원인 분석 없음.

6worker/동시Task child6개로15개 모두 처리,546.147s(9분6.1초). completed5, completed_physical_failure7(J0), numerical_invalid1(Push01), physical_stop2(Push03/Insertion04, robot_environment_contact). 유효J12, 미평가3은null.15개 모두 실제 scene/summary/trajectory 존재 및 재생 가능. 이전20개858파일·준비 본수집170파일 hash 전후 동일, 본수집collection_started=false. 코드/source/config/design fingerprint를새validation에 동결했다. 기존 prepared v2는 변경된 힘 범위에 대응한 신규 설계가 아니므로 그대로 실행하지 않는다.

## 2026-11-09 random20_parallel_pilot — 20회 완료, 본수집 착수 보류

**[실제 실행 완료]** `/home/rllab/selective_probing_minimal_sim/validation/random20_parallel_pilot_20261109T083332Z/`: seed20261109, NumPy2.5.3/PCG64, 독립 균등 Lift7/Push7/Insertion6. 준비 본수집 v2와 source/base fingerprint 동일, 같은 coordinator/worker/보정·캐시·Task·오류·저장 경로 사용. 6개 worker 및 동시 Task child6개 확인. 코드/물성/행동/점수/solver 변경 없음. 원본 입력 inputs.csv/design/samples.jsonl, 행별 보정·시간·용량·오류는 pilot_results.csv/json, 집계 analysis.json, 검증 final_verification.json 참조. 이 표본은 Saltelli가 아니며 본수집 데이터로 승계하지 않는다.

**[결과]** 20개 모두 완료 행, 유효 J18: completed7, completed_physical_failure11(J0). Push random05는 release_not_observed로 Jnull, Insertion random06은 insert 계획의 robot–fixture 간섭(최소−1.533mm) 사전 차단으로 Jnull. IK/수치/시스템 오류0. 실제 전면 충돌과 사전 경로 차단을 혼동하지 않는다. 오류를0점으로 대체하거나 표본을 재추출/반복하지 않았다.

**[성능 실측]** 전체614.678s(10분14.7초),117.13시도/h. 보정 포함 Task별 행평균 Lift153.121/Push90.894/Insertion226.908s. Worker 누적 처리시간500.335/498.498/614.381/493.078/509.078/454.181s(각4/3/4/3/3/3표본). 고유 질량·강성20조합이므로 cache hit0/miss20. Episode 총776,601,848B, 평균38,830,092B(37.03MiB), snapshot/보정/로그 포함 pilot 약.76GiB. 1초 간격 프로세스트리 peak RSS합6.219GiB/PSS합5.842GiB. RAM 실제 연속 최대값 보장은 아니다.

**[추정/미착수]** 현재 실패/조기 종료를 포함한 분포로3072행을 시도하는 데6worker 약22–26h, 저장약112GiB(보정 포함). 고유 보정1536개와 작은 batch의 worker 점유83.2%를 반영한 외삽이며 **3072개 유효 J를 확보하는 시간은 아니다**. 위2개 평가 미완료 조건 때문에 본수집 착수는 보류한다. 준비 본수집 v2의170파일 hash 전후 동일·episodes없음·collection_started=false 확인. 본수집/추가파일럿 자동 실행 없음.

## 2026-11-09 collection_optimization — Push 닫힘·무손실 저장·병렬 준비

**[구현·최소 검증 완료, 본수집 미실행]** 근거: `validation/collection_optimization_20261109T080341Z/`의 task_benchmarks.json, push_fixed_benchmarks.json, trajectory_parity JSON, parallel_throughput.json, estimates.json, final_verification.json, source_before/source_frozen/source_final 및 changes.patch. 현재 Lift/Push 높이=.50–.90H. Push 초기 arm=zero/fingers=zero/ctrl=zero 및 닫힌 형상 배치; close phase 제거. Lift/Insertion 개방 초기 상태 유지.

**[실측]** 기존→최적화 보정 제외 wall time: Lift93.634→76.507s, Push109.446→62.602s, Insertion423.893→354.985s. Push 닫힘만 변경한 비교73.647s; optimized child summary61.372s, 실제 coordinator cold calibration 포함80.493s(보정17.891s), 동일 캐시 재조회.000155s. Lift/Insertion 및 닫힘-only Push 대 optimized Push의 모든 저장 trajectory 배열은 정확히 일치했다. Push 준비 변경 전후 J 차이는 보존(기존.382694, 새.360731); 이후 최적화는 새 점수를 바꾸지 않았다.

**[저장]** contacts.jsonl.gz는 모든 접촉 필드와 JSON 부동소수 정밀도를 유지하는 gzip level3 스트림. 기존 plain/gzip reader 제공. NPZ 키/배열/정밀도 유지, 한 필드씩 stack/압축해 임시 메모리 절감. episode 크기 Lift96.47→36.71MB, Push84.20→21.47MB, Insertion181.57→79.41MB. 기존 데이터 수정 없음. 고정 geom/body ID·접촉 분류 cache, IK scratch 재사용, per-step 관측/충돌 검사 유지. 닫힌 반대편 패드 접촉의 −6e−19m 부동소수 오차로 차단된2회는 보존했고, gap=0인 반대 패드에만32epsilon 크기의 반올림을 구분했다. 실제 관통·환경 충돌·IK 허용오차는 완화하지 않았다.

**[병렬]** single coordinator lock, 최대6 spawned workers/BLAS·OMP1, per-row lease/독립 출력, per-calibration-key lock, 원자적 receipt/ledger, fingerprint와 용량 guard 구현. receipt 없는 중단 행·오류는 보존하고 자동 재실행하지 않는다. 6개 동시 짧은 고정 초기 제어+현재 관측/기록 workload는1worker 대비5.106배, 상태 정확히 동일. 이는 IK·Task 점수가 없는1.5sim초/worker engineering workload이며 full Task 병렬 처리량 검증과 구분한다. 실제 coordinator/worker Task smoke1회·완료행 재개0회 및 관련 회귀83개 PASS; 새 패키지 설치 없이 기존 sampler 경로의 SciPy를 테스트에 사용했다.

**[준비만]** 신규 경로 `data_collection/saltelli_closed_push_optimized_prepared_20261109T080341Z_v2/`: 원본 정규화 A/B/AB·ID·순서·물성 입력 유지, Lift/Push 높이를 새 범위로 명시 재매핑한 별도 버전. source/config/design fingerprint 동결,3072행 모두 pending·episodes 없음·collection_started=false. 앞선 prepared 버전은 테스트 기대값 갱신 이전 fingerprint로 보존하며 재개하지 않는다.

**[추정]** 기존7조건 평균에 실측 시간/용량 비율을 적용하면 순차109–112h,6worker 약22–28h(계획 여유24–36h), 출력 약105GiB. 새 표본 전체 분포/full Task 동시 부하의 측정값이 아니다. 64MiB/행+10GiB reserve=202GiB에 보정 저장 여유를 더 확보한다(조회 잔여약297.6GiB). 경로·물리 오류 가능성과 interrupted 행의 명시 복구는 남으며, 전체 Sobol 유효 데이터 확보를 보증하지 않는다.

## 2026-11-09 승인 높이·양 끝 Insertion 평가 반영 및 지정7회 실행 완료

**[구현·지정7회 실행 완료, 본수집 미실행]** 원자료: `validation/action_depth_7cases_20261109T054038Z/`의 `manifest.json`, `results.json`, `verification.json`, 각 P01–P07의 configuration/action/summary/trajectory 및 insertion_endpoints. 이 절은 아래의 높이·점수 **구현 대기** 표기를 대체한다. Lift 높이=.40–.80H, Push 높이=.40–.80H. 나머지 물성·행동·제어·안전 검사, zero 초기 자세, Insertion 상대상승60mm·슬롯.95W·목표15mm 유지.

Insertion은 초기 바닥 z층의 x양끝 모서리 정점 ID(좌[0,4,8,12], 우[48,52,56,60])를 고정한다. 각 모서리의 실제 변형 후 정점 중 최대 world z를 끝 높이로 사용하여 `d_effective=mouth_z-max(left_z,right_z)`로 평가한다. 기존 fully_out·Q_shape·해제+.3초와 leading depth/회전 기록은 유지했다. score_version=`fixed_initial_end_edges_min_depth_v1`. 제어 경로는 기존 leading depth를 계속 사용하며 점수만 변경했다.

P01 completed_physical_failure/J0(grip_force_target_not_settled), P02 completed/J1, P03 physical_stop/Jnull(robot_environment_contact, push_preapproach), P04 completed/J.3826939427273227, P05 completed_physical_failure/J0, P06 completed/J0, P07 completed_physical_failure/J0. P05/P07은 bilateral_contact_lost_lift 후 평가 완료. 사용자 결정에 따라 P05 실패 원인은 파지력 부족에 의한 정상 물리 실패로 유지하며 재분석하지 않았다. P06 기존 leading18.078229mm 대비 새 유효 깊이−4.086131mm. 원기록 J를 소급 수정하지 않았다.

추가 파일럿·IK 진단·반복 테스트·새 강성 보정 없이 지정7회만 실행했다. 저장 배열에서 initial arm qpos/ctrl=zero·qvel=0, 7개 재생 파일 존재, Insertion3개 저장 정점과 평가 깊이 일치를 확인했다. 기존 validation/data_collection 파일11,114개의 크기·mtime 변화0, 실행 중 source fingerprint 변화0. 원자료 내용 전체의 새 hash 감사나 Viewer 실행을 했다는 뜻은 아니다. P03 안전 중단은 남으며 전체 범위 안전성/물리 타당성/본수집 준비 완료를 주장하지 않는다. 기존 Saltelli 설계는 이전 높이 범위로 보존했고 이번에 생성·재개하지 않았다.

> 연구 승인 기준은 [RESEARCH_DECISIONS.md](RESEARCH_DECISIONS.md), 새 대화의 시작점은 [CHAT_HANDOFF_LATEST.md](CHAT_HANDOFF_LATEST.md).
> 이번2026-11-09 갱신은 문서만 수정했다. 실제 최신 검증 실행은2026-11-08 기록이며 아래 최신 절에서 승인·구현·검증·대기를 구분한다.

<details>
<summary>이전 정리 머리말 보존 — 현재 상태가 아닌 당시 표기</summary>

> 아래 과거 정리 절은 저장 파일·소스·프로세스 확인과 문서/캐시 정리만 수행했던 기록이다. **새 MuJoCo/IK/보정/수집/학습 실험과 테스트 실행 없음.** 최근 물리 실행 폴더는 2026-11-04 기록이다. 뒤의 역사 본문은 각 당시 상태이며 이 절보다 우선하지 않는다.

</details>

## 2026-11-09 문서 인수인계 갱신 — 현재 사실과 구현 대기

**[이번 작업: 문서만 갱신]** 코드/설정 수정, 시뮬레이션·테스트·강성 보정·본수집, 데이터 삭제는 수행하지 않았다. 아래 실행·테스트 수치는 **기존 2026-11-08 저장 기록을 재확인한 것**이다. 루트는 Git 저장소가 아니고 로봇 모델의 nested Git status는 변경 없음이었다. 현재 source/config/모델 hash는 기존 `verification.json`의 source_fingerprints와 모두 일치했다. 수집·Task Python 프로세스는 확인 시 실행 중이지 않았다. 이는 시점 점검이며 lock 파일만으로 판단하지 않았다.

### 승인 연구설계와 실제 구현의 차이

| 항목 | 최신 승인 | 실제 구현 확인 | 상태 |
|---|---|---|---|
| Lift 파지 높이 | **0.40–0.80H** | `minimal_scene/research_spec.py:30`은0.30–0.70H | **구현 대기·새 범위 미검증** |
| Push 접촉 높이 | **0.40–0.80H** | `minimal_scene/research_spec.py:31`은0.20–0.80H | **구현 대기·새 범위 미검증** |
| Insertion 좌우 끝 평가 | 덜 삽입된 쪽의 깊이 사용 예정 | `insertion_geometry.py:14`/`research_tasks.py:225`는 단일 inside_leading_depth | **정점·축·좌표계 등 정의 검토 및 구현 대기** |
| Insertion 상승/슬롯 | 상대60mm / .95W 유지 | config=.06/.95, 연구 규약 상수=.95 | **구현·과거 검증 완료** |

현재 Insertion의 `inside_leading_depth_m`는 slot mouth 기준 좌표에서, finite aperture 안에 들어온 정점 중 **최저 z**로 구한 값이다. 좌우 끝을 별도로 계산하거나 덜 삽입된 쪽을 고르지 않는다. 현행 J=1과 depth18mm 기록은 **구현 전의 기존 정의**이며 새 평가를 통과한 결과가 아니다. 정확한 ‘좌우’·정점 집합·삽입축·회전/변형·한쪽 aperture 이탈 등의 처리는 아직 정하지 않았다.

### 최근 IK 안정화와 검증 결과 (이전 높이 범위·이전 평가 정의)

검증 루트: `validation/ik_stabilization_20261108T223757/`. `final_results.json`, `verification.json`, 각 episode의 config/action/summary/trajectory 및 source_frozen을 읽어 확인했다. 원인별 수정·재검증23회, 조건별 최신10개에서 **유효 J8(0점2), 기록된 IK0, numerical_invalid0, 안전 불가2**다. 기록된 경고/element inversion도0이다. 이는 전체 행동 영역의 안전성·실물 타당성 보증이 아니다. 기존 회귀47개와 저장상태 IK/경로 진단 통과는 과거 검증이며 이번에 다시 실행하지 않았다.

| 조건 | 저장 종료 상태 | J | 검증 루트 아래 경로 | 해석 |
|---|---|---:|---|---|
| REP_LIFT | completed | 1.000000000 | `round5_lift/REP_LIFT` | 평가 완료 |
| REP_PUSH | completed | 0.610543187 | `round1/REP_PUSH` | 평가 완료 |
| REP_I60 | completed | 1.000000000 | `round5_insertion/REP_I60` | 기존 깊이 정의로 평가; 직립 삽입 성공 보증 아님 |
| I60_P01 | physical_stop | null | `round2/I60_P01` | 기존 0.30H; 추종 오차로 작업대 접촉, 새 승인 범위 밖 |
| I60_P02 | completed | 1.000000000 | `round3/I60_P02` | 0.70H; 새 Lift 상한0.80H 검증은 아님 |
| I60_P03 | geometry_blocked | null | `round1/I60_P03` | 기존 0.20H; 고정 orientation/형상 간섭, 새 승인 범위 밖 |
| I60_P04 | completed | 0.382693943 | `round1/I60_P04` | 평가 완료 |
| I60_P05 | completed_physical_failure | 0.000000000 | `round4/I60_P05` | 상승 중 양측 접촉 상실; 파지력 부족 인과 확인 필요 |
| I60_P06 | completed | 1.000000000 | `round4/I60_P06` | 기존 깊이 정의로 평가; 회전/관통 검토 필요 |
| I60_P07 | completed_physical_failure | 0.000000000 | `round4/I60_P07` | 상승 중 양측 접촉 상실 후 유효 물리 실패 평가 |

**[구현 완료·과거 검증 완료]** DLS 성공 경로 유지 + 실패 시 line-search/적응 damping/관절 경계 처리/결정적 seed, Cartesian 우선 및 같은 종점의 제한된 관절 경로, Lift 준비 정착·테이블 여유에 따른 느린 접근, 실제 하단15mm footprint Align, 전 step Transport 정점/벽 접촉 관측, 명시 error_kind 기반 IK 집계. actuator·관절 제한·물성·기존 점수는 유지했다. arm qpos/ctrl=zero와 qvel=0으로 시작한다. 엔지니어링 배치는 Lift 작업면+40mm/Insertion+80mm이며 **이80mm는 파지 후 상대 상승60mm와 별개**다. 정적 gate는 로봇 형상 검사이고 실제 Flex 접촉·변형은 runtime 기록으로 확인한다.

**[미해결]** P01은 IK 계획을 통과해도 actual joint5와 command 차이 .03707rad로 접촉했다. P03은 고정 Push orientation/형상 간섭이며 사전 geometry gate로 차단됐다. 사용자는 기존 제어와 고정 orientation을 유지하기로 결정했다. 단, P01의0.30H와 P03의0.20H는 **신규 승인 범위 밖의 역사 검증 조건**이므로 미래 새 범위의 실패 사례로 그대로 집계하지 않는다. 새 범위의 안전성은 아직 검증하지 않았다.

**[P05: 확인 사실/원인 가설 구분]** 저장 `round4/I60_P05/summary.json`은 `completed_physical_failure`, `failure_reason=bilateral_contact_lost_lift`, J=0, fully_out=true, 실제 접촉 해제 후 약0.3초 평가를 기록한다. 입력은200g/.4N/mm/μ=1, 파지력명령.3N·높이.50H·기울기−10°. 파지 정착 정상력은 좌.164551N/우.123094N, 합.287645N이며 force_settled=true다. **확인된 것은 상승 중 접촉 상실과 유효한 물리 실패 평가**다. 파지력 부족이 직접 원인이라는 단정은 보류한다. 후속 승인된 조사에서 저장된 정상·접선력/마찰 이용률·중량 지지·상대 미끄러짐·자세 추종을 시간상 대조해야 한다. 이번 문서 갱신은 인과 검증을 완료한 것이 아니다.

**[Insertion 물리 품질 미해결]** 대표/P06의 기존 평가 깊이는18.552/18.078mm, 최종 물체 회전29.429/29.292°, 최대 관통.779/2.008mm다. 운반 중 벽 접촉0, 최소 실제 여유13.223/25.474mm였다. J=1만으로 직립 삽입 성공을 주장하지 않는다. 새 좌우 끝 평가 점수는 미계산·미구현이며 기존 J를 소급 변경하지 않는다.

### 수집 준비와 다음 세션 경계

준비용 경로: `data_collection/saltelli_ik_recovery_prepared_not_ready_20261108T223757_v3/`. 저장 manifest의 ready_for_execution=false, rows/episodes 없음, 실행0을 확인했다. 원본3072개 ID·값·순서·A/B/교환행 보존과 코드/config guard는 과거 검증 완료다. **하지만 해당 설계는 이전 높이 범위이고, 아직 새 높이 범위·새 평가 정의에 대응한 준비 버전이 아니다.** 준비 폴더가 있다는 이유로 실행하지 않는다. 기존 source fingerprint가 일치하는 것과 최신 연구 결정을 구현했다는 것은 다르다.

다음 코드 작업의 구현 대기: 승인 높이 범위와 관련 검증/테스트/정규화 반영, 새 구조화 표본·수집 버전 정합성 결정, Insertion 끝·축 정의 후 평가 구현, P05 원인 확인, 새 범위 소규모 검증. 범위 변경으로 P01/P03이 자동 해결됐다고 주장하거나 기존 표본을 조용히 재매핑/삭제하지 않는다. 이번에는 문서 갱신만 했으며 기존 데이터·fingerprint·원본 코드·실행 기록은 보존했다.

아래 절들은 날짜별 역사와 기존 구현 근거로 유지한다. 최신 승인/구현 대기 상태는 이 절과 RESEARCH_DECISIONS의2026-11-09 절이 우선한다.

---

## 최신: PiPER IK·경로 안정화 검증 및 남은 안전 불가 조건

**[코드 구현·실제 검증 완료, 전체 본수집 준비 미완료]** 원자료 `validation/ik_stabilization_20261108T223757/`. 수정 전 코드/설정은 source_before, 각 실행 코드는 round별 source_frozen 및 candidate_v4에 보존했다. 총23회 원인별 수정·재검증 시도를 보존했고, 아래는 조건별 최신10개 결과다. 이전 실패를 삭제하거나 정상 결과로 덮어쓰지 않았다. 최종 선택과 정확한 버전·입력·실측 운동/회전/추종오차는 final_results.json을 따른다. 단일 fingerprint로 모두 실행했다고 주장하지 않는다.

| 조건 | Task | 최신 상태 | J |
|---|---|---|---:|
| REP_LIFT | lift | completed | 1.000000000 |
| REP_PUSH | push | completed | 0.610543187 |
| REP_I60 | insertion | completed | 1.000000000 |
| I60_P01 | lift | physical_stop | null |
| I60_P02 | lift | completed | 1.000000000 |
| I60_P03 | push | geometry_blocked | null |
| I60_P04 | push | completed | 0.382693943 |
| I60_P05 | insertion | completed_physical_failure | 0.000000000 |
| I60_P06 | insertion | completed | 1.000000000 |
| I60_P07 | insertion | completed_physical_failure | 0.000000000 |

**[확인된 원인]**
- 낮은 파지 접근의 이전 목표는 관절2 하한/관절3 상한에서 반복 clipping됐고, 독립 bounded 다중 seed 탐색에서도 기존 endpoint에 약5–10mm 위치 잔차가 남았다. 전역 도달 불가능의 수학적 증명은 아니며, 기존 zero 근접 작업 배치가 부적절하다는 근거다. 목표 오차를 허용해 통과시키지 않았다.
- 이전 대표 Align/P06 Tilt 목표는 실제로 도달 가능한 해를 확인했다. 기존 DLS는 잘못된 손목 분기에서 정체/발산했지만, 수정 solver는 동일 pose·관절 제한에서 각각 위치 잔차 약6.6e−9/2.0e−9m로 수렴했다. 이는 정적 IK 잔차이며 실제 로봇 추종 정확도가 아니다. q_actual/q_cmd/seed/target/R/Jacobian 최소 특이값·조건수/400회 오차추이·clipping은 diagnostics에 저장했다.
- Cartesian 중간점에서 해가 끊겨도 같은 종점의 작은 관절 경로는 존재했다. Lift(삽입용 상승) fallback은 정적으로 회전 편차 .261°/XY1.35mm, Insert fallback은1.649°/XY1.753mm·단조 하강·충돌 gate 통과를 확인했다.
- P01은 최신 IK 계획을 통과했지만 실제 q5가 명령보다 .0370702rad 벗어나 계획 여유1.608mm를 소진했다. controller 추종 문제이며 파지 전이므로 파지력 부족으로 해석하지 않는다. P03은 고정 orientation의 닫힌 손가락이 낮은 접촉 높이에서 작업대에 간섭한다. 새 검증에서는 실제 충돌 전에 geometry gate로 차단했다.

**[실제 수정]** `grasp_insertion_geometry.solve_pose`: 정상 경로의 기존 local DLS를 먼저 유지하고, 실패 시 adaptive damping/accepted-descent line-search/관절 경계 방향 처리/결정적 손목 seed 후보를 사용한다. 최종 위치·회전 허용오차와 관절 범위는 유지한다. task_pose_segment는 Cartesian 우선, 필요한 경우 같은 종점의 관절 경로를 사용한다. Insert 대체 경로는 XY편차≤2mm·목표 orientation 편차≤3°·단조하강일 때만 허용하며 로봇 충돌 gate도 그대로 통과해야 한다. endpoint IK 오차 기준 완화가 아니다.

**[경로/배치 엔지니어링 변경]** 초기 arm/ctrl=zero, qvel=0 유지. Lift 작업면은40mm, Insertion 작업면은80mm 높였으며 초기 손가락 형상에서 table 전면이 벗어나도록 환경을 전진 배치했다. Push 배치40mm는 유지했다. 이는 초기 환경 좌표 변경이며 **파지 후 Insertion 상승은 계속60mm**, 슬롯 .95W·삽입깊이15mm도 유지한다. 빈 그리퍼는 작업면에 맞게 먼저 상승·정착한다. Lift는 home 기준 orientation과 pad 변환으로 목표를 일관되게 계산하고 낮은 proximal pad를 피하는 fore-aft 접촉 위치 및 좁은 여유 구간의 .005m/s 접근을 사용한다. 기존 rise/hold/점수와 actuator 설정은 바꾸지 않았다. Insertion Align은 실제 하단15mm 정점 footprint 중심을 사용한다. 정적 gate는 robot geometry 검사이며 실제 Flex는 runtime transport guard와 전 step 정점 관측으로 확인한다.

**[오류 분류 수정]** collect_preliminary.is_ik는 메시지의 독립 단어 IK뿐 아니라 error_kind=ik도 확인한다. 새 경로 오류 문구가 품질 통계에서 기타 오류로 잘못 집계되는 문제를 수정했다. 원래 결과·J·실행 기록은 수정하지 않았다.

**[사용자 명시 결정]** P03 고정 orientation 유지, P01 기존 제어 유지. P01 EE 오차 피드백은 도입하지 않았다. 이 두 안전 불가 조건은 J=null이며 정상 물리 실패 J=0과 구분한다. P05/P07은 상승 중 접촉 상실 후 실제 해제+.3초 평가를 완료한 유효0점이다.

**[남은 물리 품질]** 대표 Insertion은 평가 leading depth18.552mm·J=1이나 최종 물체 회전29.429°, 최대 관통.779mm다. P06도 depth18.078mm·J=1이나 최종 회전29.292°·관통2.008mm다. 곧게 정상 삽입됐다는 보증이 아니다. 운반 중 벽 접촉은 두 실행 모두0이며 최소 실제 envelope 여유는13.223/25.474mm다. 대표 EE 최대 추종오차는 Lift4.064/Push5.175/Insertion7.615mm로 정적 IK 오차와 구분한다. numerical_invalid와 기록된 inversion/solver warning은 없었다. 이를 실물 타당성의 증거로 간주하지 않는다. 물성/접촉 모델·점수를 성공률 개선 목적으로 튜닝하지 않았다.

**[소프트웨어 검증]** 기존 회귀47개 통과, 저장된 도달가능 IK2조건·60mm 상승 대체 경로·제한된 삽입 대체 경로·명시 error_kind 분류 진단 통과. 광범위한 실험 discovery, 개발441/독립882, MLP/Sobol은 미실행이다. 기존 보정값을 재사용했으며 새 강성 보정은 실행하지 않았다. 각 질량/목표 k의 보정값은±5% 이내다.

**[본수집 미실행·착수 보류]** 새 준비 collection은 `collection_prepared_final.json`을 따른다. 원래3072개 설계 파일을 byte 그대로 복사하고 새 base_config/source fingerprint를 동결한다. 이전 v2/v3 결과를 승계하지 않으며 rows/episodes/collector.lock 없이 실행0이다. mode/설계/코드·설정 guard를 read-only prepare로 확인하고, 변경된 과거 준비 버전은 fingerprint guard가 거부하는 것도 확인한다. P01/P03의 유효J 누락이 예상되므로 직접 Sobol 준비 완료로 판단할 수 없다. 안전 불가 행 삭제/J=0 대체/범위 축소를 하지 않는다. 과거 준비 버전도 삭제하지 않는다.

---

## 최신: Insertion 상대 상승 60mm 및 극단7개 검증

**[사용자 승인·코드 구현 완료]** `minimal_scene/config/research_b3_b5.json`의 `execution.insertion_lift_m`만 .04→.06m로 변경했다. `_run`은 파지 후 실제 EE 위치에 이 상대 거리를 더한다. 초기 zero 자세, 슬롯 .95W(42.75mm), 삽입 깊이15mm, 물성·행동 범위·점수·IK·접촉 검사는 유지했다. Lift/Push 실행 코드는 수정하지 않았다.

**[실제 검증 완료·전체 정상화 실패]** 새 원자료: `validation/insertion_lift60_20261108T221351/`. 대표 `REP_I60`와 `I60_P01`~`I60_P07`, 정확히8회 Task 시도이며 추가 재시도/새 강성 보정/본수집은 하지 않았다. 기존 유효 보정 기록을 질량·목표 k별로 재사용했으며 출처·hash를 `calibration_provenance.json`에 보존했다. 대표80g/.5 보정 기록은 과거 protocol.solref=.02인 기존 기록(.500584508N/mm)을 그대로 사용했다. 극단 보정 기록은 .004 프로토콜이며 .4→.408775507(200g),1→1.012858819(10g),1→1.023088061(200g)N/mm로 모두±5% 이내다. 이번에 재측정한 강성으로 표현하지 않는다.

대표 결과: command lift60mm, 정착 종료 실제 EE 상승58.004mm, 물체 중심 world z=.244084690m, 최저 정점 z=.220403600m. 상승 후 충돌 envelope의 벽 상단 여유27.993mm. Transport 전체 step 관측의 최소 여유18.158mm, 벽 접촉0. 실제 정점 관측은 검증 스크립트의 읽기 전용 Observer로 수행했고 추가 physics step이나 제어 변경은 없다(`audits/REP_I60.json`). 물체 회전은 Lift1.094°,Transport2.527°,Tilt6.010°,실행구간 최대6.184°. 양측 접촉 유지, 파지 정착 힘 합2.878N(명령3N). 그리퍼 기준 물체 중심 변화는 운반 종료4.307mm/기울임 종료5.198mm로 남으며 순수 표면 slip 거리와 동일시하지 않는다.

**[검증 실패]** 대표는 Tilt 정착 직후 **Align의 Cartesian IK 계획**에서 실패했다(`research_tasks.py:446→move:276→pose_segment→solve_pose`). 기록 termination_phase=tilt는 다음 phase 전 계획 실패이기 때문이다. J=null, Align/Insert/Release/평가 미실행. 이전90.45° 회전이 수행 구간에서는 재현되지 않았지만 전체 삽입 해결로 판단하지 않는다.

| 고유 ID | Task | 종료 상태 | J | 실제 중단 원인 |
|---|---|---|---:|---|
| REP_I60 |Insertion|execution_error|null|Align 계획 IK|
| I60_P01 |Lift|execution_error|null|0.30H 접근 IK, 파지 전|
| I60_P02 |Lift|completed|1.0|상승·유지 평가 완료|
| I60_P03 |Push|physical_stop|null|준비 전진 중 로봇–작업대 접촉4개; 물체 접촉 전 안전 중단|
| I60_P04 |Push|completed|.383083873|실제 해제+.3초 평가 완료; 물체 회전26.44°|
| I60_P05 |Insertion|execution_error|null|0.50H 접근 IK, 파지 전|
| I60_P06 |Insertion|execution_error|null|Transport 후 Tilt 목표 IK; 운반 최소 여유28.222mm, 벽 접촉0|
| I60_P07 |Insertion|execution_error|null|0.50H 접근 IK, 파지 전|

전체8개에서 IK5, 안전중단1, 유효 J2, numerical_invalid0. 저장 경고 counter는0이고 inversion 보고는 없다. 오류·평가 미완료는 J=0으로 바꾸지 않았다. 원래 지정7개 진단의 물성/행동은 `manifest.json`과 각 `inputs`/episode action에 기록돼 있다. 같은 P번호의 과거 실험과 혼동하지 않는다.

**[본수집 준비 실패/미실행]** 낮은 높이의 접근 IK, Push 작업대 간섭, Insertion Tilt/Align 경로 IK가 남는다. 상승 높이만으로 전체 경로 문제가 해결되지 않았다. 향후 최소 경로 진단이 필요하지만 이번 작업에서는 추가 경로 변경이나 자동 재시도를 하지 않았다. 기존 수집/과거복구5428개 파일의 크기·mtime 보존을 확인했고 source_before/source_frozen을 보존했다.

**[Viewer 재생 가능]** 각8개 episode에 scene.xml/trajectory.npz/summary.json이 있다. 기존 replay에 episode 경로를 주면 상태·J가 표시된다. ffmpeg 및 imageio/imageio_ffmpeg/cv2/av가 없으므로 환경 설치 없이 MP4 생성은 생략했다. 오류 episode는 정상 동작 영상으로 표기하지 않는다.

---

## 2026-11-08 Task 복구 검증 — 이전 정리보다 우선

**[사용자 승인]** zero arm 초기 자세를 유지한 최소 IK/경로 복구와 대표 소규모 검증, Insertion gap=.95W(42.75mm). **3,072회 수집은 이번 작업에서 금지·미실행**이다. 아래 기존 “3개 모두 실패/새 실험 없음”은 이번 복구 전의 기록이다.

**[실제 검증 완료]** 과거 원자료를 재확인: `physical_operation_20261103T145607/lift_clearance` J=.974125, `push_release` J=.241125, `insertion_dt025` J=.02017584. 모두 completed지만 완전 성공을 뜻하지 않는다. 당시 Insertion 평가 깊이는 약 .303mm였다.

| Task | 이번 정상 평가 기록(validation/ 아래) | J | EE 최대 이동/물체 중심 최대 이동 | 최대 접촉 관통 |
|---|---|---:|---:|---:|
| Lift |task_recovery_20261108/lift|1.0|58.970 / 53.854mm|.165mm|
| Push |task_recovery_20261108/push_workspace/push|.606440875|130.315 / 68.026mm|.561mm|
| Insertion |task_recovery_20261108/refined/insertion|1.0|71.801 / 40.714mm|.823mm|

이동량은 기록된 첫 프레임에서의 최대 유클리드 거리로, 총 이동 경로 길이가 아니다. 세 실행 모두 arm qpos/ctrl=zero, fingers=.035/−.035, qvel=0으로 시작하고 초기 관통 없이 생성됐다. numerical_invalid/element inversion 없이 평가 완료됐다. 물성/행동/점수·원본 로봇·강성 보정은 유지했다. 실행 중 점진적으로 수정했으므로 세 결과의 fingerprint는 서로 다르며 각 `source_frozen`, manifest, 입력을 기준으로 재현한다. 총 **7회 Task 시도**(첫3개, refined2개, push_final1개, push_workspace1개)를 모두 보존했다. 마지막 Push 외의 실패 기록도 삭제하지 않았다.

**[확인된 원인과 변경]**
- Lift: 특이점인 zero home에서 물체 정착의 미세 XY 변위를 쫓는 접근과, 실제 위치/이전 명령 seed가 섞인 상승 원점이 문제였다. 명목 배치 XY를 사용하고 명령 FK로 상승 원점을 통일, 101개 상승 IK 경로점을 이전 해로 순차 초기화했다. 파지·상승·4초 유지 및 기존 height tracker/점수는 유지했다. 물체 반복 생성 루프는 발견하지 못했다. 저장 Viewer는 궤적 끝에서 반복하므로 짧은 실패 episode 반복은 재생처럼 보일 수 있으나 사용자 관찰의 직접 원인으로 단정하지 않는다.
- Push: 한 timestep의 접촉 공백으로 push loop가 종료되던 구조를 실제 .3초 해제 관측으로 수정했다. near-base 경로의 잘못된 연속 해가 q5 하한(−1.22rad)에 가까워지는 IK 실패도 재현했다. 테이블/물체를 40mm 높이고, 물체 길이+5mm(45mm에서는50mm)만큼 전진 준비 공간을 확보했다. home orientation과 명령 FK를 일관되게 사용하며 비접촉 상승·높이 정렬·전진 후 접근한다. 로봇 초기 관절은 변경하지 않았다. 기존 공통 bounded DLS(400회)를 사용하되 Push 종료 오차는 위치5μm/회전5μrad로 기존 combined1e−5보다 느슨하지 않다. 전체80mm 진전 구간의161개 정적 경로점도 확인했다. 최종 +x66.469mm, 옆방향2.813mm, 목표오차4.514mm; actual release19.4225s 이후 .3s 평가,70mm 목표·마찰·질량·점수 유지.
- Insertion: Cartesian 중간 경로에서 실패하던 transport를 기존 joint tilt 보간과 같은 종점·관절 제한·충돌 gate로 연결했다. tilt/transport 도중 orientation은 일정하지 않으며 max deviation을 기록한다. 회전·운반 이후 실제 관절이 정착되기 전에 다음 보정을 시작하던 문제에는 기존 명령을 유지한 속도 정착 확인(최대2s, |qvel|<.02rad/s 연속.1s)을 추가했다. 슬롯은 research_spec 공통 .95W 계산과 scene 일치 검사로 적용했다. gap 비율 없는 과거 고정-gap 개발 설정/보관 scene은 변경하지 않았다.

**[물리 품질 미해결]** Insertion J=1은 승인된 leading depth16.794mm와 shape 점수의 결과다. 평가 시 물체 회전은 약90.45°이고 aperture 안에 있는 꼭짓점은23/64, 그중 입구 아래8개다. 곧게15mm 삽입됐다는 뜻이 아니다. 최대 접촉 관통 .823mm, 관측 최소 element volume ratio .6688도 추가 물리 검토가 필요하다. Push도 최대 관통 .561mm가 남는다. 경고/반전 없음만으로 실물 타당성을 확정하지 않는다. 점수 정의를 임의 변경하지 않았다.

**[소프트웨어 검증 완료]** 회귀 테스트47개 통과: `test_recovery_ik`, `test_approved_zero_pose`, `test_initial_pose_capture`, `test_initial_layout`, `test_collection_guards`, `test_preliminary_collection`, `test_saltelli_collection.CollectionTests`, `test_research_spec`. 고가의 전체 discovery는 실행하지 않았다. 원본 data_collection·과거 검증·zero_home의4930개 파일 크기/mtime 보존 확인; Saltelli 입력 재생성 없음.

**[본수집 준비 미완료]** 대표 조건 복구와 전체 행동/물성 범위의 경로 안정성은 다르다. 새로운 경계 조건 검증과 Insertion 회전 검토가 필요하다. `collect_preliminary.prepare()`는 원본 `base_config.json`을 복사하므로 새 output 폴더만으로 zero 자세/새 배치/.95W가 적용되지 않는다. 승인된 새 base config와 별도 collection provenance를 준비해야 하며 기존 입력3072개는 그대로 재사용하고 이전 자세의 결과를 승계하지 않는다. 이 작업은 collector를 수정/실행하지 않았다.

Viewer(창을 닫으면 다음 기록, 새 물리 실행 아님):
```bash
cd /home/rllab/selective_probing_minimal_sim
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py validation/task_recovery_20261108/lift validation/task_recovery_20261108/push_workspace/push validation/task_recovery_20261108/refined/insertion
```

---

## 현재 요약

- **[코드 구현 완료]** `research_tasks.py`가 Lift/Push/Insertion을 실행한다. `research_spec.py`의 물성/행동/점수, position actuator 기반 접촉 정상력 servo, 실제 접촉 해제 관측을 재사용한다.
- **[사용자 승인·실제 검증 완료]** 새 초기 arm qpos/ctrl=[0,0,0,0,0,0], qvel=0, 손가락 qpos=[.035,−.035]m. `research_initial` keyframe 사용. EE=(.054955516,.001416474,.203410921)m.
- **[검증 실패]** 최신 `validation/zero_home_validation_20261104/` 대표 3개가 모두 execution_error/IK, J=null. 신규 극단 3개 및 zero-pose Saltelli는 **미실행**.
- **[실제 확인]** 현재 collector/Task/replay Python 프로세스 없음. lock 파일이나 row의 running만으로 프로세스 생존을 판단하지 않는다. 이번 작업에서 프로세스를 중단/재개하지 않았다.
- **[미해결]** 파지·접근/운반의 IK 안정성, Push 실효 이동, 유의미한 Insertion 깊이, 실물 접촉·재료·힘 보정. zero 초기 자세도 특이점 근처이며 환경 평행이동만으로 전체 Task를 해결하지 못했다.

## 1. 현재 실행 환경과 코드

Python `/home/rllab/selective_probing_sim/.venv/bin/python`, MuJoCo 3.13.0, NumPy 2.5.3를 설치 메타데이터로 확인했다. 주 venv의 SciPy 배포 메타데이터는 없으며, 원본 collection의 `sampler_packages/scipy-1.16.3.dist-info`가 존재한다. **고정 입력 재사용에는 새 SciPy 표본 생성이 필요 없다.** 환경을 설치/변경하지 않았다.

프로젝트 루트는 Git 저장소가 아니며 `robot_models/mujoco_menagerie/.git`만 존재한다. 모델 HEAD=`4d038b3feae26ec82b46a4d586379114012a8ac7`, 읽기 status 출력은 비어 있었다. 실제 코드 버전은 각 run의 `source_frozen`, provenance, hash와 비교한다.

| 코드/설정 | 실제 역할과 주의 |
|---|---|
| research_tasks.py | `_run/run`, 상태·제어·경로·평가·예외. config에 initial_pose가 있으면 research_initial, 없으면 legacy development_open으로 돌아감 |
| build_piper_scene.py | original piper.xml 유지, table/flex 및 승인 qpos/ctrl의 research_initial key 생성 |
| initial_layout.py | home_state와 FK 기반 전면/접촉 프레임 배치. initial_arm_qpos 없으면 과거 home keyframe fallback 존재 |
| research_spec.py | 현행 균등 물성/행동 범위·점수·servo·mass_matches. m=.01–.2kg,k=.4–1,μ=.1–1; Insertion 높이 .5–.9 |
| grasp_development.py / push_development.py | 이름은 legacy지만 solve_vertical_pose / solve_offset은 현재 실행기가 import하므로 삭제/이동 금지 |
| grasp_insertion_geometry.py | solve_pose, pose_segment, 수직 grasp orientation, collision gate, 같은 종점으로의 joint tilt route |
| material_calibration.py | 실제 압축률·면 정상력으로 k_eff 추정, E 보정; 수치 기준 유지 |
| collect_preliminary.py | 명시된 개별 실패는 계속, 저장/시스템/무결성 오류는 중단. 버전·표본·lock·공간 검사 |
| collect_saltelli.py | 공통 EpisodeExecutor/보정 cache. 자체 Collection.run의 옛 pilot-stop 규약은 preliminary 진입점과 다름 |
| replay_episode.py / initial_pose_capture.py | 저장 궤적 재생 / qpos와 ctrl을 구분하는 무물리 수동 자세 기록 |

`config/research_b3_b5.json`은 initial_pose=zero, initial_layout=home_contact_frames를 담는다. fixture의 원래 절대좌표는 template이며 runtime에 평행이동된다. fixture.solref의 원래 .02 값도 contact_model.solref=.004에 의해 override된다. calibration=null이므로 이 config를 그대로 실제 실행하지 말고 보정 경로가 있는 저장 입력을 확인한다. default timestep=.0005는 모든 Task의 최종 dt 보증이 아니다. collector는 Lift/Push .0005, Insertion .00025를 명시한다.

## 2. PiPER 초기 자세 및 배치 변경 이력

1. **[역사]** 이전 runner는 development_open으로 arm=[0,1.57,−1.3485,0,0,0]을 사용했다. EE=(.370119754,.001414594,.382651036)m. 초기 q5=0이고 조건수 약2.18e10이었다.
2. **[실제 검증 완료]** README 기본 Viewer의 Menagerie `scene.xml`은 명시 keyframe 없이 MjData/qpos0로 시작한다. arm=zero, EE=(.054955516,.001416474,.203410921)m. ctrl=0만 보고 추정한 것이 아니다.
3. **[사용자 승인]** `validation/piper_initial_pose_selected.json`의 arm_qpos_rad=zero와 최신 사용자 확인이 일치했다. capture 파일의 task_initial_pose_approved=false는 자동 저장 당시 flag이며 이후 사용자 명시 승인을 부정하지 않는다. 그 파일은 덮어쓰지 않았다.
4. **[코드 구현·실제 검증 완료]** research_initial을 생성해 새 config의 runner와 환경 FK가 같은 zero arm 자세를 사용한다. 기존 개방폭 .035/−.035m, qvel=0, ctrl=[0,0,0,0,0,0,.035]를 trajectory 첫 프레임에서 확인했다. 원본 robot/base/actuator/IK는 변경하지 않았다.
5. **[실제 검증 완료]** zero 자세의 초기 σ_min≈7.83e−10, 조건수≈2.24e9. joint2=0은 하한, joint3=0은 상한이다. 접힌 모습이 수치적으로 좋은 IK seed를 뜻하지 않는다.

현재 배치는 Lift=열린 distal pads의 파지 영역, Push=닫힌 finger 전면 5mm 앞, Insertion=기존 수직 orientation과 home wrist에 대응하는 접촉 영역을 기준으로 한다. 물체/작업대/슬롯을 함께 평행이동하며 형상은 보존했다. 고정 reference height ratio는 L/P=.55,I=.8이며 실제 행동 height 범위를 바꾸지 않는다.

| 최신 zero run | 물체 중심(m) | 작업대 중심(m) | EE→물체 중심 거리 |
|---|---|---|---:|
| Lift | (.174529,.001416,.212120) | (.274529,.000016,.179120) |119.890mm|
| Push | (.218318,.001416,.212120) | (.318318,.000016,.179120) |163.594mm|
| Insertion | (.174986,.001416,.190111) | (.274986,.000016,.157111) |120.765mm|

Insertion mouth=(.214986,.001416,.192111)m。EE 원점은 손목이고 손가락이 앞으로 뻗어 있으므로 이 중심 거리를 접촉면 간격으로 혼동하지 않는다. `static/*/initial_check.json`은 초기 관통 0을 기록한다.

## 3. 최신 대표 3개 — zero_home_validation_20261104

근거: `verification.json`, 각 Task의 summary/trajectory/configuration/initial_layout/scene.xml/events/traceback.

| Task | 실제 실행과 직접 실패 위치 | EE 최대 이동 | 물체 최대 이동 | J |
|---|---|---:|---:|---|
| Lift | 접근 경로 생성의 solve_pose, t=.5s; 파지/상승 명령 전 |0mm|.621mm|null|
| Push | lateral_align의 첫 .9mm 경로점; 접촉 전 |약0mm|.888mm|null|
| Insertion | 파지·40mm 상승 실행 후 슬롯 transport 경로 생성 |37.789mm|35.974mm|null|

모두 execution_error이고 수치 경고/요소 반전/로봇–테이블 접촉은 0이었다. 작은 물체 이동은 정착을 포함한다. Insertion summary의 termination_phase='lift'는 **다음 transport의 경로 생성이 transition 전에 실패**했기 때문이다. 실제 실패 함수를 traceback으로 판별한다.

- Lift: `IK target not reached [0.0549595056,0.0013929966,0.2034107783] err=.0007541537`.
- Push: `[0.0549555161,0.0023164744,0.2034109213] err=.0008986343`.
- Insertion: `[0.0750118390,0.0009885731,0.2411996977] err=.0000962483`.

**[추정/가설]** 손목 특이점과 제한 경계, 고정 orientation, seed·실제 상태 차이가 수렴을 어렵게 한다. **[미확인]** 실패 내부 반복의 clipping/최종 잔차 분해·도달 불가능성. 반복 이력이 없어 이를 확정하지 않는다. 최신 zero 대표 검증 실패 때문에 새 극단 파일럿 P01–P03과 새 3,072회 collection은 실행하지 않았다.

## 4. 이전 배치 검증 — 최신 zero 결과와 혼합 금지

| 기록 루트(validation 아래) | Lift J | Push J | Insertion J/오류 |
|---|---:|---:|---|
| failure_evaluation_20261103T201659 |.9745|null(요소 반전)|.0201600;15mm 실패|
| home_gripper_front_20261104 |1|8.438e−15|null;상승 경로 +34mm 점 IK|
| home_contact_frames_20261104_r1 |null;접근 IK|8.440e−15|.0204527;전 과정 평가 완료|

마지막 old-home 접촉 프레임 배치에서 Insertion 파지 종료 EE 이동은43.35→.285mm로 줄었으나, Push는 EE6.15mm 이동에도 joint4/6 약−72°/+70°였다. 이전 절대좌표로 돌아가서가 아니라 offset+고정 orientation을 특이점 가까이에서 맞추는 경로의 문제였다. `home_contact_frames_20261104/`(r1 없음)는 정적 준비 중 null mass 처리 누락으로 멈춘 자료이며 Task 실행 3회로 세지 않는다.

## 5. Lift 첫 상승 IK 조사: 확인과 가설

v3 lift_0056–0063은 모두 force_settled=true, 양측 접촉 유지, rise 프레임 0, offset0의 첫 solve_vertical_pose에서 중단했다. q_seed=마지막 arm_reference_qpos=ctrl이고 q_actual이 아니다. 목표 위치는 실제 EE, orientation은 Rgrasp다. seed orientation은 이미 Rgrasp와 거의 같고, 주 초기 오차는 위치 약.180–.245mm다.

seed q5≈−.0001803 또는−.0038274rad, Jacobian 조건수≈53,313 또는2,511이었다. 정상 비교0047/48/55는 약362/332/209, 실제–명령 관절 차이는 오히려 더 컸다. 따라서 작은 운동만으로 파지력 부족을 IK 직접 원인으로 확정하지 않는다. 부족한 힘이 이후 물리적 실패를 만들 가능성과 IK 수렴 실패를 분리한다.

Lift/Push IK는 6D 위치+회전 오차, DLS 정규화1e−5, 갱신 성분±.1rad, 각각60/80회, 결합 norm<1e−5, 관절 제한 clipping이다. 공통 solve_pose는400회, 위치2e−5m/회전1e−5rad, 정규화1e−6, 갱신±.08rad다. **수치 설정은 초기 배치 변경 중 수정하지 않았다.** 101개 Lift 경로점을 같은 seed로 미리 계산하는 구조와 첫 offset0 재계산은 남아 있다.

## 6. Flex·강성·관통 이력

현재 squishy 기본 형상45³mm, grid4×4×4(64정점), flex radius=.0003m, Poisson=.2, damping=.01s. 실제 질량은 flexcomp.mass에 kg로 적용하고 compiled flex vertex body 질량 합으로 검사한다. table/pads/slot은 승인 research override에서 solref=.004/1, μ_grip=.5를 사용한다. priority 때문에 flex 자체 contact 설정만 보고 적용값을 판단하지 않는다.

`extreme_pilot_7cases_20261104`는 최초10g/k=.4 보정 trial에서 압축 부족으로 멈춰 Task0회였다. 보정판 solref .02→.004의 승인 단일-trial 비교:

| 지표 | 이전 | 변경 |
|---|---:|---:|
| 최대 실제 압축 |.476354mm|4.732921mm|
| 최대 관통 |10.227775mm|1.665760mm|
| 실제2–10% fit 표본 |0|234|

이 단일 E=25000Pa trial의 k=.928662N/mm은 **목표.4의 보정 성공이 아님**. 후속 full calibration C01=.400663655(목표.4,208표본), C02=1.023088061(목표1,180표본)은 기존±5%에 통과했다. 현재 `protocol.contact_solref_s=.004`와 실제 판 설정은 일치한다.

`precollection_validation_20261104`의 과거 극단7개 계획은 P01 J1,P02/P03 J0,P04 .877963,P05 8.303e−15까지 유효 평가, P06 Insertion IK/Jnull에서 중단, P07 미실행이었다. **최근 요청의 zero-pose 극단3개와 다른 계획이다.** 모든 곡선·실패 기록을 보존한다.

## 7. Saltelli 수집 현황 — 2026-11-08 실파일 집계

| collection(data_collection 아래) | 완료 확정 | 유효 J | J=0 | IK | 수치 오류 | 미완료 row |
|---|---:|---:|---:|---:|---:|---|
| saltelli_20261103T205659 |3|1|0|2|0|없음|
| saltelli_preliminary_v2_20261104 |8|2|1|6|0|lift_0008|
| saltelli_preliminary_v3_20261104 |67|51|40|16|0|lift_0067|

원본3회는 Task별1회, v2/v3 완료행은 전부 Lift다. v3에는 v2의8행이 원래 버전 정보와 함께 승계됐다. **67+8로 고유 표본 수를 더하지 않는다.** v3의 신규 완료 시도는59회이며 총 남은 시도는3005(미완료0067 포함)다. v3 자체 episode summary60개는0008–0067이고 완료행67과 숫자가 달라도 승계8·미완료1 때문에 모순이 아니다.

v2는 lift_0008의 질량 XML .9g 반올림차이 약1.13967e−10kg로 중단했다. 현재 Task/collector 공통 질량 허용량은 `1e−12 + 1e−8*abs(requested_kg)`이며 요청/XML/compiled 값을 구분해 기록한다. 명백한 단위/적용 오류는 계속 거부한다.

v3는 사용자 지시로 이전 작업에서 안전 종료돼 phase=interrupted이며 현재 실제 PID는 없다. 진행 JSON의 running은 미완료 산출물이지 살아 있는 프로세스 표시가 아니다. 모든 collection의 현재 source fingerprint는 당시 manifest와 다르므로 현재 코드로 그대로 재개할 수 없다. old 결과를 새 초기조건 결과로 표시하지 않는다.

세 collection의 design 파일별 SHA256이 모두 같다. samples.jsonl SHA256=`bb70f165f10c9c505f12da38abe7b91e31979a4d399919d758cc24784ff16a9c`. 표본 재생성 없음. complete Saltelli 점수열이 없어 직접 Sobol은 준비되지 않았고, 새 자세의 학습 데이터도 없다. MLP/최적화/개발441/독립882는 미실행이다.

## 8. 다음 작업의 경계

**[사용자 결정–구현 연결의 미해결 차이]** `collect_preliminary.prepare()`는 original/base_config.json을 그대로 복사한다. 실제 원본/v3 base_config에는 initial_pose/initial_layout이 없고 현재 research config에만 있다. 따라서 새 output만 지정하는 것으로 zero 초기조건이 적용되지 않는다. 후속 수집 전 새 frozen base_config에 승인 자세/배치를 명시하고 manifest와 일치시키는 준비가 필요하다. 이번에는 해당 코드나 기존 collection을 수정하지 않았다.

실패한 정확한 경로점의 seed·위치/회전 잔차·특이값·clipping을 최소 진단으로 분리하는 것이 우선이다. 별도 승인 없이 IK·orientation·초기 qpos·관절 제한·마찰/강성/actuator를 바꾸거나 재수집하지 않는다. 다음 단계의 실행은 해당 검증 통과와 현재 사용자 지시를 다시 확인한다. 소스 수정 후 fingerprint를 무시하는 재개나 오래된 config의 legacy initial fallback을 사용하지 않는다.

---

<details>
<summary>역사 원문 보존 — 아래는 갱신 전 기록이며 상단 현행 기준보다 우선하지 않음</summary>

# MuJoCo simulation status / technical handoff

**Source:** `docs/source/MuJoCo_시뮬레이션_구축과_실험_현황_2026-10-07.md` (written 2026-10-07; captures a run halted 2026-10-04). This is *historical test evidence*, not a verified inventory of every file on the current desktop.

## Device separation
- Simulation desktop host: `rllab-pc`, user home `/home/rllab/`.
- Real PiPER/CAN/ROS2 Jazzy works on **a different Ubuntu laptop**.
- Terminal evidence on this desktop, 2026-10-17: `/home/rllab/selective_probing_minimal_sim/` exists and contains `minimal_scene/` and `robot_models/`. There is no `~/agx_arm_ws` on the desktop. Searches did not find local ROS2 workspaces/packages or `/opt/ros` distro installations. This is expected given the two-machine split.

## Paths and versions from original simulation record
- Project: `~/selective_probing_minimal_sim/minimal_scene`.
- Python virtual env: `~/selective_probing_sim/.venv` (Python 3.12, MuJoCo 3.13.0 in historical run; recheck locally).
- MuJoCo Menagerie PiPER model: `robot_models/mujoco_menagerie/agilex_piper`, Git commit `4d038b3feae26ec82b46a4d586379114012a8ac7` (historical pinned revision).
- A separate execution sandbox used temporary `/tmp/selective_probe_mj_env`; that environment is **not** a persistent user-PC path.
- Generated scene XMLs contain absolute mesh paths. Rebuild them with the local generation script instead of assuming they are relocatable.
- Some source edits and all viability checkpoint data were produced in an earlier isolated work session; the original record explicitly warns they may not be present on the user's desktop. Inspect actual local files before assuming otherwise.

## Historically used code and assets
Main files named in the record (some may be absent from the current local tree):
- `build_piper_scene.py` — constructs table + 3D flex block into Menagerie PiPER scene.
- `grasp_development.py`, `push_development.py`, `drag_development.py` — old per-task development episodes.
- `episode_record.py` — captures per-run configuration, generated XML, truth CSV, summary and hashes.
- `integrated_material_check.py` — tests integrated material responses.
- `minimal_viability.py`, `analyze_viability.py` — incomplete early viability sweep and analysis.
- `config/development.json` — common settings; per-task `piper_visual_demo.json`, `push_scene_development.json`, `drag_scene_development.json` override some values.
- `config/viability_sweep_development.json` — halted Grasp/Drag sweep settings.
- `reference_results/recorded_suite/`, `reference_results/integrated_material_check/` — historical packaged example result paths.
- `minimal_scene/results/minimal_viability/pilot/`, `full/` — results from a **separately saved checkpoint ZIP**; may not exist on current desktop.

## Development model settings — historical, NOT physical measurements
- Soft block 30×30×30 mm, 30 g, 4×4×4 flex mesh, Poisson ratio 0.2.
- Grasp sweep E: 10 / 30 / 50 kPa; MuJoCo Young's modulus specified in Pa.
- Rayleigh damping baseline 0.01 s.
- Gripper/table friction set on collision geoms; verified independently on selected conditions.
- Gripper position-drive `kp = 2000 N/m` in demonstration/task scenes; NOT a calibrated PiPER gripper force limitation.
- Integration discrete, 1 ms time step; penetration and timestep sensitivity unresolved.

## What was actually checked historically
1. Minimal two-finger compression/release model rendered and deformation was observable. Simplified scene width (settled / held compressed / recovered) about 30.046 / 29.625 / 30.048 mm.
2. Independent application of gripper/table friction coefficient settings checked at relevant contact pair configurations.
3. In integrated PiPER compression, E 10→50 kPa reduced width compression ~1.068→0.306 mm; larger damping 0.01→0.1 s slowed initial post-opening recovery. These were one-factor developmental checks, not a physical fitting result.
4. Simple one-finger table slide: mu_table 0.2 versus 0.8, object displacement ~24 mm in both, mean position servo outputs ~0.0638 versus 0.0888 N. **Position servo output is not an experimentally measured friction/contact force.**
5. Menagerie PiPER compiled, gripper opened/closed, flex contact/deformation visible; real-pad/contact fidelity is unvalidated.
6. Old Grasp development execution (width 0.9 W0, height 0.55 H0, closing speed 7 mm/s, lifting 20 mm/s, aim height 50 mm, hold 4 s): object bottom ~49.89 mm at end of rise, ~32.45 mm after hold. Pad also moved down ~6.34 mm; do not label it a successful lift without validity criteria.
7. Old Push execution: commanded 70 mm at 20 mm/s; object moved 66.63 mm with target-plane error 3.395 mm at 0.3 s after release. Development demonstration only.
8. Old Drag execution: commanded 70 mm at 20 mm/s; wrist ~68.31 mm/object ~68.60 mm; final error 1.417 mm, grip-maintenance validity not settled.
9. Gripper friction 0.5→0.1 gave relative displacement ~1.315→28.634 mm with finger-contact diagnostic fraction still 1.0. **Continued contact is not proof of maintained grasp.**
10. Logging approach captured run config, raw CSV, XML, metrics, summary, hashes; physical camera and real-sensor inputs were `not_collected`.

## Halted viability sweep — do not misreport
- Config: `config/viability_sweep_development.json`, old Grasp/Drag design.
- Grasp: 3 E values × 3 mu_grip values × 5 widths (0.80/0.85/0.90/0.95/1.00 W0) = **45 planned / 45 completed**.
- Drag: 3 mu_grip × 3 mu_table × 5 widths = **45 planned / 0 completed**.
- Four pilot cases were recorded separately; incomplete Drag directories existed but do NOT count as finished.
- Full Grasp metric rows: 45; empty warning counters do **not** imply physical validity.
- Contact maximum penetration across Grasp conditions ~0.727–7.399 mm. Maximum 7.399 mm in E10kPa/mu_grip0.3/0.85W0; very high for 30 mm object, requires model/solver inspection.
- End-of-hold object-bottom height ranged roughly -2.294–43.631 mm (negative means lower than table); do not assign success labels from this without validity review.
- 16/45 old conditions once attained nominal 50 mm height; no approved tolerance plus 4 s hold success classification.
- `analyze_viability.py` aims to compare 9×5 raw metrics but 90-run joint analysis was NOT completed. +2 mm initial-x perturbation was configured but not run.
- Previous `minimal_viability.py --mode full` would stop if output directory already exists; if old sweep were ever resumed, idempotent/resume logic is needed first. However **do not resume obsolete Drag automatically** because the current task design replaced it with Insertion.

## Consequences for today's work
- Current source research design is Lift/Push/Insertion, m/k_eff/mu_table; old Grasp/Drag and E/c inputs are engineering history.
- Current task and property definitions have NOT been implemented in the historical `2026-10-07` simulation record as a complete evaluated pipeline.
- First inspect what files/code/results actually reside on the desktop; then plan only targeted migration of reusable code (MuJoCo scene, PiPER model, logging, Push) to the new design.
- Prioritize physical plausibility (penetration, floating/falling below table, gripper and object relative motion, timestep convergence) before major thousands-of-run Sobol generation.
- Do not run full sweep or rewrite tasks until exact unapproved research parameters are clarified.

## Verified desktop follow-up — 2026-10-17 grasp/contact diagnosis

Status: **bounded cause-isolation completed; physical validity unresolved; no permanent model change**. See [current diagnosis status](GRASP_CAUSE_ANALYSIS_2026-10-17.md) and [full report](../validation/grasp_cause_20261017T224441/REPORT.md). The historical observations above remain historical.

- Reused MuJoCo 3.13.0 and the previous 0.5/0.25 ms evidence. 17 diagnostic attempts: 15 completed, two NoSlip conditions rejected by the discrete+flex engine before stepping. Original source, data, robot assets and prior validation records were preserved; changes to contact/coupling/solver settings exist only in diagnostic models.
- At 0.5 ms, baseline hold bottom dropped 11.156703 mm. Pad translation contributed -6.308638 mm to center motion and relative motion contributed -5.816998 mm, alongside rotation effects. This is distinct from the earlier 1 ms result. Arm-only and all-robot welded diagnostics still slipped; they are ideal interventions, not realizable PiPER controls.
- Actual gap exceeded the 27 mm command by 1.153370 mm, decomposed into 0.605572 mm servo contribution and 0.547799 mm soft finger-coupling contribution. Recorded actuator outputs were below limits. Contact support initially had margin but terminal normal forces yielded a vertical support upper bound 0.293618 N versus 0.294300 N weight.
- Contact compliance and friction regularization strongly affect the outcome without changing mu, mass, bulk stiffness/damping or actuator gains. All-robot welded impratio100 diagnosis reduced bottom drift from 7.574676 to 0.262338 mm. This setting is neither calibrated nor adopted; changed-condition timestep convergence is pending. NoSlip is unsupported for this scene/integrator and was not bypassed.
- Six focused tests passed; existing controller replay and resumed full integration state matched exactly. This establishes diagnosis reproducibility, not real-world physical validity. Next work should calibrate contact/coupling intent, verify selected settings at finer timesteps, and then implement load tracking and actual-height Lift transitions. Research decisions and unapproved parameters remain unchanged.

## Verified desktop follow-up — 2026-10-21 minimal Lift implementation

Status: **minimal execution/observation/logging implemented; physical calibration and research assessment pending**. See [Lift status](LIFT_MINIMAL_STATUS_2026-10-21.md) and [full report](../validation/lift_minimal_20261021T000451/REPORT.md).

- Added `lift_task.py`, `sim_observation.py`, `episode_log.py`, a development config and focused tests. Reused existing IK and scene builder; original Grasp/Push, robot XML and raw results were preserved. No material/contact/actuator tuning, GPU or Sobol work.
- Actual task-validation episodes: seven within the approved eight-run ceiling, including isolated original Grasp/Push regressions. Ten fast tests passed. Identical 0.5 ms Lift runs and the final recovery fix produced exactly matching recorded trajectories.
- The bounded rise ended at node-bottom clearance 49.977627 mm (0.5 ms) / 49.996566 mm (0.25 ms). Each entered a separate four-second `observe_failure`. Late inertial crossings reached peaks 51.291710 / 51.309859 mm; observation ended at 39.213644 / 39.410312 mm. `target_not_reached` refers to the bounded rise, not the whole episode. Late crossings were not relabeled as a successful hold.
- End-height timestep difference was 0.196667 mm. Warning counters and observed tetra inversions were zero; contact penetration, relative slip, pad pose drift and gap/coupling errors remain. No research success, calibrated grip force or J_Lift was assigned. Actual successful-hold physics was not exercised; event logic was unit tested.
- 50 mm/four seconds and vertex-min target definition are development validation settings under the latest user instruction. Final evaluation tolerances and real-world accuracy remain unresolved. A single initialization-provenance error found by independent review was reproduced and fixed; original model behavior was unchanged.

## Verified desktop follow-up — 2026-10-21 minimal Push implementation

Status: **minimal execution/observation/logging implemented and bounded regression verified; physical calibration and final research assessment pending**. See [Push status](PUSH_MINIMAL_STATUS_2026-10-21.md) and [full report](../validation/push_minimal_20261021T003613/REPORT.md).

- Added `push_task.py`, a thin `push_observation.py` adapter, development config and tests. Reused original Push IK/trajectory/wide-table scene and Lift FlexObserver/EpisodeLog. Original Lift/Grasp/Push/shared code and model/data were preserved. Compiled physics settings match the legacy Push except approved timestep selection. No friction, stiffness or actuator tuning.
- Six actual validation episodes: new Push .5ms x3, .25ms x1, existing Lift x1, original Push regression x1. All completed, 21 fast tests and native original Push test passed. All recorded .5ms Push trajectories matched exactly; Lift trajectory matched the prior final .5ms run exactly.
- .5ms Push: commanded 70mm, actual wrist 70.142489mm, object x displacement 66.545739mm, planar target error 3.469206mm. First raw tool contact 1.826s; all robot-object contact released 5.7435s; .3s later object x changed -0.005980mm. No premature loss, recontact or unexpected other-robot contact was observed. State geometry t and applied force t-dt are separately timestamped.
- .25ms object displacement 66.564677mm and error 3.449886mm; differences +.018937mm and -.019320mm. These are bounded sensitivity observations, not approved research tolerances or real-world validation. Maximum applied penetration remains about 1.168mm; minimum collision bottom about -.817mm relative to the table. Warnings and recorded inversions were zero, which does not resolve physical validity.
- No-contact/no-release/recontact/early-loss outcomes, force/body classification and numerical-error separation were unit tested. Native failures were not artificially induced by changing physical parameters. Two new-code guard issues (development constants and warning classification order) were reproduced and fixed. `observation_completed` means protocol completion; Q_pos/J_Push/research_success remain null. 70mm/.3s are developmental conditions.
- Existing Lift still ends at 39.213644mm with `target_not_reached`; grasp retention is unresolved. Insertion can reuse recording, contact grouping and event timing; fixture/action/score decisions and physical contact calibration remain separate future work. No Sobol, Drag or GPU expansion was performed.

## Verified desktop follow-up — 2026-10-21 minimal Insertion baseline

Status: **geometry gate and position-servo runner/observation/logging implemented; physical insertion unvalidated because preparation failed**. See [Insertion status](INSERTION_MINIMAL_STATUS_2026-10-21.md) and [full report](../validation/insertion_minimal_20261020T160502/REPORT.md).

- Added insertion geometry/scene/preflight/observation/task modules, config and tests; reused existing IK, scene builder and Lift/Push recording. Original robot/flex/material/contact/actuator/solver and previous code/data preserved. Only three fixed fixture geoms added; no GPU, tuning or Sobol.
- Derived wide42mm from nominal finger envelope plus >=2mm each-side margin. Sampled FK path including open approach and closing cleared fixture by2.485423mm. Narrow27mm candidate had up to4.985898mm signed overlap and was blocked before stepping. Same fixed-gap/orientation checks at .70/.75/.80/.85H0 all blocked; this is not a proof for every deformed/slipped grasp.
- Eight native episodes within approved ceiling: wide .5ms x5, wide .25ms x1, original Lift/Push x1 each. Narrow gate record uses zero steps. 38 fast tests passed. Five .5ms recorded trajectories match exactly; Lift and Push match prior trajectories exactly.
- Wide .5ms stopped6.16s during transfer_up on raw total tool-contact absence. After grasp settling, wrist rose15.770931mm, pad midpoint19.075077mm, object center only.007371mm. Object remained on table, all recorded inside-aperture vertex counts were zero. Actual inside-leading depth is null; unrestricted mouth-plane depth35.261032mm is not insertion.
- .25ms stopped6.16025s in same preparation phase. Final node-bottom difference .034293mm; maximum applied penetration1.011003mm(.5ms)/.996522mm(.25ms). These compare preparation only: transfer_over/insert/terminal_observe were not reached in native physics. Warnings and sampled inversions zero do not establish physical validity.
- Fixed open-gripper gate coverage, nonfinite-clock/archive failure recording, robot-fixture force frame provenance and full-rotation-versus-tilt labeling. Earlier raw rotation column caveat is documented; final run separates tilt/full rotation. Research success/score remain null, current gripper remains position servo. Original Lift retention/Push penetration are unresolved.
- Further work needs a physically retained grasp and feasible narrow fixture/approach. Changes to grasp method, gripper shape, fixture relief or approach direction require separate approval. No such redesign was performed.

## Verified desktop follow-up — 2026-10-22 original grasp-based Insertion

Status: **three-action vertical grasp Insertion runner/geometry/recording implemented; no physically valid15mm success established in tested conditions**. See [current grasp Insertion status](GRASP_INSERTION_STATUS_2026-10-22.md) and [full report](../validation/insertion_grasp_20261022T123200/REPORT.md).

- Latest explicit user instruction restores pre-compression/grasp-height/insertion-tilt inputs; fetched Notion changes page also names them. This development authorization takes precedence over the older local effort-variable proposal; research decision originals were not silently rewritten. Horizontal push-insertion was rejected and not implemented.
- Added three grasp_insertion modules/config/tests; existing Lift/Push/Insertion/shared source, robot/flex properties, actuator gains/solver and raw data preserved. Distal-pad upper grasp plus simple28mm-long parallel walls gives a nominal27mm-gap path (5deg minimum robot-fixture margin1.512mm);80mm walls hit rear pads. Fixture and25%/.95H0/0–5deg values are development candidates, not final approved ranges.
- First approach had actual table contact despite a static path pass; added runtime guard and20mm open preapproach raise. Clean original-contact25% command could lift but lost bilateral contact during transport. Commanded compression and effective contact position differ from actual material measurements.
- Separate non-adopted pad solref .005/1 diagnosis retained grasp/transport; original slot contact reached raw16.164mm with4.110mm penetration, rejected as success. Corrected residual tilt-command cancellation and compared isolated slot .005/1; 5deg failed through inverted elements at12.213mm(.5ms)/10.821mm(.25ms);0deg at8.433mm. Matching failure is not convergence. No material/mu/gain/solver change or permanent contact adoption.
- Native runs10: eight new Insertion trials including diagnostic repeats/dt and two unchanged Lift/Push regressions.56 fast tests passed. Final5deg/.5ms repeat, including invalid termination, exactly matched; Lift/Push matched previous recorded trajectories exactly. Existing retention/penetration problems remain unresolved.
- Raw pressure/pose/deformation/geometry and full configuration/provenance retained; research_success/J_Insertion remain null. Point/leading-depth crossing does not prove full insertion, nor are contact counts real pressure areas. Actual real PiPER sensor/force/geometry fidelity and entry-contact/mesh convergence remain unresolved; property/Sobol work must remain deferred.

## 2026-11-03 B3–B5 research alignment — partial, force convention pending

Object profiles/property mapping, virtual k_eff calibration, approved score helpers and research CLI routing implemented. [Current bounded implementation report](../validation/research_b3_b5_20261103T134443/REPORT.md). Representative Push completed with J=.1788193/error8.239mm but max penetration1.245mm; dataset eligibility remains false. Virtual stiffness target.5 measured.513666N/mm has max contact penetration1.666mm and is not real-material calibration.9 final focused tests pass; prior71-test suite passed. Recorded Push Viewer verified.

Force control reads contact normals through unchanged position actuators, not actuator-output-as-grasp-force. Whether approved N means per-finger or bilateral sum remains a required user question; no default silently adopted. New Lift/Insertion force-based episodes and their Viewer checks have NOT run. Therefore B3–B5 is not yet complete. No production dataset/MLP/independent evaluation. Prior physical retention/penetration/inversion issues remain unresolved. Old data and source versions preserved.

## 2026-11-03 force convention resolved / bounded Lift–Insertion checks

User confirmed bilateral total contact-normal force[N]. Active research config and CLI now enforce `sum`; actuator output remains separate. Actual force-based settling replaced the previous fixed1s wait: common development controller criterion <=5% error for100ms,timeout3s (not research success threshold). [Full results](../validation/research_b3_b5_20261103T134443/REPORT.md), [raw-derived summary](../validation/research_b3_b5_20261103T134443/sum_analysis.json). This supersedes the previous force-question blocker; physical limitations remain.

132.75g/45mm squishy,original material/contact/gain: Lift command1.2N settled1.148964N,failed to lift/hold,J=0. Insertion1.5N settled1.433810N; one additional approved-action candidate2.9N settled2.778984N. Both stopped during lift when bilateral raw contact was absent; neither reached insertion/release evaluation,J=null. At2.9N candidate initial support upper bound1.317089N vsweight1.302278N,falling to.059486N atstop. Dynamic grasp/force tracking remains inadequate; no valid15mm success. No arbitrary mu/material/actuator gain increase.

Silicone-doll bounding-box calibration at35g failed to retain bilateral compression contact; no calibration fabricated and no doll task episode run. Raw curve/failure metadata preserved. Existing Push score.178819/error8.239mm and contactpenetration1.245mm remain prior evidence. Final focused tests12 PASS; prior full71-test run was not repeated. All three representative archives were replayed in actual MuJoCo Viewer with0m reconstructed-flex error at displayed frames; this does not validate physics or show insertion that never occurred. No production dataset/training/independent evaluation.

Viewer verification addendum: final process polling detected native shutdown SIGSEGV after theinitial rendered replays. Fixed passive-viewer GL lifetime by waiting for its owned render thread after close and isolating replay windows per process. Final3-window replay exits0,each displayed flex reconstruction error0m (`viewer_joined.log`). Final focused tests13 PASS. No physics reruns for theViewer fix.


## 2026-11-03 bounded physical-operation follow-up — partial improvement, NOT dataset-ready

Evidence: `validation/physical_operation_20261103T145607/verification.json`; exact code before/after and `changes.patch` are in that directory. Sixteen task attempts include three rejected/interrupted duplicate-gravity-compensation diagnoses. Three virtual calibration attempts: doll failed,35g cube target not matched,80g cube calibrated at0.500584508N/mm(R²0.99848). Failed calibrations were not used or fabricated. No Saltelli collection, MLP training, independent evaluation, package changes, or hardware control.

- **Preserved:** PiPER/flex core geometry, material Young's modulus/damping within each comparison, friction coefficients, actuator gains/limits, action domains and bilateral-total-N definition. `NormalForceServo` remains contact-force feedback through the position actuator; no promotion to calibrated hardware force. Menagerie already has robot `gravcomp=1`; an initially attempted extra bias compensation was rejected and removed. Original generated model XML content hashes still match the prior manifest. Legacy regression outputs were redirected into the new validation directory.
- **Contact change:** explicit `contact_model.solref=[0.004,1]` now applies to research table/pads and slot fixtures, replacing their20ms compliance in research runs. Legacy configs without this option retain their original settings. The default research config carries this numerical baseline; it is NOT real contact calibration. An impratio100 comparison was diagnostic only; baseline remains10. Original config is preserved. Effective stiffness still refers to the recorded virtual compression protocol, not measured real specimens.
- **Lift control/measurement:** trajectory derives its distance from actual collision-surface height; bounded100Hz height feedback compensates payload lag, with20mm catch-up travel limit. Braking-distance clearance v_limit²/(2a)=2mm for the representative action is a control margin, not a changed50mm score threshold. Evaluation starts at the FIRST actual50mm collision-surface crossing and lasts4s, including any subsequent undershoot. Bilateral contact-loss checks were ADDED to rise/settling/hold, not removed. Raw arm references are saved alongside compensated-free actual position commands.
- **Lift result, virtual80g/45mm cube:** total-force command2N,grasp.55H,acceleration.1m/s². At0.5/0.25ms,R_hold=0.974125/0.9811875; final collision-surface height51.91735/51.91378mm,peak penetration0.15553/0.14974mm. Both fingers retained contact throughout4s. The0.5ms height interval was49.89788–53.03768mm; brief below50mm intervals remain real failures of the strict criterion. World-vertical object-to-pad relative motion from grasp settling to final state was−1.841mm; height feedback does NOT prove zero slip. Do NOT claim this solves the actual132.75g specimen: weight1.3022775N exceeds1N ideal horizontal friction capacity at max total2N andmu=.5; the measured2N-condition support upper bound was only0.92755N.
- **Push:** actual final release is confirmed by continuous0.3s absence, with further retreat and resets on recontact. No relaxation of contact detection. At0.5/0.25ms,x displacement62.52190/62.57648mm versus70mm target; position error7.49846/7.44370mm,J=.241125/.246295. Peak penetration fell from prior1.24481mm to0.23256/0.23154mm. Three candidate-release recontacts were recorded at0.5ms; final evaluation interval had none. Finite soft-contact penetration and target error remain.
- **Insertion path:** recorded failure was a reachable final tilt with unreachable straight-Cartesian intermediate poses near wrist singularity. Continuous joint interpolation now reaches the SAME final tilt pose, with FK waypoints and the existing collision gate; joint limits, fixture geometry and collision detection remain active. The80g/3N/.8H/5° case reaches lift,transport,tilt,align,insert,release and evaluation. Slot gap remains0.9W=40.5mm; no chamfer/tool/shape change.
- **Insertion failure is preserved:**20ms walls misleadingly allowed15.571mm evaluated depth with4.406mm penetration and recontact; this is NOT valid insertion. With4ms walls,insert-end depth was2.17043/2.16764mm at0.5/0.25ms; peak penetration0.48855/0.48910mm. Robot–fixture contacts remained0. At0.25ms the lower-half object width at insert end was45.5735mm, wider than40.5mm gap. Final confirmed-release+.3s depth was0.30264mm,J=.0201758,37 candidate-release recontacts recorded before the final contact-free interval. This minute depth is comparable to contact-radius/penetration scales and does NOT establish valid partial insertion. Target15mm failed. Min tetra volume ratio.8523 and zero warnings establish only numerical observations, not physical calibration. Post-release convergence is NOT claimed: the0.5ms run still used the old release controller; only pre-release insert-phase physics is directly comparable.
- **Checks:** final full isolated regression84 tests passed; research-config follow-up13 passed. Actual Viewer smoke opened/closed Lift,Push,Insertion. All1219/586/1533 representative frames were restored kinematically with0m flex-coordinate discrepancy, no physics rerun. Use existing `minimal_scene/replay_episode.py` with `lift_clearance`, `push_release`, `insertion_dt025` run directories, in that order.
- **Before data collection:** resolve actual specimen force/friction/contact calibration and feasibility under approved total-force bounds; establish acceptable penetration/shape accuracy; resolve slot-entry blockage without changing research intent; verify meaningful Insertion and identical final-release-controller timestep comparison. No new success tolerance or research-score formula was adopted. Full three-task physical validity remains UNRESOLVED.


## 2026-11-03 softer-material representatives — exactly three attempts, numerical failures preserved

User explicitly expanded the uniform k_eff domain to0.01–1.0N/mm (mass10–200g and table friction0.1–1.0 unchanged; controlled gripper friction0.5). Evidence: `validation/soft_material_20261103T190152/verification.json` and `reference_manifest.json`. The controller source matches the preceding final preserved source; no action, score, timestep, solver, gain or geometry changes were made. Initial qpos/qvel/ctrl match the corresponding references exactly. Actual timestep0.5/0.5/0.25ms and masses80/132.75/80g were preserved; the old Insertion config's0.5ms field was normalized to its actually executed0.25ms in the new copy.

Existing gravity-free compression calibration, target0.01N/mm:80g fit0.010388769N/mm at Young245.818912Pa,R².998294;132.75g fit0.010168171N/mm at Young239.884312Pa,R².998162. Both satisfy the existing±5% criterion. Lift and Insertion share the same80g calibration. These are virtual protocol fits, NOT real specimen calibration. Table sliding friction1.0 was verified both in compiled model and actual contact records. All four pad sliding coefficients remain0.5; the episodes ended before any pad contact.

Exactly one Lift,one Push,one Insertion were executed. All stopped at0.070s in initial `settle`, before task approach, with `numerical_invalid: Observed tetrahedron inversion`. J remains null/uncomputed, not a fabricated0 or success. Last inverted-element counts16/36/13; minimum volume ratios−.031136/−.060475/−.025704; maximum applied penetration0.7767/0.8119/0.7082mm respectively. No parameters were retuned and no task was repeated. No Saltelli dataset,MLP or independent evaluation. Valid task performance is not established for these very soft loaded scenes.

New copies of configurations,calibration curves/fits,model XML,initial/final states,CSV/contact events,trajectory NPZ,provenance and errors are preserved under `validation/soft_material_20261103T190152/{lift,push,insertion}`. Original references remain untouched. Existing replay viewer opened all three new archives successfully; these show only the early deformation/failure, NOT the intended robot task motions. Range regression15 tests passed without additional task episodes.


## 2026-11-03 failure-aware evaluation and fixed k_eff0.5 representatives

Evidence: `validation/failure_evaluation_20261103T201659/{termination_audit.json,verification.json}`. Exactly one Lift,Push,Insertion; reference configs from `soft_material_20261103T190152`. Only material target changed0.01→0.5N/mm; mass80/132.75/80g,45mm cube,mu_table1,mu_grip.5,actions,initial qpos/qvel/ctrl,actual0.5/0.5/0.25ms timestep,gains,geometry and existing Lift controller preserved. Uniform stiffness domain remains0.01–1.0;0.5 is a representative fixed test, NOT a new range. Calibration80g:0.500584508N/mm,Young13780.419867Pa;132.75g:0.513665919N/mm,Young13702.724104Pa. Both existing virtual±5% fits; not real material calibration. All baseline-file hashes verified unchanged.

`research_tasks.py` retains contact-loss detection but cancels subsequent carrying/correction after recoverable physical failures and observes safely: Lift until the existing remaining evaluation deadline (or4s stationary observation if failure preceded a planned lift),tracking any actual first50mm crossing and its4s interval; Insertion releases in place and measures+.3s; Push contact-not-found observes confirmed contact-free+.3s without inventing a zero position score. No qpos teleport or changed gains/force actions. Raw approved score functions unchanged. Recoverable reasons include bilateral contact/force loss,unsettled force,contact not found,insufficient mouth clearance,aperture miss and height correction travel limit. Motion bounds and failure events remain recorded. Collision-gated/unsafe routes,robot–environment contact,user Viewer close,and undefined actual release remain bounded/unscored; execution/IK failures are not forced to proceed.

Numerical checks retained:tetrahedron inversion,NaN/Inf states and warnings; explicit nonfinite flex/metric and numerical-diagnostic logging added. The old k.01 failures at.070s had16/36/13 inverted elements with negative volume ratios despite finite state and zero solver warnings: lost FEM geometry validity, NOT an arbitrary elapsed-time limit. Numerical failure during failure observation also invalidates any score. `numerically_valid`,`evaluation_complete`,`score_valid` distinguish completed observations from numerical/unevaluated results. A physical-failure label alone never forcesJ0; Lift hold fraction,Push position sigmoid/fall rule andInsertion depth×shape/outside rule remain observation based. `score_valid` means numerical/timing eligibility only, not calibrated physical accuracy;production dataset eligibility remains false.

Results:Lift completed,J=0.974500,R_hold same,final collision-surface height51.9108mm;brief below50mm intervals retained. Push stopped during push at3.770s with one inverted tetrahedron,min volume ratio−0.00071164;J=null,numerically_valid=false,score_valid=false;no retuning or rerun. Insertion completed actual release+.3s,J=0.0201600,final observed depth0.302400mm;15mm goal failed. Residual contact penetration still requires physical review; tiny depth is not proof of valid insertion. Full phase histories,raw contact/actuator/deformation trajectories,configuration/calibration/provenance,final integration states and any numeric diagnostics preserved.

Termination regression8 tests plus existing research-spec15 passed;engine doubles only,no additional task physics episodes for those tests. Viewer opened/closed all three NEW saved archives. All recorded frames restored with0m flex discrepancy. No Saltelli,MLP,independent evaluation,physics parameter retuning or further Lift-slip optimization. Source before/after and unified patch retained in the new directory.

</details>
