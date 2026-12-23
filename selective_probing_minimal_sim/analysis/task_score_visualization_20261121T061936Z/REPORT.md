# Task 점수 함수와 6차원 입력 시각화

완료: 기존 Saltelli 원본 분석과 PNG 6개 생성. 신규 MuJoCo 실행, 학습, 예측, 점수식·모델·기존 데이터 변경 없음.

## 데이터와 검증

대상은 `data_collection/saltelli_main_20261115T052708Z/`의 frozen design과 완료된 ledger/summary/collection CSV다. 세 자료의 J와 상태를 대응 확인했다. 현재 `minimal_scene/research_spec.py`, `research_tasks.py`, `insertion_geometry.py`는 수집 당시 동결 소스와 SHA256이 같다. 원래 점수 helper만 AST로 분리하여 저장 관측으로 재계산한 유효 점수 2,428건 모두 원본 J와 절대오차 1e-12 이내 일치했다. 시뮬레이터는 import하지 않았다. 읽은 원본/기존 분석 파일 5,507개의 해시·크기·수정시각 보존을 확인했다(`provenance.json`).

A단계 `analysis/a1_a4_20261117T103914Z/`, B단계 `analysis/b1_b5_20261117T112513Z/`, 독립 평가 `validation/ab_independent_20261117T130603Z/`, 후속 분석 `analysis/ab_followup_20261118T062457Z/`는 맥락 확인에만 사용했다. 서로 다른 데이터셋을 합치지 않았다. 후속 분석의 Lift/Push null=0 정책과 구분하여 이번 모든 그래프는 원래 J를 사용한다. null을 0으로 바꾼 그림은 생성하지 않았다.

| Task | 완료 입력 | J=0 | J=1 | 0<J<1 | J=null | 미실행 제외 |
|---|---:|---:|---:|---:|---:|---:|
| Lift | 1024 | 690 | 321 | 13 | 0 | 0 |
| Push | 1024 | 0 | 0 | 814 | 210 | 0 |
| Insertion | 674 | 587 | 0 | 3 | 84 | 350 |

0과 1은 정확한 원본 값으로 분류했다. 근접값을 반올림하지 않았다. Insertion은 중단 시점까지 완료된 일부이며 전체 1024개 결과로 해석할 수 없다.

## 실제 점수식

소스: `minimal_scene/research_spec.py:109–117`. `clip(t)=min(1,max(0,t))`라 쓰고, 최대 압축률 ε에 대해

```
δ = max(0, ε − 0.10)
Q(ε) = min(1, (1 + exp(−0.08/0.03)) /
                  (1 + exp(min(700, (δ−0.08)/0.03))))
```

ε는 실제 그리퍼 닫힘 축에서 물체 전체 폭의 초기 대비 감소율을 episode 동안 관측한 최댓값이다. Q는 ε≤0.10에서 정확히 1인 plateau를 가지며 그 이상에서는 감소한다. exp의 700 제한은 수치 overflow 방지다. 유한 압축률에서 Q 자체가 정확한 0을 만드는 구조는 아니다.

### Lift

`J = clip(R_hold) × Q(ε)`.

R_hold는 실제 높이 50 mm에 처음 도달한 뒤 4초 평가창에서 높이 조건을 만족한 시간 비율이며, 높이에 도달하지 못하면 0이다. 0점 조건은 R_hold=0, 1점은 R_hold≥1 및 Q=1이다. 양의 불완전 유지나 Q<1이면 중간 점수가 가능하다. 적분 누적의 작은 반올림 오차로 R_hold가 1을 약간 넘으면 clip으로 1이 된다.

관측: 유효 1024건 모두 Q=1이었다. 690개 0점 모두 R_hold=0이고 상태는 `completed_physical_failure`다. 기록된 이유는 상승 중 양측 접촉 손실 669개, 목표 파지력 미안정 21개다. 321개는 완전 유지, 중간 13개의 J는 0.926875~0.996250이다. 따라서 유효 점수의 98.73%가 정확한 0/1이다. 이번 분포는 압축 페널티가 아니라 높이 유지 결과의 양극화와 유지 비율 clip에 대응한다. 실패 라벨을 일괄 0으로 치환한 결과는 아니다.

### Push

fallen이면 `J=0`, 아니면

```
J = (1 + exp(−5/2)) / (1 + exp(min(700, (1000e−5)/2)))
```

e는 70 mm 목표 이동에 대한 최종 중심 XY 위치 오차(m)이며, 연속 0.3초 비접촉 확인 뒤 평가한다. fallen은 모든 flex vertex가 테이블 밖이고 중심이 상판 아래인 조건이다. 비낙하·유한 e≥0에서는 J>0, e=0이면 J=1, e>0이면 중간 점수다. sigmoid라서 0/1 근처에 몰릴 수 있지만 정확한 0/1의 이진 점수 함수는 아니다.

관측: 유효 814건 모두 중간 점수(최소 0.0000131, 중앙값 0.863277, 최대 0.998135)이며 fallen 0점은 없었다. J≤0.05는 19개, J≥0.95는 198개다. 원본 null 210개를 분석용 0으로 바꾸면 생기는 0점 질량은 이 실제 유효 점수 분포와 구별해야 한다.

### Insertion

fully_out이면 `J=0`, 아니면 `J=clip(d_eff/0.015) × Q(ε)`.

초기 물체 바닥 양 끝 edge의 고정 vertex ID를 추적하여 각 edge의 가장 얕은 깊이 d_L,d_R를 구하고 d_eff=min(d_L,d_R)를 사용한다. 실제 release 후 0.3초 평가다. fully_out은 fixture cavity와 물체 경계의 분리 조건으로 판정한다. 0점은 fully_out 또는 d_eff≤0, 1점은 fully_out이 아니고 d_eff≥15 mm 및 Q=1이다. 그 사이 깊이나 Q<1은 중간 점수를 만든다. 음수 깊이 clip과 15 mm 이상 포화가 양 끝 집중을 만들 수 있다.

관측: 유효 590건 모두 Q=1. 587개 0점 중 fully_out 74개, fully_out이 아니지만 d_eff≤0인 경우 513개다. 모두 상태 `completed`이며, 정상적으로 평가한 삽입 미달 결과다. 중간 3개는 insertion_0208=0.963304(14.450 mm), insertion_0210=0.463194(6.948 mm), insertion_0211=0.966332(14.495 mm)이다. 1점은 없다. 유효 점수의 99.49%가 0이며, 일반적인 균형 이진 분포가 아니라 거의 전부 실패 쪽에 집중된 분포다.

## null과 실제 0의 구분

| Task | 원래 null 원인 | 개수 |
|---|---|---:|
| Push | numerical_invalid | 88 |
| Push | robot_environment_contact | 89 |
| Push | release_not_observed | 33 |
| Insertion | numerical_invalid | 71 |
| Insertion | release_not_observed | 12 |
| Insertion | early_fixture_contact_transport | 1 |

null은 유효 평가 점수가 없는 기록이다. 안전 중단이나 수치 오류를 곧바로 실제 0점 또는 특정 점수식 분기로 단정하지 않았다. 원래 상태, 실패 이유, 회복 중단 이유, 오류를 파생 CSV에 보존했다. Insertion 미실행 350개는 null 통계에 넣지 않았다.

## 그림과 입력 처리

| Task | Feature 2×3 PNG | PCA PNG | PC1 | PC2 | 합계 |
|---|---|---|---:|---:|---:|
| Lift | [lift_feature_vs_J.png](lift_feature_vs_J.png) | [lift_pca_2d.png](lift_pca_2d.png) | 17.15% | 16.84% | 33.99% |
| Push | [push_feature_vs_J.png](push_feature_vs_J.png) | [push_pca_2d.png](push_pca_2d.png) | 17.12% | 16.68% | 33.80% |
| Insertion | [insertion_feature_vs_J.png](insertion_feature_vs_J.png) | [insertion_pca_2d.png](insertion_pca_2d.png) | 17.95% | 17.44% | 35.39% |

Feature 그림은 각 원래 입력과 J를 그대로 표시한다. null은 점수 좌표를 갖지 않는 별도 아래 띠의 회색 ×다. 모든 축은 승인 범위이며 질량 g, 강성 N/mm, 마찰 무차원이다. Lift 행동은 힘 N·높이 H비·가속도 m/s², Push는 속도 m/s·높이 H비·offset W비, Insertion은 힘 N·높이 H비·tilt deg다. 목표 k_eff 입력이며 별도의 실측 물성으로 해석하지 않는다. 실제 입력 원본 단위와 Saltelli base_index/matrix/swap_index는 `*_raw_inputs_scores.csv`에 남겼다.

PCA는 완료된 입력 전부(유효+null; 1024/1024/674개)의 6변수만 승인 범위 기준 [0,1] 정규화하고 표본 평균을 뺀 뒤 SVD했다. J를 입력에 넣지 않았고 추가 표준편차 스케일링도 하지 않았다. 물성 범위는 10~200 g, 0.3~1.0 N/mm, μ=0.1~1.0이다. 행동 범위는 Lift [0.3,3.0] N/[0.55,1.0] H/[0.05,0.20] m/s², Push [0.01,0.05] m/s/[0.55,0.90] H/[−0.15,0.15] W, Insertion [3,6] N/[0.5,0.9] H/[−15,15] deg다. 범위·성분·설명분산은 `pca_metadata.json`, 좌표는 `*_pca_coordinates.csv`다. 색상은 세 Task 모두 실제 J의 0~1로 통일하고 null은 회색 ×로 구분했다.

## 그림에서 확인되는 특징과 해석 한계

- Lift: 0과 1의 수평 띠가 뚜렷하고 중간 점수도 1 근처다. 큰 질량 쪽에서는 0점이 두드러지며 높은 점수는 상대적으로 작은 질량 쪽에 보인다. 강성·마찰·높이·가속도 축에서는 0과 높은 점수가 같은 입력 범위에 함께 나타난다. PCA에서도 높은 점수가 PC1 음수 쪽에 더 보이지만 0점과 중첩되며 완전 분리되지 않는다.
- Push: 넓은 연속 점수 범위가 보이며 높은 점수 밀도가 크다. offset의 중앙 부근에서는 높은 점수의 위쪽 경계가 보이고 양 끝 쪽에서는 그 경계가 낮아진다. 마찰이 큰 쪽에는 낮은 점수도 더 보인다. 이는 다른 다섯 입력이 함께 변하는 주변 산점도의 관찰이며 단독 인과 효과나 최적 행동의 입증이 아니다. PCA에서는 높은 점수·낮은 점수·null이 중첩된다.
- Insertion: 모든 Feature에서 0점 띠가 지배적이고 양수는 3건뿐이다. 일부 입력을 공유하는 Saltelli 관련 행이 겹쳐 3개가 2개 점처럼 보이는 패널도 있다. 이 소수로 일반적인 성공 영역을 추정할 수 없다. PCA 역시 대부분 0점이며 양수와 null을 명확한 영역으로 분리하지 못한다.

점 겹침 때문에 보이는 점 수가 실제 행 수보다 적을 수 있다. jitter·평활화·회귀곡선·MLP 예측은 사용하지 않았다. PCA는 입력 분산을 보존하는 투영이며 점수와의 관계를 최적화하지 않는다. 두 PC가 담는 분산은 약 34~35%뿐이라 원래 6차원에서 멀리 떨어진 입력도 겹쳐 보일 수 있다. 성분 간 설명분산도 비슷하여 PC 방향 자체를 강한 Task 구조로 해석하지 않는다. 그림은 승인 연구설계의 변경이나 모델 개선 결론을 내리는 근거로 사용하지 않았다.

## 재현과 산출물

`visualize_scores.py`가 원본 대응·점수 재계산·집계·PNG 생성 코드, `test_visualization.py`가 null 분리·PCA 입력/투영·원래 점수 경계 검사다. 실행 로그는 `run.log`, 환경/원본 보존 정보는 `provenance.json`, 요약은 `score_distribution.csv`와 `.json`이다. 그림 라이브러리는 이 디렉터리의 `plot_packages/`에만 설치하여 기존 시뮬레이션 가상환경은 변경하지 않았다. PNG 6개를 육안 확인했다.
