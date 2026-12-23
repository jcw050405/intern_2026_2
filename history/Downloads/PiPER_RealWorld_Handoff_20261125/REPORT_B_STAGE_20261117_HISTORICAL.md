> **역사 자료 (2026-11-17)**: 이 보고서는 당시 A/B단계 산출물의 원문 기록이다. 최신 모델은 `analysis/new_mlp_selection_20261124T111340Z/`이고, 최신 C2는 Lift 질량/Push 테이블 마찰이며, 588회 Oracle 독립 평가가 2026-11-25 사용자 보고로 완료됐다. 최신 인계는 `REALWORLD_HANDOFF_20261125.md` 참조. 구 보고서의 원래 결론/수치는 변경하지 않는다.

# Lift·Push B1–B5

Spec: user's B1–B5 execution request, 2026-11-17. A-stage artifacts are immutable.
Only Lift/Push, fixed MLPs, no new simulation/collector/hardware or Insertion work.

Plan and implementation choices (one report, no separate planning documents):
1. Reuse A-stage MLP loading/forward pass; verify hashes and normalization,
   mark loaded weights read-only. Implement the derivative of its predicted
   score with respect to its six inputs, use only the final three for Adam.
2. C0/C1/C2 strict estimate-key interfaces accept zero/all/one known property;
   no oracle argument. Use endpoint-inclusive 10-point uniform grids, spacing
   (upper-lower)/9; equal discrete average, not continuous integration or
   trapezoidal weights. No earlier endpoint decision/selector was found.
3. Same seeded eight starts and projected Adam ascent, lr .03, exactly 50
   updates/start for every condition. Retain each start's best visited point
   (including step 0) because Adam need not improve monotonically; choose the
   best of those eight. Save initial, final and best values plus all iterates.
4. Tests first: grid/unit/estimate barriers, analytical derivatives versus
   central differences, ascent direction/projection/best-point selection,
   determinism and immutable weights. Then run six actual model examples,
   compare to a small random-action reference using the same property grids,
   and inspect whether exact existing data could supply independent scores.
5. Record observed results, check A artifacts unchanged, independent read-only
   code review. A-stage and simulator modules are never modified. Root is not
   a Git repository, so this new directory is the isolated work area.

Status: **B1–B4 및 B5.1/B5.2 구현·실행·검증 완료**.
**B5.3 평가 가능성 검토 완료, 실제 행동 선택 성능 평가는 보류**.

## 구현·설정

- `selector.py`: A-stage `mlp.py`의 실제 forward/load 코드를 읽기 전용으로
  재사용한다. 모델·코드·정규화·C2 파일을 A manifest SHA256과 대조하고,
  메모리의 가중치도 NumPy read-only로 고정한다. 새 학습 코드는 없다.
- C0는 외부 추정값 0개, C1은 3개, C2는 설정된 물성의 추정값 1개만 받는다.
  추가·누락·NaN/Inf·범위 밖 추정값을 거부한다. 참물성 전달 인자는 없다.
  실제 추정 알고리즘이나 센서는 이번에 구현하지 않았다.
- C0/C2의 미측정 축은 **양 끝점 포함 10점**, 간격은 `(high-low)/9`다.
  질량 .01–.2kg, 강성 .3–1N/mm, μ .1–1을 사용하며 각각 1,000/100개의
  데카르트 곱을 모든 후보 행동에 공통 적용한다. 10점 동일가중 평균은
  연속 균등분포 적분의 이산 근사이며 trapezoidal weights는 사용하지 않는다.
- C1은 추정 물성 조합 하나에서 예측값을 계산한다. C2 기본값은 두 Task 모두
  `mass_kg`, API/CLI의 `c2_property`로 물성 3개 중 하나로 변경할 수 있다.
  다른 물성을 지정하면 A단계의 top1 선정으로 오인하지 않도록 override를 표시한다.
- 두 Task 모두 A의 **전체 1,024행 refit 모델** `*_model.npz`를 사용했다.
  모델 입력 열·bounds·활성함수·정규화 공식·단위를 그대로 확인했다.
  질량 API 단위는 **kg**다. 예시에서 80g은 `.08`로 입력한다.
- 모든 Task/C조건에 **seed 20261117**, 동일한 uniform[0,1] 시작점 8개,
  **Adam ascent lr .03, beta1 .9, beta2 .999, epsilon 1e-8, 50회 업데이트**를
  사용한다. 매 업데이트 직후 clip[0,1]. early stopping이나 조건별 설정 차이는 없다.
- A tanh/sigmoid MLP의 **입력에 대한 해석적 미분**을 계산하고 물성 조합에
  대해 평균한다. 행동의 정규화 좌표 3개만 업데이트하며 가중치는 업데이트하지 않는다.
- 각 시작점의 step 0–50 중 최고점을 보존하고, 그 8개 결과 중 최고점을 선택한다.
  동점이면 시작점 번호가 작은 것, 해당 시작점에서 처음 도달한 step을 택한다.
  따라서 마지막 step만을 선택하는 구현과 다르며 전체 trajectory를 저장했다.

## 여섯 실제 계산 사례

C1 모의 추정값은 **m=80g, k_eff=.6N/mm, μ=.5**이며 C2에는 **m=80g만** 전달했다.
사용자가 제공한 실물 probing 결과가 아니라 검증을 위해 명시적으로 정한 값이다.
C0에는 어떤 추정값도 전달하지 않았다.

Lift 행동 순서: **F[N], h/H, a[m/s²]**.
Push 행동 순서: **v[m/s], h/H, offset/W**.
아래 값은 표시용 반올림이며 정밀값·정규화 행동은 `examples.json`에 보존했다.

| Task·조건 | 입력 추정 정보 | 선택 행동(실제 단위) | 예측 기대 J | 상태 |
|---|---|---|---:|---|
| Lift C0 | 없음 | 3.000000, .550000, .050000 | .695378221 | 계산·검증 통과 |
| Lift C1 | 80g, .6N/mm, μ .5 | 2.910273, .619023, .054315 | .999999942 | 계산·검증 통과 |
| Lift C2 | 80g만 | 2.907521, .619474, .054505 | .999999940 | 계산·검증 통과 |
| Push C0 | 없음 | .027609, .620703, +.030024 | .849181489 | 계산·검증 통과 |
| Push C1 | 80g, .6N/mm, μ .5 | .030434, .879086, +.027674 | .975779449 | 계산·검증 통과 |
| Push C2 | 80g만 | .029073, .651507, +.026859 | .915858108 | 계산·검증 통과 |

위 점수는 서로 다른 조건의 물성 정보로 계산한 MLP 목적함수다.
실제 점수·성공률 또는 C조건 간 실제 조작 성능 비교를 뜻하지 않는다.

## B5 검증 근거

- 새 단위 검사 **7개 통과**: endpoint 격자/엄격한 정보 키,
  물리 단위 정규화·역변환, 두 모델의 6입력 미분 중앙차분,
  물성 평균의 행동 기울기·가중치 불변, Adam 상승 방향/범위/50회/최고점,
  반복 재현성·추가 참물성 거부, C2 설정 변경 시 올바른 메타데이터.
- 여섯 실제 목적함수에서도 중앙차분과 대조했다.
  행동 기울기의 최대 절대오차는 **3.58e-10 미만**이었다.
- C0는 서로 다른 두 외부 참물성 context를 선택기 밖에 두고 같은 무정보
  호출을 반복했으며 결과가 정확히 동일했다. C1 실제 입력 조합은 외부에서
  전달한 세 추정값과 일치하고, C2는 질량만 고정한 100개 조합임을 검사했다.
- 모든 6개 사례의 초기 8개 행동 배열이 정확히 같다. 같은 Task의 C0/C1/C2는
  같은 모델 인스턴스·bounds·설정을 사용했다. 물성 조합 개수만 다르다.
- 모든 51×8 상태가 [0,1]이고 실제 단위도 승인 범위 안에 있다.
  8개 시작점의 최고점들을 별도로 재평가해 반환값이 최고임을 검사했다.
  총 48개 시작점에서 최종 점수가 초기 점수보다 낮아진 경우는 없었다.
  중간 업데이트의 단조 증가는 보장하지 않는다.
- 128개 공통 무작위 행동(seed 20261118)을 같은 목적함수에서 비교했다.
  아래는 **Adam 선택 점수 − 무작위 최고 점수**이며 선택기 결과에
  무작위 탐색 결과를 섞거나 최적화 설정을 재조정하지 않았다.

| 사례 | 점수 차이 |
|---|---:|
| Lift C0 | +.013230381 |
| Lift C1 | −2.06e-8 |
| Lift C2 | −2.27e-8 |
| Push C0 | +.006858730 |
| Push C1 | +.000119702 |
| Push C2 | −.000716254 |

Lift C1/C2의 예측 출력은 1 근처에서 포화되어 차이가 매우 작다.
Push C2의 경우 무작위 후보가 더 높은 MLP 점수를 냈다. 승인된 유한 예산의
Multi-start Adam이 전역 최적점을 보장하지 않음을 보여주는 진단이며 실패를
숨기기 위해 예산·알고리즘을 바꾸지 않았다.

## 보존·검토·실제 평가 한계

- A단계 **36개 파일 전체**의 SHA256·크기·mtime를 전후 비교해 불변이었다.
  메모리 가중치도 정확히 같고 read-only 상태를 유지했다. 기존 물리/점수 코드와
  collection runtime/progress/stop 파일 해시도 동일하다.
- 기존 A자료의 Task별 1,024행과 비교했을 때 여섯 선택 행동 모두 정확히
  일치하는 행동 행이 **0개**였다. 또한 배포 모델은 그 1,024행 전부로 학습했다.
  확인한 자료로 독립적인 실제 선택 행동 점수를 얻을 수 없으므로 **B5.3 실제
  성능 평가는 보류**했다. 가까운 행의 점수나 MLP 점수를 실제 점수로 대입하지 않았다.
- 독립 읽기 전용 리뷰에서 행동 평균·미분·Adam·정보 장벽의 critical/important
  계산 결함은 발견되지 않았다. 설정 변경 시 설명 문자열이 기본 설정에 남는
  문제 2개를 확인하고 회귀 검사로 재현한 뒤 고쳤다. 새 기본 6사례의 계산값은
  바뀌지 않으며 수정 후 7개 검사가 통과했다.
- 신규 MuJoCo, collector 재개, 원본 변경, Insertion 작업, ROS/PiPER 제어는 없다.
- Push C2=질량은 ST 점추정 기준이다. 질량−마찰 차이의 A단계 95% CI
  [−.195110,.209930]은 0을 포함하며 확실한 top1이라고 주장하지 않는다.
  Push 모델의 null 210개→0 파생 점수 정의도 그대로 유지했다.

## 산출물·실행 인터페이스

- `selector.py`: `ActionSelector`, `FrozenModel`, `ExpectedScore`,
  `OptimizerSettings`, `multistart_adam`. 센서/ROS와 독립된 Python API.
- `cli.py`: JSON 외부 추정값을 받는 명령 인터페이스. stdout만 쓰며 파일을 수정하지 않는다.
- `validate.py`, `test_selection.py`: 실제 모델 기반 여섯 사례·수치/기능 검사.
- `examples.json`: 여섯 결과의 알려진 물성·정규화/실제 행동·단위·예측 점수·
  모델 해시·seed·설정·모든 optimizer iterates·무작위 비교·평가 보류 사유.
- `per_start.csv`: 48개 시작점별 초기/최종/최고 점수와 행동.
- `config.json`, `verification.json`, `source_provenance.json`, `run.log`:
  재현 설정·검증 결과·원본 보존 근거·실행 출력.

```bash
OPENBLAS_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B \
  analysis/b1_b5_20261117T112513Z/cli.py \
  --task push --condition C2 --estimates '{"mass_kg":0.08}' --seed 20261117
```

```python
# 이 디렉터리가 Python import path에 있을 때
from selector import ActionSelector
selector = ActionSelector('lift')
result = selector.select('C1', {
    'mass_kg': .08, 'keff_N_mm': .6, 'mu_table': .5,
}, seed=20261117)
# result['action_physical']를 후속 제어 변환 계층에 전달한다.
# 이 함수는 로봇 동작을 명령하지 않는다.
```

학습·새 시뮬레이션 없이 재검증하려면 `test_selection.py`를 unittest로 실행한다.
`validate.py`는 기존 B산출물을 덮어쓰지 않으며 새 sibling 폴더에서만 재생성한다.
실물 연동 전에는 실제 probing 추정값의 정확도·단위/시점, 카메라/로봇 좌표와
형상에 대한 h/H·offset/W 변환, 실제 파지 정상력 합의 N 환산·추종 가능성,
가속도/속도 명령 대응·한계, 실제 점수 측정과 독립 성능 평가가 필요하다.
이러한 실물 대응을 본 MLP 선택기가 검증한 것으로 취급하지 않는다.
