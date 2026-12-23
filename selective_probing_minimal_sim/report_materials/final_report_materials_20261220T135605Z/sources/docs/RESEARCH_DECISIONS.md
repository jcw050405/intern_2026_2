# 승인된 연구설계 — 현행 기준 (2026-11-09 문서 갱신)

## 2026-12-18 Insertion 0.98W 최종 수집 및 Hurdle

0.98W Insertion Saltelli 1,024행을 별도로 종료했다. 유효 J 896행, 원본 null 128행이다. 직접 Sobol C2는 mass_kg, Hurdle B 상태는 complete이다. [통합 보고서](../analysis/insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md)


최종 Insertion 유효 896행(0점 868, 부분 6, 1점 22), 원본 null 128행. C2 질량의 ST 1.05333, 물성 1·2위 차이 95% 구간 [−0.04166, 2.98220]. Hurdle B 보류 R² 0.85564, MAE 0.01120, RMSE 0.05820이며 양수 보류행은 5개·순위 비동률 쌍은 6개다. 2026-12-18 18:20 KST에 자동 분석과 선택기가 완료됐다. C0/C1/C2 대표 예측 기대 J는 0.61394/0.94992/0.83859다. 독립 실물·연속 행동 물리 평가는 미실행이다.

## 2026-12-17 Insertion 0.98W 신규 수집 시작

**[사용자 승인·구현]** Insertion 전용 동결 버전에서 간격을 0.95W에서 0.98W로 변경했다. 기존 물성·행동 범위, 경로, 관절, 점수와 수치 설정을 쓴다. 별도 파일럿 3회와 새 Saltelli 1,024행, 직접 Sobol, Hurdle B, 오프라인 C0/C1/C2 진행을 승인했다. 승인된 실패의 null→0은 파생 분석 입력에만 적용한다. [야간 진행 상태](../overnight/insertion_20261217/INSERTION_OVERNIGHT_PROGRESS.md) · [파일럿 검증](../validation/insertion_slot098_pilot_20261217/verified_pilot.json) · [신규 수집 상태](../data_collection/insertion_saltelli_slot098_20261217/progress.json)

## 2026-12-08 공통 Hurdle 아키텍처 확정

Lift, Push, Insertion 모두 동일한 Model B(Hurdle) 아키텍처를 사용하며, Task별 데이터와 학습 가중치는 독립적으로 관리한다. Lift는 기존 1,024행 학습 체크포인트를 재사용하고, Push는 고정 8 mm 최신 1,024행의 Hurdle을 최종 모델로 채택한다. 이 버전의 C2는 Lift 질량과 Push 테이블 마찰계수다. Insertion에는 Lift·Push 실물 실험 이후 전용 입력과 정규화를 연결한다. 현재 Insertion 학습과 C2 선정은 미실행 상태다. [실물 인계 문서](LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md)

## 2026-12-08 고정 8 mm Push 재수집

사용자는 Push만 1,024회 다시 수집하고 기존 Lift 모델은 유지하기로 했다. Push의 명령 속도 0.05–2.00 m/s, 높이 0.55–0.90H 및 기존 물성·offset 범위를 유지한다. 전방 명령 70 mm에 대한 최종 상향량은 8 mm로 고정하고 Push 진행률에 비례해 위치에 적용한다. 상향량은 Saltelli 입력변수에 추가하지 않는다. [신규 실행 설정](../data_collection/push_saltelli_compensation8_20261208/collection_manifest.json)

## 2026-12-06 Lift·Push 최종 시뮬레이션과 선택기

최종 시뮬레이션 선정 결과 Lift C2는 `mass_kg`, Push C2는 `mass_kg`다. 최종 Lift는 Hurdle B이고 신규 Push는 `M0`다. 이 버전의 공통 선택기와 이전 압축 파일의 경로는 [통합 보고서](../analysis/final_lift_push_20261206T111110Z/FINAL_LIFT_PUSH_SIMULATION_AND_SELECTOR_REPORT.md)에 있다.

## 2026-12-06 사용자 확정

- 최종 시뮬레이션용 Lift 모델로 전체 1,024행을 학습한 Model B(Hurdle)를 채택했다. 기존 대응 평가 288회와 실행 중단 6회의 기록을 보존한다. Lift 신규 물리 실행과 중단 회차 재실행은 하지 않는다.
- Push 명령 범위 0.05–2.00 m/s의 새 Saltelli 1,024회 본수집을 승인했다. 속도는 목표 EE 위치의 이동 명령으로 정의한다. 기존 제어·물리·점수·재료 보정과 종료 조건을 그대로 사용한다. 승인된 실패의 학습·분석용 0 처리와 원본 null을 구분하며 미완료 행은 미완료로 보존한다.
- 신규 Push 자료에서 직접 Sobol과 선형 PCA, M0/A/B 비교를 수행한다. 물성 ST 점추정 1위로 Push C2를 결정하고, 기록된 행동 선택 성능을 우선해 최종 Push 모델을 고른다. 두 태스크 공통 선택기와 Ubuntu 이전 패키지를 준비한다. 노트북으로의 파일 전송 및 실물 제어는 이 작업의 범위 밖이다.
- Lift 후속 검증 모델로 Model B(Hurdle)를 선정했다. 확정 설정으로 1,024행 최종 학습과 기존 98개 Oracle 시나리오의 C0/C1/C2 대응 평가 294회를 승인했다. 기존 평가·선택기·Sobol과 운영 체크포인트를 보존하며 운영용 채택·배포는 이후 결정한다.
- Push 명령 속도 0.05, 0.10, 0.20, 0.50, 1.00, 2.00 m/s의 각 1회 파일럿은 기존 `push_0480` 조건에서 수행했다.
- 새 Push 명령 속도 범위는 **0.05–2.00 m/s**다. 접촉 높이 **0.55–0.90 H**, 측방 오프셋 **−0.15–+0.15 W**를 유지한다. 0.05–3.00 m/s 제안은 폐기했다. 기존 0.01–0.05 m/s 수집·모델·정규화·평가는 해당 버전의 기록으로 보존한다.
- Kernel PCA·관련 clustering, sigmoid→clip, Hard Clip, Linear + 출력 Clip 비교와 관련 후속 개발·실험을 종료했다. 기존 산출물은 보존한다. 기존 점수식의 Clip과 선택기 행동 범위 투영의 Clip을 유지한다. Lift·Push의 기존 MLP 구조와 체크포인트를 보존하고 신규 구조는 별도 논의로 결정한다.
- Viewer의 최종 J, 직접 구성항·중간식, 평가 상태, 현재 프레임 진단값을 구분한다. 최종 항목은 저장 기록과 확인된 점수 버전으로 재현한다. 미기록 항목은 N/A로 표기한다. 향후 Insertion을 재개할 별도 승인이 있을 때도 동일한 표시 원칙을 적용한다. 현재 Insertion 코드는 동결한다.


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


## 2026-11-12 최신 사용자 결정 — Insertion force3–6N 및 제한 경로 탐색

**[사용자 확정·구현]** Insertion 파지력 범위는3–6N이며앞으로생성하는표본·실행에적용한다. 과거7N입력/원자료를소급변경하지않는다. 일반높이범위.50–.90H는유지하며.70/.90/1.00/1.05/1.10/1.20H등은이번validation탐색후보일뿐새정식행동범위가아니다. 고정초기끝기반목표15mm·점수·슬롯.95W·78mm상승·제한관절/Joint6복귀·물리/수치검사는유지한다.

**[사용자 승인·진행중]** 최신극단20조건의7N만6N으로변환한별도validation에서조건당최대12개고유높이/하강비율(1/.8/.6/.4)후보를시험한다. I01/I05/I13대표geometry조건으로시작해알고리즘확인후나머지로확장한다. 무파지J0은해결로선정하지않고정상물리실패와수치/IK/충돌오류를구분한다. 기존데이터/표본보존,새Saltelli본수집은미실행이다.

## 2026-11-12 최신 승인 — 최신 Insertion 지정 극단20회

**[사용자 승인·실행완료, 설계변경없음]** 제한관절/Joint6복귀·파지상실중단비활성·Insert EE–슬롯사전차단해제의최신코드를그대로사용해사용자지정I01–I20만6worker로실행했다. 새validation은 `validation/insertion_joint6_return_extremes20_20261112T084512Z/`. 새Saltelli본수집/추가반복은실행하지않고기존기록을보존한다. 이전1회한정승인은그요청의범위이며이번지정20회승인과구분한다.

## 2026-11-12 최신 승인 — Insertion Joint6 기울기 복귀

**[사용자 확정·구현, 실제복귀미도달]** 기존Insertion Insert완료뒤Joint6을0rad로복귀하는tilt_return단계를추가한다. Joint1/4명령0, Joint2/3/5는삽입완료명령을유지하며Joint6만회전한다. 이후기존release/evaluate를실행한다. θ±15도기존행동변수외별도연구변수는없다. 기존경로·물리·관절제한·수치검사및파지상실중단비활성은유지한다. 대표조건80g/.5Nmm/μ.5/5N/.70H/+10도1회만실행했고Insert중기존수치오류로복귀미도달이므로실제복귀성공을확인한것은아니다.

## 2026-11-12 최신 승인 — Insertion Insert의 EE–슬롯 사전 차단 해제

**[사용자 승인·구현]** Insertion Insert에서 손가락/그리퍼–슬롯 예상 간섭을 기록하되 진입 차단에는 사용하지 않는다. 다른 Task와 Insertion 접근·파지·78mm상승·운반·Joint6기울기·정렬 경로, 제한관절IK, 물리·수치·관절제한 및 실제충돌검사는 유지한다. 파지상실 중단은 계속 비활성이다. 동일80g/.5Nmm/μ.5/5N/.70H/+10도 대표조건1회 재실행만 승인했으며 신규본수집/극단추가실행은 하지 않는다.

## 2026-11-12 최신 사용자 승인 — Insertion 관절 역할 및 파지 상실 중단 제거

**[사용자 확정·구현]** Insertion은Joint1/4 명령을0rad로고정하고Joint2/3/5만으로평면위치·초기pitch를제어한다. Joint6은Tilt에서만목표기울기로변경하고이후유지한다. 이전world+x Cartesian6D자세IK 대신 실제Joint6 모델축을사용한다. 파지접촉/힘정착의실패중단과물체이탈에따른진행차단을제거하고, 초기명목형상에서고정한경로를계속실행해마지막기존깊이점수를평가한다. 접촉·힘관측/servo는유지하며로봇충돌·수치·관절제한검사는완화하지않는다. Lift/Push 및Insertion의기존물성/행동범위·78mm/.95W/15mm/끝정점점수는유지한다.

**[승인 실행 범위]** 80g/.5Nmm/μ.5, 힘5N/높이.70H/+10도 대표조건1회만실행했다. 추가대표/극단/본수집은시작하지않는다. 실제서보각은명령0과별도로기록한다.

## 2026-11-12 사용자 승인 — Insertion 파지력·좌우 기울기

**[사용자 확정·구현]** Insertion 힘은 양면 정상력 합3–7N, 기울기는±15°로 변경한다. 기존 닫힘축(대략world+y) 주변 앞뒤 기울기를 **world+x 회전축의 좌우(y–z) 기울기**로 바꾼다. +각도는 물체 윗부분이−y로 기울어지는 부호다. 높이.50–.90H, 상대상승78mm, 슬롯.95W, 목표15mm, 기존 고정 초기끝 정점집합과 깊이/형상/fully-out 점수 및 물리·안전설정은 유지한다. 기존 Lift/Push 범위는 변경하지 않는다.

**[실행 범위]** 사용자 지정10개조합×±15°=20개만 `validation/insertion_lateral_extremes20_20261112/`에서 실행 완료했다. 기존Saltelli 본수집/표본은 이전 승인 조건의 원자료로 보존하며 새 조건과 혼합하지 않는다. Push null276개 재실행 및 신규3,072회 수집은 하지 않는다. Push 최저 접촉 높이 조사 결과는 범위 변경 승인이 아니며 사용자가 새 범위를 결정한다.

## 2026-11-10 본수집 명시 승인 및 시작 (최신 결정)

**[사용자 명시 승인·실행 중]** Saltelli D=6, N=128, calc_second_order=False, Task별1,024/총3,072회 본수집을 승인했다. 현재 범위는 Lift 힘.3–3N/높이.55–1.00H/가속도.05–.20, Push 속도.01–.05/높이.50–.90H/offset±.15W, Insertion 힘1–5N/높이.50–.90H/기울기±10도다. 공통 물성·zero arm·Push 초기닫힘·Insertion 상대78mm/.95W/15mm/양끝깊이·기존 물리 및 안전검사는 유지한다. 아래 과거의 본수집 미승인/미실행 지시는 이번 승인으로 대체됐다.

**[신규 버전·기존 자료 보존]** `data_collection/saltelli_main_20261109T151700Z/`에서6worker로 시작했다. 원 Saltelli의 ID/A/B/AB/정규화 좌표를 유지해 현재 범위로 별도 설계를 준비했고 source/config/design fingerprint를 확인했다. 오류/null 행은 삭제·대체·0변환하지 않는다. 실행 시작은 전체 결과의 유효성이나 Sobol 분석 완료를 뜻하지 않는다.

## 2026-11-09 후속 확정 — Lift 높이 및 Insertion 상대 상승

**[사용자 확정·구현]** Lift height_ratio는 **.55–1.00H**, Insertion 파지 후 EE **상대 상승은.078m(78mm)**로 변경한다. Lift 파지력.3–3N/가속도.05–.20, Push 설정, Insertion 파지력1–5N/높이.50–.90H/±10도/슬롯.95W/목표15mm/양 끝 깊이 점수는 유지한다. 새 시뮬레이션·I03 임의 수정·본수집은 이번에 실행하지 않는다. 기존 저장 설정과 표본은 보존하며 최신 범위로 재해석하지 않는다.

## 2026-11-09 파지력 후속 승인 — 최신 범위

**[사용자 명시 승인·구현]** Lift 파지력은 **0.3–3.0N**, Insertion 파지력은 **1.0–5.0N**이며 양쪽 손가락 접촉 정상력의 합이다. Push 및 모든 Task의 높이 .50–.90H, 나머지 물성·행동·점수·물리 설정은 유지한다. Task별 독립 균등5개/총15개 새 validation 실행만 승인했고, 기존20개 파일럿·Saltelli 입력/기록은 보존한다. 본수집은 시작하지 않는다. 기존 prepared v2는 이전 force bounds/source fingerprint의 기록이며 조용히 재해석하거나 재개하지 않는다.

## 2026-11-09 후속 사용자 명시 결정 — 아래 이전 현행 표보다 우선

**[사용자 승인]** Lift 파지 높이와 Push 접촉 높이는 모두 **0.50–0.90H**다. Push는 arm zero를 유지하고 finger qpos/ctrl을 닫힌 상태로 맞춰 시작하며, 닫힌 형상으로 초기 배치를 계산하고 실행 중 닫기 동작을 생략한다. Lift/Insertion의 개방 초기 상태, 물성·나머지 행동·점수·timestep/solver·안전 검사와 Insertion60mm/.95W/양 끝 깊이 평가는 유지한다.

**[사용자 Viewer 판단]** P02 정상 동작을 확인해 기존 문제 제기를 철회했다. P01은 파지력 부족에 의한 정상 물리 실패이며, P04–P07도 정상적인 시뮬레이션으로 판단했다. 재분석 요구가 아니다. 기존 점수·원자료를 소급 수정하지 않는다.

**[수집 경계]** 무손실 저장·계산 재사용·최대6 worker/단일 coordinator 구현과 최소 성능 검증 및 신규 표본 준비는 승인됐다. **3,072회 본수집은 미승인·미실행**이며 이전 표본/기록은 보존한다. 구체적인 구현·검증은 기술 현황의 collection_optimization 절을 따른다.

> **우선순위:** 최신 사용자 명시 승인 → 유지되는 기존 승인 → 제안/미확인 → 역사 자료.
> 이 문서는 연구설계 기준이다. 구현·실행 사실은 [기술 현황](SIMULATION_TECHNICAL_STATUS.md), 새 대화의 시작점은 [통합 인수인계](CHAT_HANDOFF_LATEST.md)를 읽는다.
> 아래 현행 절이 뒤의 역사 원문보다 우선한다. 과거 `0.01–1`, `0.1–1`, `0.1–2 log-uniform`, Insertion `0.70–0.85H`, 예산 `4572/4956` 등은 현행값이 아니다.

## 2026-11-09 최신 사용자 결정 — 승인과 구현 상태 구분 (최우선)

이번 지시는 **기존 MD 세 파일의 갱신만** 승인한다. 코드·설정·실험 데이터·fingerprint·Saltelli 입력을 수정하지 않으며 새 시뮬레이션/수집/테스트를 실행하지 않는다. 아래 최신 승인 내용이 뒤의 과거 범위보다 연구 방향에서 우선하지만, **실제 구현 완료를 뜻하지 않는다.**

| 항목 | 최신 사용자 승인/결정 | 현재 코드·기록 | 상태 |
|---|---|---|---|
| Lift 파지 높이 | 기존0.30–0.70H → **0.40–0.80H** | `research_spec.ACTION_BOUNDS['lift']`는 아직0.30–0.70H | **사용자 승인·구현 대기·신규 범위 미검증** |
| Push 접촉 높이 | 기존0.20–0.80H → **0.40–0.80H** | `research_spec.ACTION_BOUNDS['push']`는 아직0.20–0.80H | **사용자 승인·구현 대기·신규 범위 미검증** |
| Insertion 평가 깊이 | 좌우 끝의 깊이를 각각 계산하고 **덜 삽입된 쪽**을 사용하도록 변경할 계획 | 현재는 aperture 안의 정점 중 최소 z로 구한 단일 `inside_leading_depth_m` | **변경 방향 승인·정의 검토 필요·구현 대기** |
| P05 실패 원인 | 파지력 부족에 의한 물리 실패인지 저장 기록 확인 필요 | 최신 summary는 `bilateral_contact_lost_lift`, J=0 | **원인 확인 미해결; 파지력 부족으로 확정하지 않음** |
| Insertion 파지 후 상대 상승 | **60mm 유지** | `execution.insertion_lift_m=0.06` | **사용자 승인·구현 완료·실행 기록 존재** |
| Insertion 슬롯 내부 폭 | **0.95W 유지**; 45mm 물체에서42.75mm | `INSERTION_SLOT_WIDTH_RATIO=.95`, fixture.width_ratio=.95 | **사용자 승인·구현 완료·실행 기록 존재** |

**Insertion 정의 검토 필요:** ‘좌우 끝’의 좌표계/추적 방식과 정점 집합, 삽입축과 기준면, 물체 변형·회전 시 끝 판정, 한쪽 끝의 aperture 이탈·정점 없음·음수 깊이 처리 등을 정해야 한다. 세계 x/y나 특정 모서리를 임의로 확정하지 않는다. 15mm 목표, shape 항, 해제 후0.3초 평가, fully-out 등 기존 규칙을 추가 승인 없이 함께 바꾸지 않는다. 현재 식/과거 J는 기존 깊이 정의에 따른 기록으로 보존하고 새 기준 점수인 것처럼 해석하거나 덮어쓰지 않는다.

**설계와 데이터 정합성은 구현 대기:** 기존 3,072개 입력과 준비 collection은 이전 높이 범위로 만들어졌다. 새 승인 범위에 맞는 표본이라고 재해석할 수 없으며, 새 Lift 상한0.80H도 기존 극단 검증으로 검증된 것이 아니다. 과거 ID·값·순서·A/B/교환행과 fingerprint는 보존한다. 새 범위의 규약·검증·정규화·표본 설계/수집 버전·fingerprint 반영은 차기 코드 작업에서 검토할 항목이며, **이번에는 표본 재생성·재매핑·재수집을 승인하거나 실행하지 않는다.** 변경 전후 데이터·평가 버전을 혼합하지 않는다.

그 밖의 m=10–200g, k_eff=.4–1.0N/mm, μ_table,eff=.1–1.0 및 독립 균등분포, 다른 행동 범위, C0/C1/C2 정보 제한, MLP·최적화·예산 등 기존 승인은 유지한다. P01 기존 제어/P03 고정 orientation 유지 결정도 존속한다. 새 높이 범위가 해당 오류를 해결했다고 주장하지 않는다. **3,072회 본수집은 미실행·보류**다.

## 현행 1. 연구 목적과 승인 상태

**[사용자 승인]** POSTECH 종합설계: **Task-aware Selective Probing for Deformable Object Manipulation**.
Task별 물성 중요도가 다른지(H1), top-1 물성만 측정한 C2가 C0보다 좋은지(H2), C1에 가까운 성능으로 probing 비용을 줄이는지(H3)를 검증한다. 가설이 입증됐다는 의미는 아니다. 현재 Task는 Lift / Push / Insertion이며 Grasp/Drag는 과거 개발 이력이다.

## 현행 2. 물성·행동·힘 정의

**[사용자 승인, 코드 일치 확인]** 세 물성은 독립 균등분포다.

| 물성 | 범위 | 단위/해석 |
|---|---|---|
| m | 10–200g = 0.010–0.200kg | 물체 총질량 |
| k_eff | 0.4–1.0 | N/mm, 가상 압축 프로토콜의 힘–실제 변위 기울기 |
| μ_table,eff | 0.1–1.0 | 물체–테이블 유효 마찰 |

μ_grip=0.5와 damping은 통제 물리 설정이며 독립 측정/선택 입력이 아니다. k_eff를 Young(Pa)에 직접 대입하지 않는다. 강성 가상 보정의 ±5% 기준, 실제 압축률 2–10%, 유효 표본 최소 8개는 유지한다. 이는 실물 보정 완료를 뜻하지 않는다.

**아래 행동표는 2026-11-08까지의 기존 승인 및 현재 코드 범위다. 높이 범위의 최신 승인은 위 2026-11-09 절이며 아직 미구현이다. 과거 수치와 실행 재현을 위해 아래 값을 보존한다.**

| Task | 기존 승인·현재 코드 행동 3개 | 고정 목표 |
|---|---|---|
| Lift | 총 파지 정상력 0.3–2.0N; 높이 0.30–0.70H; 상승 가속도 0.05–0.20m/s² | 물체 바닥 50mm, 최초 도달 이후 4초 유지 |
| Push | 속도 0.01–0.05m/s; 접촉 높이 0.20–0.80H; 측방 offset −0.15–+0.15W | +x로 물체 중심 70mm, 실제 접촉 해제 후 0.3초 평가 |
| Insertion | 총 파지 정상력 0.3–3.0N; 높이 **0.50–0.90H**; 기울기 −10–+10° | 깊이 15mm, 삽입/닫힘 속도 10mm/s, 슬롯 gap=0.95W (45mm 물체: 42.75mm) |

Task의 파지력은 **양손가락 접촉 정상력의 합[N]**이다. actuator 출력/실물 effort를 보정된 접촉력으로 간주하지 않는다. 강성 측정은 이와 별개로 **양면 정상력 평균(한 면의 압축력)**을 사용하며 두 배로 바꾸지 않는다. 현재 주 연구 물체는 명목 45mm cube이며 profile의 기본질량과 표본 질량을 구분한다. 다른 형상 profile의 존재가 동등한 연구 검증을 뜻하지 않는다.

## 현행 3. 기존 승인·현재 구현 점수와 실패 분류

**Insertion depth 정의의 최신 변경 계획은 상단 구현 대기 절을 따른다. 아래 식과 기존 실행 점수는 아직 좌우 끝 평가를 구현한 결과가 아니다.**

```text
ε = max_t max(0, (W0 − W(t))/W0)
δ = max(0, ε − 0.10)
Q_shape = (1+exp(−0.08/0.03)) / (1+exp((δ−0.08)/0.03))
J_Lift = R_hold × Q_shape
J_Push = (1+exp(−0.005/0.002)) / (1+exp((d−0.005)/0.002))
J_Insertion = clip(depth/0.015,0,1) × Q_shape
```

**[사용자 승인]** d와 depth는 m 단위다. Lift 미도달은 hold=0이며, Push 낙하/Insertion fully-out은 각각 0이다. Push/Insertion은 실제 접촉 해제 후 0.3초를 확인한다. **Lift 미세 슬립·근소 목표 높이 미달 추가 개선은 중지**한다. 이를 이유로 점수·성공 허용오차를 변경하지 않는다.

- 정상 물리 실패: 수치적으로 유효한 실제 평가가 완료되면 원래 점수(0 포함)를 기록한다. 실패 이름만으로 0을 만들지 않는다.
- IK/예상 가능한 실행 실패: execution_error, J=null.
- 수치 오류/element inversion: numerical_invalid, J=null.
- 목표 강성 보정 실패: calibration_failed, J=null.
- 위험 충돌·평가 시점 미확인·중단 기록은 평가 완료로 위장하지 않는다. 저장·무결성·시스템 장애는 전체 중단한다.
- 유효 J는 점수 계산 자격이며, 실물 타당성·Task 성공·최종 학습 데이터 채택을 보증하지 않는다.

## 현행 4. C0/C1/C2 정보 장벽과 행동 최적화

**[사용자 승인; 전체 파이프라인 미실행]** 같은 Task 점수 예측기와 행동 영역·검색 예산을 사용하고 제공 물성 정보만 다르게 한다.

| 조건 | 측정 정보 | 행동 선택의 물성 조합 |
|---|---|---|
| C0 | 0개 | 세 미측정 물성을 적분/평균한 1,000개 조합 |
| C1 | 3개 모두 실제 추정 | 추정된 1개 조합; oracle 참값 아님 |
| C2 | Task별 직접 Sobol total-order의 물성 top-1만 추정 | 나머지 물성 불확실성을 평균하는 100개 조합 |

C2는 전체 6입력 중이 아닌 **물성 3개 중 top-1**을 선택한다. 미측정 참값을 행동 선택에 넣지 않는다. C0/C2 행동 선택용 조합과 Saltelli 설계는 별개다.

Task별 Mini-batch MLP로 J_hat=f_task(물성3,행동3)를 학습하고, 동일한 데이터로 직접 Sobol을 계산한다. Multi-start Gradient Ascent: [0,1] 정규화, 8개 시작점, Adam lr=0.03, 시작점당 최대 50회라는 기존 승인을 유지한다. **코드/학습/최적화 실행 완료를 뜻하지 않는다.** MLP 구조·학습 세부 및 독립 평가의 구현/검증은 별도 확인이 필요하다.

## 현행 5. 표본·개발·평가 예산

**[사용자 승인]** Saltelli N=128, D=6, calc_second_order=False. A/AB_0…AB_5/B의 8행 block, Task별 1,024행, 총 3,072행이다.

| 용도 | 계획 횟수 | 현재 실행 상태 |
|---|---:|---|
| 학습 + 직접 Sobol에 공동 사용 | 3,072 | 표본 존재; 수집 미완료/Task 복구 검증 중 |
| 개발 검증 | 441 | 미실행 |
| 독립 평가 | 882 | 미실행 |
| 초기 계획 합계 | **4,395** | 계획 예산이며 완료 횟수 아님 |

독립 평가는 Task별 98개 공통 시나리오 × C0/C1/C2 × 3Task = 882라는 기존 기준을 유지한다. 개발 441의 세부 실행표는 승인 자료와 대조한 뒤 구현하며 임의 재설계하지 않는다. 파일럿·과거 개발 이력을 이 계획 데이터로 혼합하지 않는다.

누락 J를 0으로 대체하거나 오류 행을 제거해 정상적인 직접 Sobol을 계산하지 않는다. 기존 3,072개 표본의 ID·값·순서·A/B/교환행을 유지한다. 초기 자세/배치가 달라진 결과는 과거 v2/v3와 별도 버전으로 보존하고 **새 배치의 학습/Sobol 데이터로 과거 결과를 승계하지 않는다.**

## 현행 6. 최신 사용자 지시와 남은 승인 경계

**[추가 사용자 승인 — PiPER IK/경로 안정화]** 기존 DLS를 우선 유지하며 seed·경계 처리·line-search·대체 경로의 최소 수정과 대표/극단 재검증을 수행한다. 관절 제한·IK 최종 허용오차·점수·물성/행동 범위를 느슨하게 하지 않는다. **본수집은 시작하지 않는다.**

**[이번 조사 중 사용자 명시 결정]** P03은 **고정 Push orientation 유지, 안전 불가 조건으로 보고**한다. P01은 **기존 제어 유지, 안전 불가로 보고**한다. P01 접근 EE 피드백 보정은 승인되지 않았고 도입하지 않았다. 이 결정은 행동 범위 축소나 오류 J=0 대체 승인이 아니다. 두 조건을 임의로 제거한 Saltelli/Sobol 분석도 허용하지 않는다.

**[추가 사용자 승인 — Insertion 60mm 검증]** 파지 후 EE 상대 상승 거리를 40mm에서 **60mm**로 변경한다. 절대 z 지정이나 연구 행동변수 추가가 아니다. zero 초기 자세, 슬롯 .95W, 목표 깊이15mm, 기존 행동 범위·점수·접촉 검사를 유지한다. 대표 Insertion 1개와 명시된 극단 조건7개를 별도 검증하며 **3,072회 본수집은 실행하지 않는다**. 결과는 기술 현황과 새 validation 원자료를 따른다.

**[사용자 승인]** 공통 초기 arm qpos는 **[0,0,0,0,0,0] rad**, arm ctrl과 일치, qvel=0, 손가락 기존 개방폭 [0.035,−0.035]m 유지. 이는 연구 물성 입력/점수 변경이 아니라 실행 초기조건이다. 세부 구현·실패 결과는 기술 문서에 둔다.

**[최신 사용자 승인 — 2026-11-08 Task 복구 지시]** Insertion 슬롯 내부 유효 폭을 **0.90W → 0.95W**로 변경한다. 삽입 깊이 15mm, 행동변수·점수는 유지한다. zero 초기 자세를 유지하면서 과거 정상 동작 경로를 조사하고 필요한 최소 IK·경로 수정 및 대표 소규모 검증을 수행할 수 있다. 관절 제한·안전 조건을 완화하거나 물성·점수를 변경하는 권한은 아니다. **이번 지시에서는 3,072회 수집을 시작하지 않는다.** 과거 문서 정리 전용 제한과 전 단계 통과 후 자동 수집 지시는 이 최신 작업 범위보다 우선하지 않는다. 실제 복구 결과와 미해결 사항은 기술 현황을 따른다.

실제 PiPER 힘·질량 추정 분해능, 마찰 probing, 카메라 정렬, 실물 재료/접촉 보정, 통계적 비열등성 기준 등은 시뮬레이션 코드의 존재로 해결됐다고 간주하지 않는다. D435i 정렬은 승인 연구 의도이나 현재 기록은 simulator truth이며 실물 센서 실험은 별도 노트북 작업이다.

---

<details>
<summary>역사 원문 보존 — 아래는 갱신 전 기록이며 상단 현행 기준보다 우선하지 않음</summary>

# Current research decisions — source: 2026-10-07 final integration

**Source of truth**: `source/연구계획_최종통합_2026-10-07.md`, especially sections 0, A1–A9, B1. The source's appendix contains historical versions. Its phrase "final" means the latest consolidated handoff, NOT completed experiments or full approval of all numerical proposals.

## Goal and hypotheses — user-confirmed direction
Research title: **Task-aware Selective Probing for Deformable Object Manipulation**.

Question: can the robot measure only the **task's Sobol-total-effect top-ranked physical property** while approaching full-probing task performance and reducing real probing time?
- H1: the importance/ranking of properties changes by task; assess direct Sobol sensitivity of simulated task scores.
- H2: selected 1-property probing (C2) improves task score over no probing (C0).
- H3: C2 maintains performance close to full probing (C1) while reducing probing cost.
- Do not assume H1/H2/H3 are proven. Equivalence/noninferiority margin, statistical criteria, actual experimental repeats remain pending.
- This is NOT a general world model or an ACT/VLA/RL policy-learning project.

## Current tasks and properties — user-confirmed direction
Current tasks: **Lift**, **Push**, **Insertion**. `Drag` is superseded. `Safe Lift` has been renamed `Lift`.

Current property candidates:
- `m`: payload mass (kg or g); to be estimated via PiPER joint effort and matched lifting, pending real resolution results.
- `k_eff`: effective compression stiffness (N/mm or N/m); estimate from compression force–displacement slope if force scaling is calibrated. An effort–displacement slope is only a proxy until calibrated.
- `mu_table,eff`: effective object–table kinetic friction coefficient, dimensionless; practical probing methodology not yet settled and depends on hardware-speed work.

Excluded from selection/prediction as independently probed properties: `c` (damping), `mu_grip` (gripper friction). These remain controlled simulator physical settings where needed; do not automatically delete their physical effects. Compression-release *recovery observation as a probe* has been explicitly removed.

Controlled physical samples: near-identical ~30×30×30 mm deformable blocks. Distinct everyday object shapes are NOT part of the core quantitative dataset without a shape model; optional later external qualitative/robustness check only. Same body + same carrier + varied internal mass is a **candidate**, not yet validated or approved as manufactured samples.

## Comparison conditions — confirmed
- C0: measure **zero** of m/k_eff/mu_table; choose a task action by expected score across all three uncertain properties.
- C1: actually estimate **all three** properties; do not treat as oracle access to true values.
- C2: measure task-specific Sobol total-effect **top one** property; integrate expected score over uncertainty in the other two.
- For all, use the same score prediction model, action space and search budget; only the supplied property information differs. True simulation labels may be logged for scoring/evaluation but may not leak into action selection.
- Sobol influence and the value of measuring a property are different; comparative experiments H2/H3 are indispensable.

## Confirmed task goals
**Lift**
- Desired object bottom height: 50 mm above the tabletop.
- Hold duration: 4 s after reaching that height.
- Historical nominal vertical lift speed: 20 mm/s. Its relation to a newly proposed acceleration control parameter needs specification.
- Shape-preservation score: below or equal 10% compression receives no deformation penalty; use inherited approved shape score formula below.

**Push**
- Desired displacement of object center: 70 mm.
- Contact tool: outside of closed gripper.
- Final object center measured 0.3 s after actual release of contact, not merely after the command finishes.
- Position-score sigmoid form approved; numerical shape coefficients `r_pos`, `s_pos` NOT approved.

**Insertion**
- Goal: partial insertion plus minimizing unnecessary deformation.
- Approved insertion depth 15 mm.
- Target insertion and gripper-closing speeds: 10 mm/s each; actual force-mode semantics and transition to holding remain to be verified.
- Use gripper **effort command**, rather than compression-rate command, as the first proposed action variable direction; concrete numerical range is pending.
- No automatic regrasp as an assumed part of the main task.

## Task score details and approval states
Lift inherited approved score:

```text
compression(t) = max(0, [W0 - W(t)] / W0)
epsilon = max_t compression(t)
delta = max(0, epsilon - 0.10)
Q_shape = [1 + exp(-0.08/0.03)] / [1 + exp((delta-0.08)/0.03)]
J_Lift = R_hold * Q_shape
```

- If target height is never reached, score zero. `R_hold` is the achieved fraction of the 4-second holding interval.
- Compression 10% tolerance and `0.08 / 0.03` shape-score parameters are inherited approved values; do not silently replace actual object width by commanded gripper opening.

Push approved score form:

```text
Q_pos(d) = [1 + exp(-r_pos/s_pos)] / [1 + exp((d-r_pos)/s_pos)]
J_Push = Q_pos(d)
```

- `d`: distance from actual object-center position after 0.3 s post-contact-release to fixed target center.
- Object falling off table gives score zero.
- `r_pos` and `s_pos` remain **unspecified**; old 5 mm/1–2 mm illustrative values are not approved.

Insertion:
- **Approved objective**: insertion success + low unnecessary deformation.
- Proposed but **NOT approved**: 27 mm slot, partial depth score, position/angular smooth penalties with 3 mm / 5° scales, 10% deformation tolerance and 18% penalty inflection, 0.3 s after gripper release, product of three score terms. Do not encode as immutable score without user approval.

## Proposed action variables — NOT automatically approved
Latest proposal bundle (source A4.2):

| Task | Variables | Latest proposed values | Status |
|---|---|---|---|
| Lift | gripper effort, grasp height, upward acceleration | 0.5–3.0 command units; 0.30–0.70 H0; 0.05–0.20 m/s² | whole latest bundle awaiting approval; height interval existed in older approval |
| Push | push speed, contact height, lateral offset | 10–50 mm/s; 0.20–0.60 H0; -0.15–+0.15 W0 | latest bundle awaiting approval, though first two intervals existed in older approval |
| Insertion | gripper effort, grasp height, entry inclination | 0.5–3.0 command units; 0.70–0.85 H0; -10° to +10° | effort-variable direction approved, height provisionally held, numerical range/inclination awaiting approval |

Insertion inclination means rolling object left/right about gripper-closing axis to enter with a lower corner first; not yaw. Proposed 27 mm slot must be physically checked for gripper interference, and is not approved.

Historical Grasp/PUSH/Drag motion control parameters in simulation files are for the *old development setup*; do not quietly merge with these latest action-variable proposals.

## Property ranges / prior distributions
- Mass: **range & distribution undecided**; user will provide.
- Effective table friction: **range & distribution undecided**; user will provide. Old 0.1–1.0 uniform is not current default.
- Effective compression stiffness: `0.1–2.0 N/mm` log-uniform is **an assistant's proposal awaiting approval**, not user-approved. Also E (Pa) != k_eff (N/mm); the MuJoCo `young` field cannot receive k_eff directly.
- Old `E=5–1000 kPa, c=0.001–1 s, mu_grip=0.1–1.5, mu_table=0.1–1.0` belonged to replaced 4-property design. Keep only as legacy source context.
- Standard Sobol sampling assumptions and feasibility constraints must be established before sampling. Do not delete infeasible sampled rows afterwards without accounting for distortion.

## Probing methods / approval
- Mass: matched unloaded/loaded PiPER joint effort lift, PhysCaP-style gravity / Jacobian estimation. Empirical PiPER mass resolution has **not** been supplied in this source.
- Stiffness: measure force/effort **while compressing**, with displacement; do not restore the 5-second recovery observation from the deprecated `c`-probing plan. Proposal: 2 mm/s, to 10% total width compression, fit 2–10% section; this *new k method bundle is not yet approved* even though some old E-probing movement values had prior approval.
- Table friction: short pushing and object-motion observation; whether a free-deceleration estimator is suitable awaits speed measurements; no new free-deceleration strategy is declared approved.
- The preferred probing-time boundary communicated by the user: `T_probe = time estimate becomes available − first object contact`. Handling C1 overlapping actions, failure, retries, return time, etc. remains to be finalized; do not sum independent step durations twice or claim shorter time based solely on number of measured properties.

## Simulation / model and sensitivity pipeline — confirmed direction
1. Draw structured `(theta, u)` samples: theta = (m, k_eff, mu_table), u = 3 task-specific action variables (if latest 3-variable proposals are retained), hence provisional D=6.
2. Run MuJoCo, record true task score `J` along with inputs, configuration and seed.
3. Use the **same score dataset** for direct Sobol total-effect computation and fitting `J_hat = f_task(theta,u)`.
4. Select C2 property as top **among 3 physical properties**, not top among all 6 inputs.
5. For each candidate action `u`, maximize expected predicted score over unknown properties conditioned on what C0/C1/C2 actually measured. Integrate uncertainty, do NOT plug in only mean physical parameters.
6. Develop, freeze the model/score/sampling/selection criteria, then run independent simulation and real evaluations for H2/H3. Do not tune from final evaluation results.

Provisional recalculation if 3 physical + 3 action parameters are retained:
- SALib-style Saltelli count, N=128, `calc_second_order=False`: N × (D+2) = 1,024/task, three tasks = **3,072** jointly used for Sobol/model training.
- Development: 300 (retained older start budget).
- Independent evaluation: 1,200 (retained older start budget).
- Total: **4,572**. This is a conditional arithmetic update, not evidence that 3,072 episodes have been run.
- Old D=7 starting plan: 3,456+300+1,200=4,956, preserved as history, not today's current 3-property count.

## Important literature anchors and limits
- PhysCaP (2026): idea for joint torque-based mass sensing; reported approximately 38.1 ± 26.0 g MAE under its conditions. **Not** PiPER's experimentally verified mass resolution in this project.
- PokeFlex: comparison values for practical force–compression slopes; does not establish our sample distribution.
- Wiggle and Go!, Poke and Strike: active probing/information-value framing. They do not guarantee Sobol top-1 probing is optimal.
- See the full source section A8 for papers and precise scope of citations.

## Numbered research decision ledger
Source B1 retains items 1–20. Do not renumber them or mark pending tests completed. Important: items #1 mass resolution, #2 maximum velocity, and dependent friction #7 await separately collected results. #3 gripper force conversion/resolution remains unverified. #4/5 and #10–16 include approval-pending proposals. #6 excludes recovery probing; #8 excludes c and mu_grip as inferred input properties; #9 confirms current three tasks.

## Explicit user decisions 2026-11-02 / B3–B5 implementation authorization 2026-11-03

This section supersedes conflicting earlier pending/proposal labels above; historical text is preserved. Core physical samples:45³mm132.75g squishy and50×60×50mm35g silicone doll;50³mm77.82g wood separate robustness. Uniform physical domains:m10–200g,k_eff.1–1N/mm,mu_table_eff.1–1. Lift:grip command.3–2N,height.3–.7H,acceleration.05–.2m/s²;50mm/4s;J=R_hold×approved10%-tolerance shape sigmoid. Push:speed10–50mm/s,height.2–.8H,offset±.15W;distance is not an action;70mm object goal,+.3s after release;sigmoid r5mm/s2mm,fall0. Insertion:grip command.3–3N,height.7–.85H,tilt±10°,gap.9W,depth15mm/speed10mm/s;+ .3s after release;J=clip(depth/15mm)×sameShape,fullyout0,no extra pose score.

User also approved D435i common front-face/EE alignment and the6D/Task Saltelli N128/1024Task/3072total pipeline,development441/independent882/4395initial budget,98 common scenarios/Task across C conditions,Task mini-batch MLP,0/3/1 information barrier,1000/1/100 property combinations,8-start Adam lr.03/max50 with[0,1] normalization and same action domains/settings. These pipeline/sensor parts are NOT implemented or executed by B3–B5. No unmeasured actual truth may enter action selection.

User explicitly confirmed on2026-11-03: the grip-force research action is the SUM of the two fingers' contact normal forces, in N. Lift.3–2N and Insertion.3–3N are bilateral totals, not per-finger values and not position-actuator outputs. Active research config/CLI now enforce sum. This resolves the earlier pending question. The virtual k_eff compression protocol separately records per-face compression force; it is not silently doubled by the task-action convention.


## Explicit user decision 2026-11-03 — softer stiffness prior

User-confirmed; supersedes the earlier0.1N/mm lower bound: independent uniform physical domains are mass10–200g, effective stiffness0.01–1.0N/mm, table friction0.1–1.0. Gripper friction remains the controlled value0.5. The representative material-change request targets k_eff0.01N/mm and table friction1.0 while preserving each saved task's mass, geometry, action, actual timestep and controller. k_eff is mapped through the existing virtual compression calibration, not assigned directly to Young's modulus. No change to action domains, scores or permission to collect Saltelli/training/evaluation datasets.

</details>
