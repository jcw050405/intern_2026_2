# Lift·Push Oracle C0/C1/C2 독립 MuJoCo 평가

실제 종료 588/588회. 상태: `{'finished': 588}`. 98개 공통 물성×2Task×3조건이며 588개의 독립 물성 표본이 아니다.
84개 신규 무작위 물성과14개 고정 경계 스트레스 물성이다. C1/C2는 참물성을 오차 없는 가상 추정값으로 제공한 Oracle 평가로, 실제 probing·센서 성능이 아니다.

## 실행·파일럿 및 무결성

모델/선택기: `/home/rllab/selective_probing_minimal_sim/analysis/new_mlp_selection_20261124T111340Z`. 시나리오 seed=2026112401, 선택 seed=20261124. 같은 모델·행동 영역·8시작점/50회 Adam lr0.03을 유지했다. C0 물성 없음, C1 3개, Lift C2 질량, Push C2 마찰만 전달했다. Push C2는 ST 점추정 선택이며 확실한 통계적1위가 아니다.
Lift F .3–6N/높이 .55–1H/가속도 .05–.20m/s², 압축 margin0 및 기존 R_hold/Q_shape를 유지했다. Push 기존 범위·물리·점수 유지. MuJoCo core/solver/timestep/접촉/제어/초기 배치 변경 없음.
파일럿: `{'passed': True, 'finished': 18, 'initial_state': {'verified_triples': [{'task': 'lift', 'scenario_id': 'S011'}, {'task': 'lift', 'scenario_id': 'S029'}, {'task': 'lift', 'scenario_id': 'S041'}, {'task': 'push', 'scenario_id': 'S011'}, {'task': 'push', 'scenario_id': 'S029'}, {'task': 'push', 'scenario_id': 'S041'}], 'unverified_triples': []}, 'no_duplicate_rows': True, 'protected_files_unchanged': True, 'phase': 'limited', 'outcome_semantics': 'physical failure and approved numerical invalidity are recorded outcomes, not automatically system defects'}`. 완료된 파일럿은 전체 예산에 포함하며 완료 행은 재실행하지 않는다.
종료 seal 검증 행=588; 초기 상태 일치 triple=196; 초기 상태 미검증 triple=0. 미실행/초기화 전 실패는 비교할 상태가 없으며 일치 확인으로 계산하지 않는다.
기존 평가의 같은 Task·조건에서 원본 null3회 연속이면 신규 배정을 중단하고 이미 실행 중인 행만 배출하는 규칙을 유지했다. 중단 기록: `None`. 세션 오류: `None`. 무결성 오류: `None`.
가상 강성 보정 cache=93개. 이는 별도 Task 점수 표본이 아닌 기존 실행기의 필수 보정 overhead다. 모델/학습/기존 수집·분석 입력 해시는 불변이었다.

## 조건별 실제 점수

평균·표준편차(ddof=1)·0/1/부분 점수 개수는 승인된 오류만0으로 처리한 파생 J 기준이다. 원본 null은 별도 집계했고 미실행은0으로 처리하지 않았다. 유효 J=0과 오류0은 CSV에서 구분한다. 임의 성공 임계값이나 성공률을 만들지 않았다.

|Task/영역|조건|종료/계획|분석 n|평균 J|표준편차|0 / 1 / 부분|원본 null / 대체0|오류율|
|---|---|---:|---:|---:|---:|---|---|---:|
|lift/all|C0|98/98|98|0.796535|0.245942|6/0/92|3/3|0.0306|
|lift/all|C1|98/98|98|0.884081|0.208748|2/14/82|0/0|0.0000|
|lift/all|C2|98/98|98|0.867523|0.211680|2/0/96|0/0|0.0000|
|lift/uniform|C0|84/84|84|0.836894|0.180756|2/0/82|1/1|0.0119|
|lift/uniform|C1|84/84|84|0.906169|0.166446|0/11/73|0/0|0.0000|
|lift/uniform|C2|84/84|84|0.887509|0.174825|0/0/84|0/0|0.0000|
|lift/boundary|C0|14/14|14|0.554384|0.411162|4/0/10|2/2|0.1429|
|lift/boundary|C1|14/14|14|0.751555|0.355239|2/3/9|0/0|0.0000|
|lift/boundary|C2|14/14|14|0.747604|0.348041|2/0/12|0/0|0.0000|
|push/all|C0|98/98|98|0.876247|0.203125|4/0/94|4/4|0.0408|
|push/all|C1|98/98|98|0.883583|0.185836|3/0/95|3/3|0.0306|
|push/all|C2|98/98|98|0.876545|0.201458|4/0/94|4/4|0.0408|
|push/uniform|C0|84/84|84|0.879701|0.193606|3/0/81|3/3|0.0357|
|push/uniform|C1|84/84|84|0.888332|0.172242|2/0/82|2/2|0.0238|
|push/uniform|C2|84/84|84|0.880025|0.191810|3/0/81|3/3|0.0357|
|push/boundary|C0|14/14|14|0.855526|0.260777|1/0/13|1/1|0.0714|
|push/boundary|C1|14/14|14|0.855090|0.259329|1/0/13|1/1|0.0714|
|push/boundary|C2|14/14|14|0.855665|0.259584|1/0/13|1/1|0.0714|

## 원본 null 및 파생 점수

승인된0대체: 양 Task의 Observed tetrahedron inversion numerical_invalid, Push robot_environment_contact/release_not_observed physical_stop. 그 외 미승인 null은 원본 상태를 보존하고 분석값을 비워 중단한다. 메시 반전을 정상적인 물체 변형으로 해석하지 않는다. 오류율 분모는 종료 행 수이며 pending/interrupted와 구분한다. 상세 오류는 CSV/JSON/episode summary·receipt에 보존했다.

- lift/C0: `{"numerical_invalid: FloatingPointError('Observed tetrahedron inversion')": 2, 'numerical_invalid: bilateral_contact_lost_rise': 1}`
- lift/C1: `{}`
- lift/C2: `{}`
- push/C0: `{"numerical_invalid: FloatingPointError('Observed tetrahedron inversion')": 4}`
- push/C1: `{"numerical_invalid: FloatingPointError('Observed tetrahedron inversion')": 3}`
- push/C2: `{"numerical_invalid: FloatingPointError('Observed tetrahedron inversion')": 4}`

## 대응 점수 차이와 불확실성

동일 시나리오의 분석 점수 차이에 대해 시나리오 단위 bootstrap20,000회 percentile95% CI를 계산했다. 무작위/경계는 따로 재표집했다. 전체 평균은84+14 혼합 설계의 평균이며 경계14개의 CI는 고정 스트레스 집합 내부의 기술적 재표집 변동으로, 균등 모집단 일반화 근거가 아니다. 다중 비교 보정이나 비열등성/동등성 주장은 하지 않는다. 중단된 경우 결과는 부분 집합으로 편향될 수 있다.

|Task/영역|대응 차이|쌍 n|평균 차이|95% CI|양/음/0|
|---|---|---:|---:|---|---|
|lift/all|C1-C0|98|0.087546|[0.064077, 0.116132]|91/5/2|
|lift/all|C2-C0|98|0.070988|[0.048188, 0.098828]|95/1/2|
|lift/all|C1-C2|98|0.016559|[0.009863, 0.023471]|76/20/2|
|lift/uniform|C1-C0|84|0.069275|[0.057548, 0.081650]|80/4/0|
|lift/uniform|C2-C0|84|0.050616|[0.041113, 0.060922]|83/1/0|
|lift/uniform|C1-C2|84|0.018660|[0.011593, 0.026180]|67/17/0|
|lift/boundary|C1-C0|14|0.197172|[0.052018, 0.388537]|11/1/2|
|lift/boundary|C2-C0|14|0.193220|[0.046328, 0.387448]|12/0/2|
|lift/boundary|C1-C2|14|0.003952|[-0.013765, 0.020644]|9/3/2|
|push/all|C1-C0|98|0.007336|[0.001395, 0.016967]|43/52/3|
|push/all|C2-C0|98|0.000298|[-0.000628, 0.001439]|20/74/4|
|push/all|C1-C2|98|0.007038|[0.001374, 0.016340]|59/36/3|
|push/uniform|C1-C0|84|0.008631|[0.002004, 0.019675]|35/47/2|
|push/uniform|C2-C0|84|0.000324|[-0.000670, 0.001595]|16/65/3|
|push/uniform|C1-C2|84|0.008307|[0.001903, 0.019259]|52/30/2|
|push/boundary|C1-C0|14|-0.000436|[-0.009244, 0.006204]|8/5/1|
|push/boundary|C2-C0|14|0.000139|[-0.001708, 0.002580]|4/9/1|
|push/boundary|C1-C2|14|-0.000575|[-0.009207, 0.005875]|7/6/1|

## MLP 예측오차

오차는 실제 물성과 선택 행동에서 계산한 MLP 점예측−J다. C0/C2의 주변화 기대 점수는 별도 열 selection_expected_prediction에만 기록하며 특정 시나리오의 점예측과 혼동하지 않는다. 전체6차원 정확도나 최적화의 전역 최적성을 보장하지 않는다.

|Task/조건|부분집합|n|MAE|RMSE|R²|bias|
|---|---|---:|---:|---:|---:|---:|
|lift/C0|전체 파생|98|0.131503|0.185763|0.423624|0.131503|
|lift/C0|원래 유효|95|0.129865|0.185385|0.163646|0.129865|
|lift/C0|오류0|3|0.183388|0.197337|—|0.183388|
|lift/C0|유효 연속|92|0.112914|0.139316|0.014669|0.112914|
|lift/C1|전체 파생|98|0.060359|0.098677|0.774245|0.060337|
|lift/C1|원래 유효|98|0.060359|0.098677|0.774245|0.060337|
|lift/C1|오류0|0|—|—|—|—|
|lift/C1|유효 연속|82|0.067075|0.102864|0.649474|0.067075|
|lift/C2|전체 파생|98|0.070188|0.094696|0.797812|0.070188|
|lift/C2|원래 유효|98|0.070188|0.094696|0.797812|0.070188|
|lift/C2|오류0|0|—|—|—|—|
|lift/C2|유효 연속|96|0.068049|0.092073|0.710364|0.068049|
|push/C0|전체 파생|98|0.061903|0.081821|0.836069|0.043420|
|push/C0|원래 유효|94|0.060001|0.078384|0.278304|0.040731|
|push/C0|오류0|4|0.106602|0.140120|—|0.106602|
|push/C0|유효 연속|94|0.060001|0.078384|0.278304|0.040731|
|push/C1|전체 파생|98|0.063390|0.091972|0.752541|0.061452|
|push/C1|원래 유효|95|0.059468|0.082205|0.312499|0.057469|
|push/C1|오류0|3|0.187578|0.249654|—|0.187578|
|push/C1|유효 연속|95|0.059468|0.082205|0.312499|0.057469|
|push/C2|전체 파생|98|0.061255|0.087709|0.808500|0.058478|
|push/C2|원래 유효|94|0.056978|0.078263|0.214175|0.054083|
|push/C2|오류0|4|0.161780|0.211032|—|0.161780|
|push/C2|유효 연속|94|0.056978|0.078263|0.214175|0.054083|

대표 과대예측(유효 점수와 오류0을 명시적으로 구분):

|Task/표본|점예측|실제/파생 J|원본 null|상태·원인|
|---|---:|---:|---|---|
|lift/lift_S071_C0|0.848354|0.000000|False|completed_physical_failure: grip_force_target_not_settled|
|lift/lift_S035_C0|0.827702|0.000000|False|completed_physical_failure: grip_force_target_not_settled|
|lift/lift_S097_C0|0.713176|0.267755|False|completed_physical_failure: height_tracking_travel_limit|
|push/push_S053_C1|0.419885|0.000000|True|numerical_invalid: FloatingPointError('Observed tetrahedron inversion')|
|push/push_S070_C1|0.902789|0.530098|False|completed: |
|push/push_S053_C2|0.340915|0.000000|True|numerical_invalid: FloatingPointError('Observed tetrahedron inversion')|

## 실물 PiPER 적용 전 남은 사항

- 실제 센서 물성 추정 오차·상관 및 probing 시간은 본 Oracle 평가에 포함되지 않았다.
- 실제 힘 환산·힘 제어 추종·좌표/형상/마찰 보정과 PiPER 실행 가능성은 별도 하드웨어 검증이 필요하다. 이번 작업에서 실물을 제어하지 않았다.
- MLP의 선택 행동 부근 과대예측, 경계 행동 및 실제 조건별 차이는 본 결과의 표본·CI 범위에서만 판단한다. 재학습·최적화 변경·점수 변경은 하지 않았다.
- 안전 중단이 있으면 나머지를 자동 재개하지 않는다. 원본 오류·중단·trajectory·receipt를 보존하며, 연구설계나 안전 기준 변경은 추가 승인 대상이다.

재현: `evaluate.py prepare`, `evaluate.py pilot`, 통과 후 `evaluate.py run`, 마지막 `evaluate.py summarize`. 정상 중단/부분 수집의 명시적 `resume`은 완료 receipt를 재사용하되 안전 STOP·미해결 interrupted 행·실패한 파일럿은 우회하지 않는다. `all`은 이 승인된 순서를 수행한다. 실행 환경은 기존 Python venv, -B, BLAS/OMP1thread,6worker다.
파일: design/samples.jsonl 입력·행동 동결, selection_records.jsonl 선택 trace, evaluation_results.csv/json 원본·파생 결과, paired_differences.csv 대응값, summary.json 전체 통계, pilot_verification.json 파일럿, protected_inputs.json 보호 해시, source_frozen/evaluation_source_frozen 동결 소스.

## 원본 유효 평균과 파생 평균의 구분 및 최종 확인

아래 유효 평균은 null을 제외한 참고값이다. 조건마다 유효 표본 집합이 달라질 수 있으므로 대응 성능의 주 비교는98개 전체 시나리오의 승인 오류0 파생 점수로 수행했다.

|Task/조건|원본 유효 n|원본 유효 J 평균|파생 n|파생 J 평균|null|
|---|---:|---:|---:|---:|---:|
|lift/C0|95|0.821689|98|0.796535|3|
|lift/C1|98|0.884081|98|0.884081|0|
|lift/C2|98|0.867523|98|0.867523|0|
|push/C0|94|0.913534|98|0.876247|4|
|push/C1|95|0.911486|98|0.883583|3|
|push/C2|94|0.913845|98|0.876545|4|

원본 null14개는 모두 Observed tetrahedron inversion이다(Lift3·Push11). 앞선 오류 요약의 `numerical_invalid: bilateral_contact_lost_rise` 1건도 실제 null 원인은 메시 반전이며, bilateral_contact_lost_rise는 함께 남은 물리 실패 문맥이다. CSV의 error와 failure_reason을 각각 보존했다.

|Task/조건|둘 다 원래 유효인 쌍 n|그 쌍의 평균 차이|유효/null이 다른 쌍 n|그 쌍의 전체98평균 기여|
|---|---:|---:|---:|---:|
|lift_C1-C0|95|+0.087971|3|+0.002268|
|lift_C2-C0|95|+0.072657|3|+0.000555|
|lift_C1-C2|98|+0.016559|0|+0.000000|
|push_C1-C0|94|+0.003432|1|+0.004044|
|push_C2-C0|94|+0.000310|0|+0.000000|
|push_C1-C2|94|+0.003121|1|+0.004044|

결과 해석: Lift의 전체98개와 무작위84개에서 C1−C0, C2−C0의 관측 평균 차이 및 bootstrap95% CI는 양수다. C1−C2도 두 집계에서 양수 CI이나 경계14개에서는 CI가0을 포함한다. Push C1−C0는 작지만 전체/무작위에서 양수 CI이고, C2−C0는0을 포함하므로 우위나 동등성을 확정하지 않는다. 경계14개 Push 비교는 모두 CI가0을 포함한다. 이는 현재 모델·Task 점수·Oracle 조건에서의 결과이며 실물 효과 또는 모든 모델/물성 분포로 일반화하지 않는다.
무작위 시나리오당 조건별1회 실행이다. CI는 물성 시나리오 간 변동을 나타내며, 같은 물성에서의 반복 실행 변동이나 센서 추정 오차를 측정하지 않는다. k_eff Oracle 입력은 기존 모델의 설계 목표 좌표이며 별도의 실물 강성 측정을 뜻하지 않는다.
최종 추가 확인: 파일럿18회의 ledger/receipt/summary/completion marker72개 해시 불변, 보호 대상127개 파일 불변, guard588개 고유 행 기록, 평균·표준편차·대응 평균 독립 재계산 일치. 원래 유효 J는 전부 유지했고 추가 시뮬레이션0회다. `raw_and_derived_means.json`, `postrun_verification.json` 참조.

### Task 전체의 점예측 오차 요약

|Task|평가 목표|n|MAE|RMSE|R²|bias|
|---|---|---:|---:|---:|---:|---:|
|lift|승인 오류0 포함 파생|294|0.087350|0.133182|0.649178|+0.087342|
|lift|원래 유효 J만|291|0.086360|0.132358|0.597884|+0.086352|
|push|승인 오류0 포함 파생|294|0.062183|0.087267|0.801728|+0.054450|
|push|원래 유효 J만|283|0.058818|0.079648|0.272292|+0.050785|

특히 Push의 전체 파생 R²≈0.802와 원래 유효 점수만의 R²≈0.272를 구분해야 한다. 오류0과 유효 점수 사이의 구분을 잘하더라도 유효 연속 점수 예측이 충분하다는 뜻은 아니다. Lift·Push 모두 이 선택 행동 집합에서 평균 과대예측이 남았다.
Push C1−C0의 전체 차이 +0.007336 중 +0.004044는 한 시나리오에서 C0의 메시 반전(null→0)과 C1의 유효 J≈0.396이 갈린 데서 왔고, +0.003292는 둘 다 유효한94개 쌍의 기여다. 따라서 이를 넓은 영역에서 큰 성능 개선이 재현된 것으로 확대 해석하지 않는다.
