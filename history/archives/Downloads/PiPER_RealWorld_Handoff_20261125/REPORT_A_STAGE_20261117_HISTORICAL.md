> **역사 자료 (2026-11-17)**: 이 보고서는 당시 A/B단계 산출물의 원문 기록이다. 최신 모델은 `analysis/new_mlp_selection_20261124T111340Z/`이고, 최신 C2는 Lift 질량/Push 테이블 마찰이며, 588회 Oracle 독립 평가가 2026-11-25 사용자 보고로 완료됐다. 최신 인계는 `REALWORLD_HANDOFF_20261125.md` 참조. 구 보고서의 원래 결론/수치는 변경하지 않는다.

# Lift / Push A1–A4

Specification: user's A1–A4 request on 2026-11-17. Latest approval permits
Push null→0 in derived data only; no simulator, collector, physical/action/score
code changes or Insertion work. All new files stay in this directory.

Plan (native execution; root is not a Git repository):
1. A1: check all 2,048 Lift/Push design/input/action/summary/receipt/CSV rows;
   retain physical units, original status/score and null conversion mask.
2. A2/A3: implement a NumPy-only mini-batch Adam MLP, first test gradients,
   learning, serialization and whole-block splitting. Fixed outer 26/128 blocks
   are held out; 3-fold CV on the other 102 blocks selects one of 3 small MLPs.
   Choose epoch count from inner CV only. Save a model trained on 102 blocks
   for held-out evaluation and a separate deployment model refit on all blocks.
3. A4: reuse existing direct-score Sobol estimates and bootstrap arrays only
   after checking scores, design identities, estimators, seed, resamples and CI.
   Select mass for both tasks by property ST point estimate, retaining Push's
   close mass/friction uncertainty and the adopted error-penalized definition.
4. Verify source hashes remain unchanged, reload saved models, review new code
   and write observed metrics here. Do not claim independent simulation or
   action-selection performance.

Ruling: keep plan, implementation and results in one directory, with this single
report instead of separate design/plan/ledger documents (user requested minimal
documentation). No Git initialization, worktree or commits in an unrelated repo.

Status: **A1–A4 완료**. 실제 실행·저장 모델 재로딩·최종 검증을 통과했다.

## A1 — 데이터 준비 완료

원본: `data_collection/saltelli_main_20261115T052708Z/`.

| Task | 원래 유효 J | 원래 null | 파생 학습·분석 행 | 파생 J=0 |
|---|---:|---:|---:|---:|
| Lift | 1024 | 0 | 1024 | 690 |
| Push | 814 | 210 | 1024 | 210 |

2,048행 모두 design→input config→action→summary→ledger→receipt→collection
CSV의 입력·점수·상태 대응을 검사했다. 각 완료 marker의 summary SHA256과
trajectory 파일 크기도 확인했다. trajectory 내용 전체를 다시 읽거나 재생하지 않았다.
128개 기저 블록과 A, AB_0…AB_5, B 순서·교환열·ID·seed를 그대로 유지했다.
정규화는 승인 범위를 사용하며, 질량은 입력에서 **kg**로 보존하고 CSV에
별도 `mass_g` 열도 제공한다. 강성 입력은 설계 목표 k_eff이며, 보정된 실제
k_eff는 기록용 별도 열이다. Push의 원래 수치 유효성·평가 완료 여부는
변환 후에도 바꾸지 않았다. 파생 0은 평가 완료된 물리 관측값으로 승격하지 않는다.

각 `*_data.csv`는 원래 점수·상태·failure/error·평가 flags·변환 여부를 포함한다.
`*_data.npz`는 물리 입력·정규화 입력·학습 점수·원래 점수·변환 mask·블록 ID를
포함한다. 이 NPZ의 `original_Y` NaN은 원래 null 표시이며 학습용 Y에는 없다.

## A2 — 연속 점수 MLP 학습 완료

기존 MLP 학습 구현이나 저장 모델은 확인되지 않았다. 설치된 NumPy 2.5.3만
사용했고 패키지를 설치하지 않았다. Python 3.12.3, float64, CPU/BLAS 1 thread.
6→32→32→1(lr .003), 6→64→32→1(lr .003), 6→64→64→1(lr .001)
후보 세 개를 Task별로 비교했다. 은닉층 tanh, 출력 sigmoid이며 목적은
**연속 J 회귀**다. sigmoid를 성공/실패 분류로 사용하지 않았다.

두 Task 모두 **6→64→32→1**, Adam(lr **0.003**, beta1 .9, beta2 .999,
epsilon 1e-8), batch **64**, MSE + 0.5×1e-4×ΣW²를 선택했다.
내부 CV는 최대 2,000 epoch, 10 epoch마다 검증, patience 150이다.
선택 후보의 3개 내부 fold best epoch 중앙값으로 고정 학습 횟수를 정했다:
**Lift 210 epoch, Push 680 epoch**.

Split seed 20261117; CV fit seed는 fold별 20261117/20261217/20261317로
후보 사이에 동일하게 사용했다. 검증 모델 refit seed는 20262117, 전체 데이터
최종 refit seed는 20263117이다. 모든 후보·history는 `*_development.json`,
최종 학습 history는 `*_refit_history.json`에 저장했다.

## A3 — 블록 단위 개발 검증 완료

128블록을 고정 seed로 섞어 **102블록(816행) 개발 / 26블록(208행) 보류**로
분리했다. 개발 102블록 안의 3-fold CV는 매번 68블록(544행) 학습,
34블록(272행) 검증이다. 같은 기저의 관련 8행은 항상 같은 split이다.
후보 및 epoch 선정에는 보류 26블록 점수를 사용하지 않았다.

아래는 **816행 학습 검증 모델**의 보류 208행 성능이다.

| Task | MAE | RMSE | R² | J=0 개수 | J=0 MAE | J=0 RMSE |
|---|---:|---:|---:|---:|---:|---:|
| Lift | 0.032937 | 0.121817 | 0.933042 | 139 | 0.002529 | 0.024939 |
| Push(승인된 null→0 포함) | 0.121021 | 0.182421 | 0.790700 | 55 | 0.126803 | 0.175434 |

학습 데이터 평균만 예측하는 기준 모델의 보류 RMSE는 Lift .470824,
Push .402503이었다. Push 보류 중 **원래 유효 점수 153행만**의
MAE .118943 / RMSE .184868 / R² **.388286**도 별도로 저장했다.
전체 Push R²와 이 부분집합의 R²는 점수 분산과 표본이 다르므로 구분해야 한다.

보류 절대오차 최대값은 Lift .917337, Push .632137이며 절대오차 .5 초과는
각각 3/208, 7/208이다. 평균오차만으로 모든 영역의 정확성을 주장하지 않는다.
`*_heldout_predictions.csv`에는 실제 J·예측·오차·원래 점수·변환 여부가,
`*_inner_predictions.csv`에는 선택 후보의 개발행 OOF 예측이 저장돼 있다.

`*_validation_model.npz`는 816행 학습 모델이며 위 지표의 대상이다.
`*_model.npz`는 설정 확정 후 **1,024행 전체로 다시 학습한 최종 모델**이다.
전체 refit의 학습 오차를 검증 성능으로 보고하지 않았다. 네 저장 모델 모두
재로딩한 예측이 저장 전과 bitwise 동일했다. 모델 NPZ에는 입력 bounds·열 순서·
정규화 공식·활성함수가 포함되고, `*_normalization.json`에 단위도 있다.

## A4 — 직접 Sobol 재사용 확인 및 C2 선정 완료

기존 Lift `analysis/main_review_20261116T044748Z/`와 Push
`analysis/push_null_zero_hypothesis_20261116T050625Z/`의 계산을 재사용했다.
현재 파생 Y와 저장 Y의 전체 일치, S1/ST, seed 20261116의 블록 인덱스,
**20,000개 모든 bootstrap 복제의 지수와 95% CI**를 다시 계산해 기존 배열과
정확히 일치함을 확인했다. S1 Saltelli, ST Jansen, 완전 블록 percentile CI이며
음의 S1 또는 1 초과 구간을 자르지 않았다. 6입력 전체의 S1/ST/CI는
`*_sobol.json`에 저장했다.

| Task | 질량 ST | 강성 ST | 테이블 마찰 ST | C2 |
|---|---:|---:|---:|---|
| Lift | .877629 | .053894 | 2.52595e-9 | 질량 유지 |
| Push(null→0 파생 점수) | .394851 | .157835 | .388044 | 점추정 1위인 질량 선정 |

Push 질량 ST 95% CI는 [.256564,.552587], 마찰은 [.255314,.541634]다.
질량−마찰 ST 차이는 **.006808**, 차이의 95% CI는 **[−.195110,.209930]**다.
물성 top1 bootstrap 빈도는 질량 **52.54%**, 마찰 **47.46%**다.
따라서 Push C2=질량은 **점추정 규칙에 따른 선택**이며 통계적으로 확실한
1위라는 결론이 아니다. 기존 Push 파일의 '가정 분석' 표기는 그대로 보존했고,
이번 산출물에 최신 사용자 승인으로 파생 점수를 채택했음을 명시했다.
원래 유효 814행만으로 일반 Sobol을 계산한 결과와 혼동하지 않는다.

## 검증·보존·남은 문제

- 새 코드 `mlp.py`, `run.py`, `verify.py`, `test_pipeline.py`와 본 보고서,
  JSON/CSV/NPZ/log만 이 디렉터리에 생성했다. 기존 파일 수정·삭제는 없다.
- 새 단위 검사 **5개 통과**: 블록 누출 방지, Push 전용 변환,
  모든 파라미터 중앙차분 기울기, 연속 회귀 학습/저장 재로딩, J0 지표.
  이어 저장 데이터·split·모델·예측·지표를 `verify.py`로 확인했다.
- 사용한 **14,354개 입력 파일의 내용 SHA256·크기·mtime**가 실행 후
  불변이었다. 최종 검증에서 같은 입력 metadata도 재확인했다.
  모든 원본 trajectory 내용을 재해시했다는 뜻은 아니다.
- 독립 읽기 전용 코드 리뷰에서 critical/important 결함은 발견되지 않았다.
  선택적 보완점은 조기종료 체크포인트 복원만을 따로 검사하는 단위 테스트다.
  이번에는 18개 실제 내부 CV fit에서 해당 경로를 실행했고 추가 단위 테스트는
  만들지 않았다.
- 새 MuJoCo episode, collector 재개, 실물 제어, Insertion 작업은 **0회**다.
  기존 물리·점수·행동변수·문서·기존 분석물은 변경하지 않았다.
- 실제 파지력 환산·물리 정확성/수치오류의 실물 의미는 검증되지 않았다.
  Push의 파생 점수는 사용자가 승인한 오류 0점을 포함한 정의다.
- 1개의 보류 분할과 128기저 블록에 제한된 **개발 검증**이다. 서로 다른
  블록도 같은 scrambled Sobol 설계의 일부여서 완전한 iid 독립 표본은 아니다.
  독립 MuJoCo/실물 평가와 ground-truth 기반 행동 선택 검증은 **미실행**이다.

재사용 예시(새 모델은 정규화 입력을 받는다):

```python
from mlp import MLP
import numpy as np
model, bounds, columns = MLP.load('lift_model.npz')
# columns 순서, 질량 kg / 강성 N/mm / 승인 행동 단위 사용
x = np.array([[.08, .5, .5, 2., .7, .1]])
prediction = model.predict((x-bounds[:, 0])/(bounds[:, 1]-bounds[:, 0]))
```

명령·환경·seed는 `run_config.json`, 완료 상태는 `completion.json`,
입력 해시는 `input_provenance.json`, 최종 검사는 `verification.json`에 있다.
`run.py`는 기존 산출물을 덮어쓰지 않고 거부한다. 재현 학습이 필요하면
동일 깊이의 **새 sibling 작업 폴더**에 코드만 복사해 실행한다.
