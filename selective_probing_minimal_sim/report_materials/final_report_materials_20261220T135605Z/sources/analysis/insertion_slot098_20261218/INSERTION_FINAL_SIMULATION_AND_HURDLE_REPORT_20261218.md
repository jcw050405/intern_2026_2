# Insertion 최종 시뮬레이션과 Hurdle MLP

## 실행 조건

45 mm 시편의 벽 안쪽 충돌면 간격을 **0.95W (42.75 mm)에서 0.98W (44.10 mm)**로 변경했다. 같은 Box가 시각 형상과 충돌 형상에 쓰인다. 두 벽을 각각 0.675 mm 대칭 이동했고 벽 두께 5 mm, X 길이 28 mm, cavity 깊이 20 mm, 슬롯 중심과 표면 설정을 유지했다.

| 구분 | 범위 |
|---|---|
| 질량 · 목표 유효강성 · 테이블 마찰 | 0.010–0.200 kg · 0.30–1.00 N/mm · 0.10–1.00. 독립 균등 |
| 양쪽 패드 정상력 합 · 파지 높이 · J6 기울기 | 3.0–6.0 N · 0.50–0.90H · −15°–+15° |
| 고정 설정 | 그리퍼 마찰 0.50 · 45 mm 시편 · 목표 깊이 15 mm · timestep 0.25 ms · MuJoCo 3.13.0 |

J1·J4 명령 0, J2·J3·J5 제한 위치·피치 제어와 J6 기울기를 사용했다. 접근·파지, EE 78 mm 상승, 운반, 기울기, X 정렬, 명목 world −Z 하강의 0.6배(속도 10 mm/s), J6의 0 복귀, 해제 순서다. 연속 물체–로봇 비접촉 0.3초가 확인되면 평가했다.

각 끝 깊이는 슬롯 입구 z에서 초기 world X 바닥 모서리의 고정 정점 중 가장 높은 실제 z를 뺀 값이다. 두 깊이의 최솟값을 15 mm로 나눠 0–1로 제한한 뒤 형상 항을 곱했다. 최대 폭 압축률 ε에 대해 δ=max(0, ε−0.10), Q_shape=min(1,(1+exp(−0.08/0.03))/(1+exp((δ−0.08)/0.03)))이다. 완전히 밖이면 J=0이다. 평가 미완료·수치 무효의 원본 null은 보존했다.

## 파일럿과 정식 수집

| 파일럿 | 실측 gap (mm) | J | 종료 단계 | 저장 프레임 |
|---|---:|---:|---|---:|
| pilot_01 | 44.10000 | 0.00000 | done | 3460 |
| pilot_02 | 44.10000 | 0.00000 | done | 3354 |
| pilot_03 | 44.10000 | 1.00000 | done | 3613 |

입력 순서 mass_kg, keff_N_mm, mu_table, grip_force_N, height_ratio, tilt_deg. Seed 20261105, D=6, N=128, 블록별 A, AB₀…AB₅, B, 2차 지수 제외. 같은 동결 입력 좌표를 사용해 0.98W에서 1,024회 신규 실행했다. 파일럿 3회는 분석 표본에서 제외했다.

**정식 1,024행 종료** · 유효 896 · 원본 null 128 · 0점 868 · 부분 6 · 1점 22. 확인된 수치·물리 실패의 null만 파생 Sobol·학습에서 0으로 사용했다.

- 동일한 보정 소스·MuJoCo 버전·형상·질량·목표 강성을 대조한 기존 가상 강성 보정 보고서 338개를 재사용했다. 모든 에피소드 궤적과 J는 새로 수집했다.
- null 원인 {'tetrahedron_inversion': 111, 'release_not_observed': 16, 'early_fixture_contact_transport': 1}
- null 종료 단계 {'insert': 31, 'lift': 40, 'transport': 18, 'tilt': 13, 'release': 19, 'tilt_return': 7}
- 마지막 코디네이터 시작 2026-12-17T22:06:40+09:00, 종료 2026-12-18T18:18:39+09:00, 경과 20.20시간

## 직접 Sobol 및 C2

| 변수 | S1 | S1 95% CI | ST | ST 95% CI |
|---|---:|---|---:|---|
| mass_kg | -0.01190 | [-0.15352, 0.02681] | 1.05333 | [0.29423, 3.85067] |
| keff_N_mm | -0.01023 | [-0.05849, 0.00218] | 0.21473 | [0.00000, 1.19430] |
| mu_table | -0.01079 | [-0.06539, 0.00068] | 0.21368 | [0.00000, 1.29535] |
| grip_force_N | -0.01570 | [-0.12089, 0.01775] | 0.66327 | [0.02844, 2.59047] |
| height_ratio | -0.00863 | [-0.16478, 0.03349] | 1.32723 | [0.51200, 4.25281] |
| tilt_deg | 0.00972 | [-0.05210, 0.04171] | 0.59274 | [0.00000, 2.00784] |

**C2 물성** mass_kg. 세 물성 ST 점추정으로 선정했다. 물성 1·2위 ST 차이는 0.83859, 95% 구간은 [-0.04165557363804395, 2.9822045637028083]이다.
Saltelli S1, Jansen ST, 전체 평균 중심화, 완전 블록 복원추출 20,000회, Bootstrap seed 20261116.

## Hurdle Model B 및 평가

Gate와 Quality는 각각 6→32→16→1, tanh·tanh·sigmoid, 769 파라미터다. Gate는 모든 개발 행의 1(J>0), Quality는 양수 J의 연속값을 BCE + L2로 학습한다. 예측은 g×q다. 정규화는 승인 범위의 min-max를 사용했다.

Batch 64, Adam, 학습률 후보 0.001/0.003, β1=0.9, β2=0.999, ε=1e−8, L2=0.0001, 최대 2,000 epoch, 10 epoch 검증, patience 150. 블록 분할 seed 20261124, 초기화 20262124, 셔플 20262125.

개발 816행·102블록, 보류 208행·26블록. 개발 3-fold의 양수 학습/검증 표본 수는 [{'train': 20, 'validation': 3}, {'train': 17, 'validation': 6}, {'train': 9, 'validation': 14}]였다.

물성 1·2위의 ST 차이 신뢰구간이 0을 포함해, 점추정 순위의 불확실성이 남는다. 양수 점수가 28/1,024행에 집중돼 있으며 일부 S1 점추정은 음수, ST 점추정은 1을 초과했다. 기존 유한 표본 추정값을 그대로 보고했다.

선택 학습률 0.003. 최종 Gate 1024행·150 epochs, Quality 28행·340 epochs. CV와 재학습 시간 합 5.50초. 전체 학습행 적합도 R²/MAE/RMSE는 0.69576 / 0.01762 / 0.08606.

| Task | 보류 R² | MAE | RMSE | Top-1 Regret | 순위 정확도 | 최종 재학습 (s) | 추론 208행 (ms) | 파라미터 | C2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Lift | 0.90648 | 0.06301 | 0.14278 | 0.00294 | 0.74545 | 2.43126 | 0.212 | 1538 | mass_kg |
| Push | 0.40475 | 0.10171 | 0.18594 | 0.03680 | 0.77686 | 4.10721 | 0.213 | 1538 | mu_table |
| Insertion | 0.85564 | 0.01120 | 0.05820 | 0.00000 | 1.00000 | 0.46523 | 0.213 | 1538 | mass_kg |

보류 예측 지표는 Task별 208행 평가다. 순위는 물성이 동일한 네 행동 후보에서 실제 동률을 제외한 쌍으로 계산했다. 추론 시간은 동일 CPU에서 같은 208개 정규화 입력을 각 최종 모델에 전달해 측정했다.

Insertion 보류 208행은 양수 5행과 파생 0점 203행으로 구성됐다. 순위 정확도 100%는 전체 156쌍 중 실제 비동률 6쌍을 비교한 값이고, 실제 동률은 150쌍이었다. 보류 양수 행만의 MAE는 0.10153, RMSE는 0.13341이다. 배포 모델의 전체 28개 양수 학습 행 MAE는 0.33618, RMSE는 0.42551이었다. 이 표본 분포를 고려해 전체 오차와 Top-1 Regret을 해석한다.

## C0/C1/C2 오프라인 선택

대표 물성은 0.105 kg, 0.65 N/mm, 테이블 마찰 0.55다. 각 물성 조합에서 g×q를 계산한 뒤 평균을 구했다. 정규화 행동에 8 시작점, 50회 Adam ascent, 학습률 0.03, seed 20261124를 적용했다.

| 조건 | 물성 조합 | 정상력 합 (N) | 높이/H | 기울기 (°) | 예측 기대 J | 계산 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| C0 | 1000 | 6.00000 | 0.52242 | -15.00000 | 0.613945 | 498.70 |
| C1 | 1 | 5.49409 | 0.51570 | -15.00000 | 0.949918 | 6.26 |
| C2 | 100 | 5.80700 | 0.51025 | -15.00000 | 0.838585 | 54.18 |

## MuJoCo Viewer

```bash
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python

# J가 1에 가까운 본수집 사례
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0001"

# 0점
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0000"

# 부분 점수
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0413"

# 원본 null
"$PY" -B minimal_scene/replay_episode.py "/home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217/episodes/insertion/insertion_0010"
```

## 야간 재개와 산출물

독립 수집 서비스 insertion-physics-20261217.service. 타이머 insertion-overnight-20261217.timer의 예정 시각은 2026-12-18 04:00 KST였다. 최초 조회에서 300분 잔여 95%. 분석 재개 검사 2026-12-18T04:00:00.307184+09:00, 잔여 100%.
2026-12-18 04:00:00 KST에 타이머가 실행돼 300분 한도 잔여 100%를 확인하고 후속 분석 실행 조건을 저장했다. 기존 Codex 스레드의 활성 작성자 충돌로 비대화형 대화 재개는 실패했다. 독립 수집 프로세스는 계속 실행됐고 18:18:43에 자동 분석을 시작해 18:20:21에 완료 상태를 기록했다. 현재 예약 타이머와 독립 실행·복구 감시 서비스는 종료 상태다.

- 수집 원본 /home/rllab/selective_probing_minimal_sim/data_collection/insertion_saltelli_slot098_20261217
- 파일럿 /home/rllab/selective_probing_minimal_sim/validation/insertion_slot098_pilot_20261217
- 체크포인트·파생 점수·학습 로그·그래프 /home/rllab/selective_probing_minimal_sim/analysis/insertion_slot098_20261218
- 타이머 및 재개 로그 /home/rllab/selective_probing_minimal_sim/overnight/insertion_20261217/logs

## 한계

Gate 출력은 분석용 파생 점수가 양수가 될 가능성이다. 고정 X 모서리 깊이와 형상 항은 평가 시점의 관측이다. 실물 probing과 연속 선택 행동의 별도 물리 검증은 이번 연구 단계 이후에 수행한다.

## 최종 검증 기록

1,024개 고유 종료행, 원본 J와 파생 점수, worker receipt 및 trajectory 경로 전부를 확인했다. 저장 배열에서 직접 ST와 20,000회 bootstrap 구간을 대조했고, 816/208행 블록 분할과 개발 모델의 보류 예측 및 최종 체크포인트 해시를 재확인했다. C0/C1/C2 선택 행동 및 기대 점수는 최종 모델에서 각각 재현됐다. 대표 사례 4건의 재생 파일을 확인했고 그래프 7개를 생성했다. 기존 Lift·Push 이전 패키지의 모든 등록 SHA-256과 기존 0.95W collection의 대기 350행도 확인했다.
