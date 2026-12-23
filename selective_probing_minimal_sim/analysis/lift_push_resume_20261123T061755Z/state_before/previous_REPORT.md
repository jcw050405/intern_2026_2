# Lift 최종 수정·Lift/Push 신규 Saltelli


## 최종 상태 — 반복 수치 오류로 중단

**Lift 본실험은712/1024 완료 후 중단했고, Push 본실험은 시작하지 않았다. 신규 Sobol·C2는 미산출이다.** 파일럿 통과 후 실제 본실험을 시작했으나 후반부 오류 집중으로 실행 중단 기준에 도달했다. 별도 연구설계/물리/제어 변경이나 자동 재개는 하지 않았다.

Lift 완료행은 index0~711의 연속712행, 즉89개 완전 기저 블록이다.39개 블록312행은 미실행으로 보존했다. N128을 요구한 연구설계 대신 N89 지수를 제시하거나 블록을 임의 삭제·대체하지 않았다. 오류 집중으로 결정된 중단 시점이므로 이712행의 분포는 완료된 부분 데이터의 기술통계이며, 전체 승인 범위의 확정 분포나 구1024행 대비 독립 효과 추정으로 일반화하지 않는다.

완료712행 기준 원래 J=0 295개(41.43%),J=1 35개(4.92%),부분373개(52.39%),null9개(1.26%). 파생0은295+9=304개다. 유효703개 중 Q_shape<1은492개다. 부분 점수는 구 데이터13/1024보다 수적으로 많지만, 새 본실험이 미완료이고 범위·점수식·seed가 함께 달라 원인을 단독 분리하지 않는다. 원래0점 원인은 상승 중 양측 접촉 상실250건과 목표힘 미안정45건이다. 이 유효0점과 수치 오류9건을 구분한다.

수치 오류9건은 전부 Observed tetrahedron inversion이다. 단계는 hold2건,실패 관측2건,grasp_settle5건이다. 마지막5건은 동일 기저 블록88의 관련 Saltelli 행0704/0705/0707/0708/0710에서 발생했다. 공통적으로 k≈0.33288 N/mm,h≈0.97245H,F≈5.29243~5.67351 N이며 최소 tetrahedron 부피비가 음수였다. 이들은 독립9개 물성 시나리오라는 의미가 아니다. 관련 행의 힘·강성·높이 등이 함께 바뀌므로 특정 변수 하나를 원인으로 확정하지 않았다.

3/최근8 수치오류라는 **작업 실행부에서 정해 기록한 안전 기준**이 발동한 뒤 신규 배정을 멈추고 이미 실행 중인 worker를 drain하여 최종712행이 됐다. 이는 사용자가 지정한 정확한 수치나 새로운 연구 점수 정의가 아니다. 누적 전체 비율9/712는 작지만 해당 구간에 오류가 집중된 것이 발동 사유다. 누적 파생0 승인과 반복 오류에 대한 실행 중단을 구분했다. Push는 순차 실행의 다음 Task로 준비돼 있었으나 비정상 종료 후 다음 Task를 시작하지 않는 안전 처리로 미시작 상태다. 자세한 입력·오류는 stop_analysis.json과 원래 summary/receipt에 보존했다.

재개 또는 다른 중단 기준이 필요하면 그 결정은 이번 결과와 별도로 다뤄야 한다. 현재 실행은 모두 종료됐으며 미실행312행,Push1024행을 자동 실행하지 않는다. 기존 MLP 문제 해결·새 C2 선정·새 ST의 증가/순위 재현을 주장하지 않는다.

검증: 관련22개 단위 검사 통과. 새703개 유효 점수 재계산 일치,712개 원래 summary/ledger/receipt J 대응 확인,기존A/B48개 산출물 해시 보존,기존 collection 핵심4파일 해시 보존. 삭제된 것은 승인된 기존Lift/Push trajectory2048개뿐이며 신규 데이터와 Insertion trajectory674개를 보존했다. 삭제로 이전Lift/Push 원시 좌표를 이용한 새로운 형상 지표 재계산과 전체재생은 불가능하며,summary/metrics/contact/입력/점수/기존분석 배열은 남아 있다.

## 1. Lift 최종 설정 및 코드 변경

Lift F=0.3~6.0 N, h=0.55~1.00H, a=0.05~0.20 m/s². 이번 활성 소스 수정은 `minimal_scene/research_spec.py`의 Lift force bounds 한 줄(3~6→0.3~6)뿐이다. 앞서 만든 Lift 전용 `lift_shape_score`의 δ=max(0,ε_max), 기존 sigmoid 계수·상한clip·exp overflow 방지, R_hold 및 기타 판정을 유지한다. config의 기존 기본4.5 N은 범위 내이므로 그대로다. Push·Insertion 점수·행동·solver·접촉 설정·제어는 변경하지 않았다. 기존 MLP 및 selector는 구버전 그대로 보존했다.

## 2. 파일럿 결과와 실행 가능성

|파일럿|m [g]|k [N/mm]|F 명령/관측 [N]|안정화|Q_shape|원래 J|상태/오류|
|---|---|---|---|---|---|---|---|
|lift_pilot_00|20.0|0.3|0.3 / 0.28645567615278983|False|0.9993725243058691|0.0|completed_physical_failure:grip_force_target_not_settled|
|lift_pilot_01|20.0|1.0|6.0 / 5.777701880318583|True|0.9721112577194715|0.9721112577194715|completed:None|
|lift_pilot_02|105.0|0.3|6.0 / 5.39680350018077|False|0.8154913928214113|0.0|completed_physical_failure:grip_force_target_not_settled|
|lift_pilot_03|105.0|1.0|0.3 / 0.28731416651960995|True|1.0|0.0|completed_physical_failure:bilateral_contact_lost_rise|
|lift_pilot_04|190.0|0.3|3.0 / 2.8665922041771754|True|None|None|numerical_invalid:bilateral_contact_lost_rise|
|lift_pilot_05|190.0|1.0|6.0 / 5.759006924552322|True|0.9631456137797426|0.7848432820288294|completed_physical_failure:height_tracking_travel_limit|

실제 파일럿6회: 원래0점3,1점0,부분2,null1. null은 승인 메시 반전의 파생0이며 정상 압축/변형 관측으로 취급하지 않는다. 파일럿은 본실험과 합치지 않았다. 파일럿 seed2026112202.

파일럿 최종 gate: {'checks': {'all_six_finished': True, 'completed_without_system_error': True, 'not_repeated_numerical': True, 'no_unapproved_null': True, 'force_6N_established': True, 'low_force_command_recorded': True, 'shape_penalty_observed': True, 'shape_arithmetic_matches': True, 'score_matches': True}, 'passed': True, 'numerical_count': 1, 'policy': 'latest user approval allows isolated mesh inversion as derived0; never treated as valid deformation', 'review_hold_note': 'Original six pilot episodes completed without reruns; manual hold was solely for driver review; raw runtime/stop marker unchanged.'}

기록된 검토용 중단은 모든6개 파일럿 배정 후 자동 본실험 전환만 막고 실행 중 파일럿을 모두 마친 것이다. 원래 runtime/STOP/gate는 보존했다. 검토된 main_driver.py가 정확한 중단 이유·6개 완료 ledger·실질 gate를 재확인해 pilot_gate_reviewed.json을 저장했다. 물리 실패나 수치 오류를 숨기기 위해 gate를 바꾼 것이 아니다. 수치 오류2건 이상은 파일럿 보류다. 본실험은 연속3회 numerical,최근완료8개 중3개 numerical,32개 이상에서누적20% numerical 중 하나면 배정 중단 후 drain한다. 미승인 null·무결성·시스템 오류도 보류하고, 한Task 비정상 중단 시 다음Task를 시작하지 않는다. 기준은 데이터 삭제/대체가 아닌 실행 안전 기준이며 실제 완료 순서를 guard에 기록했다.

## 3–4. 신규 수집 결과·J 분포·null 원인

|Task|완료/계획|원래0|원래1|원래부분|원래null|파생0|Sobol|
|---|---|---|---|---|---|---|---|
|lift|712/1024|295|35|373|9|304|not computed; incomplete structured dataset or unapproved null; rows not dropped|
|push|0/1024|0|0|0|0|0|not computed; incomplete structured dataset or unapproved null; rows not dropped|

- lift: runtime=stopped_by_request; stop={'requested_at_unix': 1795361496.390225, 'requested_by_pid': 1449237, 'reason': 'three_numerical_failures_in_last_eight_completions'}; 유효 Q_shape<1=492/703. null 원인={"numerical_invalid:None:FloatingPointError('Observed tetrahedron inversion')": 7, "numerical_invalid:grip_force_target_not_settled:FloatingPointError('Observed tetrahedron inversion')": 1, "numerical_invalid:height_tracking_travel_limit:FloatingPointError('Observed tetrahedron inversion')": 1}.

- push: runtime=미시작; stop=None; 유효 Q_shape<1=0/0. null 원인={}.

입력 D6/N128, 각8행 A/AB_0..AB_5/B,2차지수 제외. 신규 지정 seed Lift2026112203,Push2026112204. 기존 본실험20261103/04 및 앞선 파일럿과 다르다. 생성·실행하지 않은 Task의 지정 seed를 실행된 데이터로 표현하지 않는다. Task별 별도 collection과 source snapshot/receipt/무손실 trajectory를 저장하고 기존 collector의 잠금·디스크 reserve·input/fingerprint 검증을 재사용했다. 완료/미완료/원래null을 구분하며 행 재실행이나 누락행 대체는 없다.

메시 반전 numerical_invalid만 최신 승인으로 파생0을 허용했다. 기존 승인된 Push robot_environment_contact/release_not_observed null도 파생0을 허용한다. 미승인 오류유형은 임의로0을 부여하지 않고 파생값도 미정으로 보존하며 중단한다. 원래 score/status/error/valid_score_row를 정상 물리 결과로 바꾸지 않았다. valid Q_shape 통계는 numerical-invalid를 제외한다. 힘 안정화 실패도 기존 안전 관측으로 유효 J=0이 나온 경우와 null을 구분했다.

## 5–6. 직접 Sobol·95% CI·C2

### lift

|변수|기존 S1 [CI]|기존 ST [CI]|신규 S1 [CI]|신규 ST [CI]|
|---|---|---|---|---|
|mass_kg|0.63530 [0.42239, 0.85298]|0.87763 [0.69653, 1.07314]|미산출|미산출|
|keff_N_mm|-0.04647 [-0.11067, 0.00029]|0.05389 [0.00001, 0.12417]|미산출|미산출|
|mu_table|-0.00001 [-0.00003, 0.00000]|0.00000 [0.00000, 0.00000]|미산출|미산출|
|grip_force_N|0.21573 [0.04160, 0.40250]|0.46568 [0.31796, 0.63056]|미산출|미산출|
|height_ratio|-0.01052 [-0.08078, 0.06274]|0.10778 [0.03435, 0.20456]|미산출|미산출|
|acceleration_m_s2|0.00097 [0.00009, 0.00222]|0.00002 [0.00000, 0.00005]|미산출|미산출|

완전한1024개 새 구조화 점수가 없으므로 신규 Sobol·C2를 계산하지 않았다. 기존 C2=질량은 구버전 결과로 보존하며 새 데이터에서 재확인한 것으로 표현하지 않는다.

### push

|변수|기존 S1 [CI]|기존 ST [CI]|신규 S1 [CI]|신규 ST [CI]|
|---|---|---|---|---|
|mass_kg|0.16223 [0.01660, 0.31136]|0.39485 [0.25656, 0.55259]|미산출|미산출|
|keff_N_mm|0.09761 [0.00601, 0.20471]|0.15783 [0.07687, 0.25485]|미산출|미산출|
|mu_table|0.02949 [-0.12959, 0.18251]|0.38804 [0.25531, 0.54163]|미산출|미산출|
|speed_m_s|0.05925 [0.00041, 0.14273]|0.05437 [0.00684, 0.12310]|미산출|미산출|
|height_ratio|0.17827 [-0.02525, 0.38874]|0.53499 [0.37737, 0.70793]|미산출|미산출|
|lateral_offset_ratio|0.21843 [0.09312, 0.35296]|0.32940 [0.21892, 0.46513]|미산출|미산출|

완전한1024개 새 구조화 점수가 없으므로 신규 Sobol·C2를 계산하지 않았다. 기존 C2=질량은 구버전 결과로 보존하며 새 데이터에서 재확인한 것으로 표현하지 않는다.

계획된 설정은 완전 블록128개·20000회 복원추출·seed20261116·percentile95%CI다. 기존 중심화 Saltelli S1/Jansen ST 함수를 재사용하도록 연결했으나, 신규 데이터 미완료로 이번 신규 bootstrap은 실행하지 않았다. 음의S1/1초과ST를 clip하는 처리는 없다. 기존 Lift는 구 힘범위0.3~3N/10% 압축margin 점수, 신규 Lift는0.3~6N/margin0이므로 변경효과와seed차이를 구분한다. 기존 Push는 유효814개+null210개를 파생0으로 처리한 오류 벌점 Sobol이며 실제 유효점수만의 Sobol과 혼동하지 않는다. 기존/신규 데이터는 합치지 않았다. 불완전 블록을 버린 분석도 하지 않았다.

## 7. 이전 대용량 기록 정리

상태=completed. 이전 collection의 Lift/Push trajectory.npz 2048개만 삭제, 논리크기 27.70901 GiB, 실제 할당 27.71282 GiB. free before=127.860 GiB,after=155.572 GiB. 보존한 대응 summary/episode_complete/ledger/receipt 8192개 해시 불변. 삭제목록·기존recorded SHA256·size·mtime는 cleanup_manifest.json에 남겼다.

기존 collection 전체 trajectory는49.61GiB,contacts.jsonl.gz54.48GiB,metrics.csv7.31GiB였다. Insertion trajectory674개(약21.90GiB),상세 contacts/metrics,모든CSV/JSON/summary/receipt/seed/design,기존Sobol/MLP/문서/코드,신규 파일럿/본실험은 보존했다. 삭제 후 이전 Lift/Push의 전체 replay와 trajectory 존재/hash를 요구하는 옛 통합 preflight는 동작하지 않는다. 점수·설계·학습수치데이터는 별도 남아 있으므로 수치 비교/재계산 근거는 보존했다. 옛 episode_complete의 replayable 플래그는 역사적 기록으로 남겨 현재 재생 가능하다고 가장하지 않았다.

## 8. 남은 문제

Push MLP의 행동 순위 문제는 이번 수집으로 해결됐다고 보지 않는다. 재학습·C0/C1/C2 알고리즘 수정은 하지 않았다. 메시 반전은 물리적 성공/정상변형이 아니라 실행 무효이며, 파생0을 쓴 Sobol에는 그 발생패턴도 반영된다. 반복 수치오류/미승인 오류로 중단된 경우 원인 해결을 위한 추가 물리·제어·연구설계 변경은 별도 승인 전에는 하지 않는다. 신규 Lift에는 기존 MLP의 점수 정의·행동 범위가 맞지 않으므로 기존모델을 새버전 모델로 표현하지 않는다. 실제 PiPER/ROS/센서·실물 힘 보정은 수행하지 않았다.
