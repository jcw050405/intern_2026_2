# Lift / Push 최종 시뮬레이션 및 행동 선택 시스템

## 1. 전체 연구 진행 결과

| 태스크·데이터 | Saltelli 행 | 유효 원본 J | 원본 null | 미완료 |
|---|---:|---:|---:|---:|
| Lift 기존 데이터 | 1024 | 1010 | 14 | 0 |
| 신규 Push | 1024 | 225 | 799 | 0 |

신규 Push 수집 시작부터 종료까지 2.30시간. 수치 실패 193회는 tetrahedron inversion이었다. 물리 실패 상태 606회는 로봇–환경 접촉 602회와 해제 미관측 4회였다. Lift 신규 실행 0회이며 기존 대응 평가의 288회와 중단 6회는 보존했다. 기존 무효 원자료를 수정하지 않았으며 미완료는 학습·Sobol에 넣지 않았다.

Push 원본 null 비율은 78.0%다. 신규 Sobol과 MLP는 승인된 실패에 0을 부여한 파생 응답을 사용하므로 실패 위험과 유효 완료 시의 점수 차이를 함께 반영한다.

신규 Push seed 2026112204와 기존 정규화 표본을 사용했다. 1,024개 고유 행의 완료 봉인, 보정 및 실행 설정은 [collection_manifest.json](</home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_final_20261206T111110Z/collection_manifest.json>)에서 추적한다. 실행 결과와 원본 예외는 [results.csv](</home/rllab/selective_probing_minimal_sim/data_collection/push_saltelli_final_20261206T111110Z/results.csv>) 및 [push_scores.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_scores.csv>)에 있다.

| Task | 완료 결과 |
|---|---|
| T1 | 기존 Lift 최종 Model B 재사용 |
| T2 | 신규 Push Saltelli 1,024회 완료 |
| T3 | 기존 Lift·신규 Push 직접 Sobol 및 C2 확보 |
| T4 | Lift·Push 선형 PCA |
| T5 | Push M0/A/B 비교 및 최종 전체 데이터 학습 |
| T6 | 공통 선택기 6가지 오프라인 실행 |
| T7 | MuJoCo가 없는 Ubuntu 이전용 패키지 |
| T8 | 보고서·대표 Viewer 명령·기존 연구 문서 |

## 2. 최종 물성 및 행동 범위

| 변수 | Lift | Push |
|---|---|---|
| 질량 | 0.010–0.200 kg | 0.010–0.200 kg |
| 목표 유효 강성 | 0.30–1.00 N/mm | 0.30–1.00 N/mm |
| 테이블 유효 마찰 | 0.10–1.00 | 0.10–1.00 |
| 행동 1 | 양측 정상력 합 0.30–6.00 N | 명령 속도 0.05–2.00 m/s |
| 행동 2 | 파지 높이 0.55–1.00 H | 접촉 높이 0.55–0.90 H |
| 행동 3 | 상승 가속도 0.05–0.20 m/s² | 측방 Offset −0.15–+0.15 W |

입력은 기존 독립 균등분포다. 기존 Push의 0.01–0.05 m/s에 해당하는 정규화 설계 좌표를 신규 속도에 재매핑했다. 나머지 입력·초기 정렬·제어·물리·점수식은 기존 설정을 유지했다. Push 속도는 목표 EE 위치 명령의 속도다.

## 3. 직접 Sobol

실측 Saltelli J로 6개 변수의 Sᵢ와 STᵢ를 계산했다. 설계는 D=6, N=128, 블록당 A·AB₀…AB₅·B의 8행이다. 승인된 수치·물리 실패의 null→0은 파생 점수에만 적용했다. 95% 구간은 기존 코드의 완전 블록 bootstrap 20,000회다.

### Lift

| 변수 | Sᵢ | 95% 구간 | STᵢ | 95% 구간 |
|---|---:|---|---:|---|
| 질량 | 0.23212 | 0.05911–0.40791 | 0.51240 | 0.36521–0.67279 |
| 유효 강성 | 0.05707 | -0.02830–0.14846 | 0.11920 | 0.04676–0.20577 |
| 테이블 유효 마찰 | 0.00347 | -0.00022–0.00974 | 0.00049 | 0.00000–0.00146 |
| 정상력 합 | 0.27568 | 0.09229–0.46285 | 0.58555 | 0.43255–0.75097 |
| 접촉 높이 | 0.00765 | -0.09834–0.11270 | 0.17686 | 0.09189–0.27483 |
| 상승 가속도 | -0.00718 | -0.02091–0.00034 | 0.00192 | 0.00002–0.00582 |

**Lift C2는 질량.** 세 물성 안에서 ST 점추정 1위를 사용했다. 2위와의 ST 차는 0.39319, 95% 구간은 [0.21404, 0.58049]다. 

### Push

| 변수 | Sᵢ | 95% 구간 | STᵢ | 95% 구간 |
|---|---:|---|---:|---|
| 질량 | 0.07329 | -0.10023–0.31696 | 0.68178 | 0.36948–1.16357 |
| 유효 강성 | -0.01158 | -0.07662–0.04381 | 0.38696 | 0.16556–0.70543 |
| 테이블 유효 마찰 | 0.01733 | -0.08299–0.14581 | 0.39493 | 0.20353–0.67638 |
| Push 명령 속도 | 0.04355 | -0.30370–0.44312 | 0.58554 | 0.35751–0.85060 |
| 접촉 높이 | -0.21203 | -0.47324–0.05641 | 0.73918 | 0.48739–1.08429 |
| 측방 Offset | 0.02926 | -0.04327–0.10048 | 0.42538 | 0.20840–0.73493 |

**Push C2는 질량.** 세 물성 안에서 ST 점추정 1위를 사용했다. 2위와의 ST 차는 0.28685, 95% 구간은 [-0.02944, 0.70176]다. 구간이 0을 포함하므로 1·2위 순위에는 불확실성이 있다.

| Push 입력 | 구 속도 Sᵢ → 신 속도 Sᵢ | 구 속도 STᵢ → 신 속도 STᵢ |
|---|---:|---:|
| 질량 | 0.13733 → 0.07329 | 0.37836 → 0.68178 |
| 유효 강성 | 0.05766 → -0.01158 | 0.18412 → 0.38696 |
| 테이블 유효 마찰 | 0.13378 → 0.01733 | 0.51939 → 0.39493 |
| Push 명령 속도 | 0.12043 → 0.04355 | 0.17287 → 0.58554 |
| 접촉 높이 | 0.22537 → -0.21203 | 0.62086 → 0.73918 |
| 측방 Offset | 0.15395 → 0.02926 | 0.30370 → 0.42538 |

구 속도 조건의 Push C2는 테이블 유효 마찰였다. [sobol_summary.json](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/sobol_summary.json>) · [sobol_indices.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/sobol_indices.csv>) · [push_previous_sobol_comparison.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_previous_sobol_comparison.csv>)

- [lift_sobol_indices.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/lift_sobol_indices.png>)
- [push_sobol_indices.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_sobol_indices.png>)
- [sobol_material_comparison.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/sobol_material_comparison.png>)
- [sobol_push_range_comparison.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/sobol_push_range_comparison.png>)

## 4. 선형 PCA

각 태스크의 입력 6개를 연구 범위로 [0,1]에 정규화한 뒤 평균 중심화해 선형 PCA를 적용했다. J는 입력에서 제외했고 그림에서 유효 양수 점수에 색을 사용했다. 유효 J=0과 원본 null은 다른 기호로 표시했다.

### Lift

PC1·PC2의 누적 설명분산 34.37%, PC1–3 누적 51.12%.

| PC | 설명분산 | 누적 설명분산 |
|---|---:|---:|
| PC1 | 17.38% | 17.38% |
| PC2 | 16.99% | 34.37% |
| PC3 | 16.74% | 51.12% |
| PC4 | 16.59% | 67.70% |
| PC5 | 16.34% | 84.05% |
| PC6 | 15.95% | 100.00% |

| 입력 | PC1 loading | PC2 loading | PC3 loading |
|---|---:|---:|---:|
| 질량 | -0.0052 | 0.6991 | 0.1069 |
| 유효 강성 | -0.0447 | 0.0524 | 0.6961 |
| 테이블 유효 마찰 | 0.0158 | 0.7048 | -0.0490 |
| 정상력 합 | -0.1681 | -0.1035 | 0.6821 |
| 접촉 높이 | -0.6860 | 0.0322 | -0.1891 |
| 상승 가속도 | 0.7063 | -0.0007 | 0.0245 |

PC1부터 PC3까지 절댓값이 가장 큰 loading은 각각 상승 가속도, 테이블 유효 마찰, 유효 강성다. PCA는 입력 설계의 분산 구조를 묘사한다. 점수 민감도와 C2는 Sobol 결과를 따른다.

[lift_pca_2d.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/lift_pca_2d.png>) · [lift_pca_3d.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/lift_pca_3d.png>) · [설명분산·누적 설명분산·PC1–PC3 loading 그림](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/lift_pca_variance_loadings.png>) · [lift_pca_explained_variance.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/lift_pca_explained_variance.csv>) · [lift_pca_loadings.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/lift_pca_loadings.csv>) · [lift_pca_coordinates.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/lift_pca_coordinates.csv>)

### Push

PC1·PC2의 누적 설명분산 33.91%, PC1–3 누적 50.67%.

| PC | 설명분산 | 누적 설명분산 |
|---|---:|---:|
| PC1 | 17.03% | 17.03% |
| PC2 | 16.88% | 33.91% |
| PC3 | 16.76% | 50.67% |
| PC4 | 16.67% | 67.34% |
| PC5 | 16.45% | 83.80% |
| PC6 | 16.20% | 100.00% |

| 입력 | PC1 loading | PC2 loading | PC3 loading |
|---|---:|---:|---:|
| 질량 | -0.5388 | -0.1141 | 0.2851 |
| 유효 강성 | 0.4029 | -0.1631 | 0.4406 |
| 테이블 유효 마찰 | 0.0373 | 0.8051 | 0.0211 |
| Push 명령 속도 | 0.2396 | -0.0668 | 0.7603 |
| 접촉 높이 | 0.5760 | -0.3257 | -0.3808 |
| 측방 Offset | 0.3959 | 0.4491 | 0.0316 |

PC1부터 PC3까지 절댓값이 가장 큰 loading은 각각 접촉 높이, 테이블 유효 마찰, Push 명령 속도다. PCA는 입력 설계의 분산 구조를 묘사한다. 점수 민감도와 C2는 Sobol 결과를 따른다.

[push_pca_2d.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_pca_2d.png>) · [push_pca_3d.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_pca_3d.png>) · [설명분산·누적 설명분산·PC1–PC3 loading 그림](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_pca_variance_loadings.png>) · [push_pca_explained_variance.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_pca_explained_variance.csv>) · [push_pca_loadings.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_pca_loadings.csv>) · [push_pca_coordinates.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/analysis/push_pca_coordinates.csv>)

## 5. 최종 MLP

**Lift 최종 Model B**는 기존 Gate·Quality 6→32→16→1을 재사용했다. 두 네트워크의 은닉 활성화는 tanh, 출력 sigmoid, 전체 1,538개 파라미터다. Gate는 J>0의 이진 BCE, Quality는 양수 J의 Soft-label BCE를 사용했다. LR 0.001, Gate 440 epoch, Quality 620 epoch였다. 전체 학습 R² 0.96028, MAE 0.03377, RMSE 0.09331. [lift_hurdle_final.npz](</home/rllab/selective_probing_minimal_sim/validation/lift_hurdle_push_20261206T081004Z/lift/lift_hurdle_final.npz>)

Push는 기존 M0/A/B 구현과 개발 102블록 816행·보류 26블록 208행 분할을 재사용했다. 기존 고정 초기화 seed 20262124, Adam, 배치 64, 가중치 L2 0.0001, 검증 간격 10, patience 150, 최대 2,000 epoch를 유지했다. LR .001·.003과 3-fold의 총 18개 비교로 각 모델의 설정을 고정했다. 높은 J 기준은 0.90 이상이다.

| 모델 | 보류 R² | MAE | RMSE | 높음 MAE | 보류 Top-1 Regret | 보류 순위 정확도 | 개발 OOF Regret | C0/C1/C2 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| M0 | 0.19449 | 0.08839 | 0.20013 | 0.14942 | 0.01339 | 69.39% | 0.07380 | 825.41 / 5.11 / 55.22 |
| A | 0.33096 | 0.08599 | 0.18239 | 0.01816 | 0.03710 | 75.51% | 0.04243 | 824.58 / 5.43 / 56.06 |
| B | 0.33132 | 0.08513 | 0.18234 | 0.25844 | 0.04056 | 61.22% | 0.05943 | 615.40 / 6.13 / 53.80 |

보류 순위는 동일한 물성을 가진 26개의 블록 내 그룹에서 실제 행동 후보만 비교했다. 모델 선택은 보류 Top-1 Regret 최소를 1차 기준으로 정했고, 동률이면 순위 정확도, RMSE, 계산 시간을 순서대로 고려했다. M0는 세 모델 중 보류 RMSE가 가장 높았고 보류 Top-1 Regret이 가장 낮았다. 개발 교차검증의 평균 Regret은 A가 가장 낮았다.
**Push 최종 M0 MSE**. 아키텍처 `6→64→32→1` × 1, 2,561개 파라미터, LR 0.003, epoch {'score': 120}. 전체 1,024행 재학습 R² 0.40071, MAE 0.09300, RMSE 0.17822였다. 두 최종 모델의 전체 학습 점수는 각각 학습 적합도다. Push 보류 점수는 816행 비교 모델의 결과다.
비교와 최종 학습 총 22.67 s, 최종 refit 0.46 s. [push_final.npz](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_mlp/push_final.npz>) · [comparison_metrics.json](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_mlp/comparison_metrics.json>) · [final_training.json](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_mlp/final_training.json>)

- [01_training_validation_curves.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_mlp/01_training_validation_curves.png>)
- [02_heldout_scatter.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_mlp/02_heldout_scatter.png>)
- [03_heldout_distribution.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_mlp/03_heldout_distribution.png>)
- [04_model_comparison.png](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_mlp/04_model_comparison.png>)

## 6. C0/C1/C2 행동 선택 프로그램

정규화된 행동의 예측 J를 물성 조합별로 계산하고 동일 가중치 평균을 Multi-start Adam으로 최대화한다. 종래와 같이 미측정 물성마다 끝점 포함 10개 등간격 점을 놓고, 시작점 8개, seed 20261124, 학습률 .03, 갱신 50회, [0,1] 투영 및 최고 방문값을 사용한다. Hurdle은 각 물성 조합에서 Gate×Quality를 계산한 뒤 평균한다. C0는 물성 0개 입력·1,000조합, C1은 물성 3개·1조합, C2는 해당 C2 물성 하나·100조합이다. 입력 단위는 kg, N/mm, 무차원이며 학습 범위 밖의 입력을 거부한다.

| 태스크 | 조건 | 모델 | 최적 행동 (정의 순서) | 기대 J | 조합 | ms |
|---|---|---|---|---:|---:|---:|
| lift | C0 | B | 4.5781 N · 0.6238 H ratio · 0.0500 m/s^2 | 0.82907 | 1000 | 705.10 |
| lift | C1 | B | 5.1145 N · 0.9121 H ratio · 0.0500 m/s^2 | 0.98631 | 1 | 6.57 |
| lift | C2 | B | 3.2045 N · 0.7331 H ratio · 0.0500 m/s^2 | 0.97368 | 100 | 78.52 |
| push | C0 | M0 | 0.0500 m/s · 0.9000 H ratio · 0.1500 W ratio | 0.89925 | 1000 | 817.73 |
| push | C1 | M0 | 0.0500 m/s · 0.9000 H ratio · 0.1500 W ratio | 0.94535 | 1 | 5.28 |
| push | C2 | M0 | 0.0500 m/s · 0.9000 H ratio · 0.1500 W ratio | 0.91288 | 100 | 74.53 |

```bash
cd /home/rllab/selective_probing_minimal_sim/deployment/lift_push_selector_final_20261206T111110Z
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B run_selector.py --task lift --condition C0 --estimates '{}' --seed 20261124
python -B run_selector.py --task lift --condition C1 --estimates '{"mass_kg":0.105,"keff_N_mm":0.65,"mu_table":0.55}' --seed 20261124
python -B run_selector.py --task lift --condition C2 --estimates '{"mass_kg":0.105}' --seed 20261124
python -B run_selector.py --task push --condition C0 --estimates '{}' --seed 20261124
python -B run_selector.py --task push --condition C1 --estimates '{"mass_kg":0.105,"keff_N_mm":0.65,"mu_table":0.55}' --seed 20261124
python -B run_selector.py --task push --condition C2 --estimates '{"mass_kg":0.105}' --seed 20261124
```

행동 계산 예시는 고정된 대표 입력을 쓴 오프라인 계산이다. 프로그램이 계산한 기대 J는 시뮬레이터 관측값과 구분한다.

## 7. 복원된 기존 Viewer

- lift J=1 · `lift_S002_C1`, J=1.00000, `completed`.
- lift J=0 · `lift_S032_C1`, J=0.00000, `completed_physical_failure`.
- lift 0<J<1 · `lift_S000_C0`, J=0.89542, `completed`.
- lift J=null · `lift_S036_C0`, J=N/A, `numerical_invalid`.
- push J=1 · 해당 결과가 없다.
- push J=0 · 해당 결과가 없다.
- push 0<J<1 · `push_0003`, J=0.62624, `completed`.
- push J=null · `push_0000`, J=N/A, `physical_stop`.

```bash
cd /home/rllab/selective_probing_minimal_sim
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S002_C1
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S032_C1
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S000_C0
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py validation/ab_independent_20261124T115800Z/episodes/lift/lift_S036_C0
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py data_collection/push_saltelli_final_20261206T111110Z/episodes/push/push_0003
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py data_collection/push_saltelli_final_20261206T111110Z/episodes/push/push_0000
```

## 8. 노트북 이전 패키지

이전용 압축 파일 [lift_push_selector_final_20261206T111110Z.tar.gz](</home/rllab/selective_probing_minimal_sim/deployment/lift_push_selector_final_20261206T111110Z.tar.gz>). 설치·API·6개 실행 예시는 [README.md](</home/rllab/selective_probing_minimal_sim/deployment/lift_push_selector_final_20261206T111110Z/README.md>)에 있다. 압축 파일과 SHA-256 파일을 함께 전달하고, 대상 노트북에서 압축을 풀어 의존성을 설치한다. 데이터·궤적·MuJoCo 및 ROS/CAN 코드는 패키지에 포함하지 않았다. 파일 전송은 하지 않았다.

```text
README.md
SHA256SUMS
_lift_push_core/__init__.py
_lift_push_core/mlp.py
_lift_push_core/selector.py
bundle_info.json
c2_selection.json
models/lift/final_training.json
models/lift/lift_hurdle_final.npz
models/lift/normalization.json
models/push/final_training.json
models/push/normalization.json
models/push/push_final.npz
reference_cases.json
requirements.txt
run_selector.py
selector_api.py
verify_bundle.py
```

## 9. 남은 문제점 및 후속 연구

- 본수집 1,024회 중 Push 단계의 실제 속도 관측은 1,024회에 기록했다. 명령 0.05–0.15 m/s 구간 56회에서 실제 최대 손목 속력 중앙값 0.107 m/s, 최대 위치 추종 오차 중앙값 8.79 mm였다. 명령 1.50–2.00 m/s 구간 256회에서 실제 최대 손목 속력 중앙값 0.673 m/s, 최대 위치 추종 오차 중앙값 59.41 mm였다. [push_score_and_tracking.csv](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_score_and_tracking.csv>) · [push_tracking_summary.json](</home/rllab/selective_probing_minimal_sim/analysis/final_lift_push_20261206T111110Z/push_tracking_summary.json>) 2.00 m/s 명령의 고정 조건 파일럿에서 최대 실제 손목 속력은 약 0.656 m/s였다. 명령 속도와 관측 속도를 구분한다.
- 신규 Push 최종 모델의 오프라인 평가를 완료했다. 최종 모델이 제안한 행동에 대한 추가 MuJoCo 대응 평가와 C0/C1/C2 물리 비교는 이번 범위에 없었다.
- 실물 PiPER에서 측정 물성의 보정·단위, 추정값의 유효 범위, 시뮬레이션의 정상력 및 목표 속도와 실제 명령·동작의 대응, 동작 안전 한계를 확인해야 한다. 이 패키지는 행동변수를 계산한다.
- 반복 검증용 자료, 운영 이전 이전본, 원본 scores·trajectory를 보존했다.
