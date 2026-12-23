# Lift·Push 실물 구현용 연구 인계

이 문서는 시뮬레이션에서 학습된 행동 선택기와 실제 시뮬레이션의 궤적·평가 정의를 정리한다. Ubuntu PiPER 노트북에서 패키지가 출력하는 것은 행동 목표와 예측 기대 점수다. 로봇 명령 전송, 센서 입력 수집, 제어, 충돌 처리와 실물 점수 관측은 별도의 구현 및 검증이 필요하다.

## 1. 모델과 입력·출력 범위

Lift와 Push는 공통 Model B(Hurdle)를 사용한다. 각 Task에서 tanh 은닉층과 sigmoid 출력의 6→32→16→1 네트워크 두 개를 독립적으로 학습한다. Gate와 Quality는 각각 769개, 총 1,538개의 파라미터를 갖는다. Gate는 전체 학습 행에서 `1(J > 0)`에 대해 binary BCE + L2로 학습한다. Gate 출력은 분석용 null→0 정책을 반영한 학습 점수가 양수일 가능성이다. 실제 로봇의 물리적 성공 확률은 별도로 검증해야 한다. Quality는 양수 점수 행의 연속 J를 soft-label BCE + L2로 학습한다. 두 출력의 곱으로 J를 예측한다.

Lift는 기존 Saltelli 1,024행의 동결 체크포인트를 재사용하고, Push는 수평 EE 자세에서 70 mm 목표 전진에 8 mm 상향 보정을 적용한 최신 Saltelli 1,024행으로 별도 학습한다. 두 Task의 가중치와 정규화 파일은 각각 관리한다. Insertion에는 Lift·Push 실물 실험 이후 전용 입력·정규화와 독립 데이터로 같은 아키텍처를 적용할 예정이다. Insertion 모델 학습과 C2 선정은 미실행 상태다.

| 입력 물성 키 | Lift·Push 공통 범위 | 단위 및 의미 |
|---|---:|---|
| `mass_kg` | 0.010–0.200 | kg, 물체 총질량 |
| `keff_N_mm` | 0.30–1.00 | N/mm, 가상 압축 보정의 **목표 유효 강성** |
| `mu_table` | 0.10–1.00 | 무차원, 물체–테이블 유효 미끄럼 마찰계수 |

설계와 C0/C2의 미측정 물성에는 독립 균등 범위를 사용했다. 가상 압축 보정에서 얻은 Young 탄성계수와 실현 강성은 보정 기록이며 MLP 입력은 목표 `keff_N_mm`이다. 두 모형은 아래 각 행동과 위 물성을 묶어 총 6개 값을 입력한다. 정규화는 `(value−low)/(high−low)`다.

| Task | 행동 키 | 범위 | 단위 및 적용점 |
|---|---|---:|---|
| Lift | `grip_force_N` | 0.30–6.00 | N, 양쪽 패드 접촉 정상력의 합 |
| Lift | `height_ratio` | 0.55–1.00 | H 비율, 파지 패드 중심의 초기 테이블 기준 높이 |
| Lift | `acceleration_m_s2` | 0.05–0.20 | m/s², world +Z 상승 궤적의 명령 가속도 |
| Push | `speed_m_s` | 0.05–2.00 | m/s, world +X 목표 위치 명령의 속도 |
| Push | `height_ratio` | 0.55–0.90 | H 비율, 접근 시 원위 패드 중심의 테이블 기준 목표 높이 |
| Push | `lateral_offset_ratio` | −0.15–+0.15 | W 비율, world +Y 방향의 부호 있는 로봇 이동량 |

H와 W는 변형 전 물체 높이 및 폭이며 동결 모델의 시편은 45×45×45 mm다. 따라서 ±0.15W는 이 시편에서 ±6.75 mm다. 동결 시뮬레이션에서 물체–그리퍼 미끄럼 마찰계수는 0.50, timestep은 0.5 ms다. 이 0.50은 `mu_table`과 별개인 고정 모델 설정이다.

## 2. Lift 실행과 관측

1. 동결 `home_contact_frames` 배치는 시뮬레이터의 원래 PiPER 여섯 arm joint가 0 rad인 자세, 열린 그리퍼 및 홈 패드 접촉 좌표를 이용해 물체·테이블을 배치한다. 시작 finger joint7은 0.035 m로 전체 벌림은 0.070 m다. 초기 배치 기준 높이는 `0.55H`, 작업 여유 설정은 40 mm, 초기 공통 정착은 0.5 s다. 이 배치에서는 실제 물체 중심과 테이블 평면을 알고 있는 시뮬레이터 상태를 사용한다.
2. 준비 상승 후 그리퍼 원위 패드 중점을 기준으로 초기 물체 중심의 XY와 테이블 상면 기준 `height_ratio·H`를 목표로 둔다. 보존된 홈 회전을 사용한다. 말단 후방 패드가 테이블에 걸리는 경우 기존 planner의 X 방향 여유 보정과 접근 속도 감소 로직을 적용한다. 기본 접근 속도는 0.02 m/s다. 목표 X가 여유 보정으로 바뀌면 0.005 m/s를 사용한다.
3. 양측 접촉 정상력이 생길 때까지 그리퍼 간격을 줄이고, 시뮬레이션 접촉력의 합을 목표 `grip_force_N`에 맞추도록 기존 gap 위치 서보의 명령을 조정한다. 목표 오차 ±5%와 두 손가락의 양의 정상력이 최대 3.0 s 안에 연속 0.1 s 유지되면 안정으로 판단한다. 피드백으로 읽는 정상력 단위는 N이고, 기존 위치 서보에는 half-gap이 전달된다.
4. grasp 기준 자세에서 명령 world X/Y와 회전을 유지하고 +Z를 올린다. `acceleration_m_s2`와 0.02 m/s 속도 상한으로 대칭 삼각형·사다리꼴 속도 프로파일을 만들고, 위치 IK의 이산 waypoint 사이 관절 목표를 보간한다. 50 mm는 손목 이동량이 아니라 시편 바닥의 평가 임계값이다. 궤적 계획의 바닥 목표는 50 mm에 제동거리 `0.02²/(2a)`를 더한다. 필요시 실제 물체 바닥 높이를 따라 위쪽으로만 보정하며, 기존 보정 추가 이동의 한계는 20 mm다. 파지 접촉 손실은 기존 종료·물리 실패 관측 로직으로 처리한다.
5. 첫 도달부터 **4.0 s** 동안 충돌 표면 외곽의 최하단이 테이블 상면에서 50 mm 이상인 시간 `T_good`을 누적한다. 도달이 없는 평가 회차의 유지율은 0이다. 종료 요건을 충족한 물리 실패도 실제 관측값을 기록한다.

```text
R_hold = clip(T_good / 4.0 s, 0, 1)
ε_max = max over measured steps of max(0, (W − W_closing(t)) / W)
δ = max(0, ε_max)
Q_shape = min(1, (1 + exp(−0.08/0.03)) /
                 (1 + exp(min(700, (δ−0.08)/0.03))))
J_Lift = R_hold × Q_shape
```

`W_closing(t)`은 Flex 정점을 실제 그리퍼 닫힘축에 투영한 폭이다. 최종 Lift 점수식의 보정은 10% 여유가 제거된 정의다.

## 3. Push 실행과 관측

1. arm은 동일한 시뮬레이터 0 rad 자세에서 시작하고 finger는 닫힌 상태다. `home_contact_frames`로 닫힌 패드 기준 물체·테이블을 배치한다. 0.55H 배치 기준과 40 mm 작업 여유를 사용하고 초기 0.5 s 정착 후 물체 질량중심을 Push 점수의 기준으로 기록한다.
2. 홈 회전으로 40 mm 높인 뒤, 실제 동결 경로는 link6 로컬 +Z 전방을 world +X에 맞추고 닫힘축을 유지하는 수평 회전을 구성한다. 원위 패드 중심 높이를 `table_top + height_ratio·H`로 맞추고, 시편 길이 45 mm와 여유 5 mm에 따라 +X로 50 mm 준비 이동한다. `lateral_offset_ratio·W`를 world +Y 방향의 로봇 목표에 더한 뒤 0.02 m/s로 +X 접근하며, 최대 접근 거리는 90 mm다. 도구–물체 접촉 확인이 Push 시작 이벤트다.
3. 최초 접촉 시 마지막 링크 목표 `p₀`에서 world X/Z를 다음 수식으로 계산한다. `v_cmd`는 `speed_m_s`, `t`는 Push 시작 후 시간이다. 샘플 계산의 수평 진행은 70 mm에서 clamp되고, 수평 회전은 유지된다. 조기 종료 시 마지막 명령 비율만큼의 높이만 적용된다.

```text
L = 0.070 m, Δz = 0.008 m
s(t) = min(v_cmd × t, L)
p_target(t) = p₀ + [s(t), 0, Δz × s(t) / L]
R_target(t) = R_horizontal
```

4. 8 mm 보정은 접근 종료와 첫 접촉에서 0으로 시작하는 Push **명령 궤적의 위치 변화**다. 그리퍼를 위로 회전시키거나 별도 MLP 입력으로 전달하지 않는다. 후퇴가 필요하면 마지막 명령 높이와 방향을 유지하면서 −X로 0.02 m/s, 최대 40 mm 이동한다. 로봇–물체 연속 비접촉 0.3 s에서 평가하고 재접촉 시 타이머를 초기화한다. Push 구간에서부터 조건을 충족할 수 있다.
5. 정착 후 기준 XY 질량중심에 `[0.070,0] m`를 더한 목표와 해제 관측의 최종 XY 질량중심 사이의 유클리드 오차를 `e_mm`로 사용한다. 시뮬레이터의 낙하는 Flex 정점 전체가 테이블 XY 범위 밖이고 질량중심이 상면 아래일 때다.

```text
e_mm = 1000 × ||c_final,xy − (c_settled,xy + [0.070, 0])||₂
Q_pos = (1 + exp(−5/2)) / (1 + exp(min(700, (e_mm−5)/2)))
fall_multiplier = 0 if fallen else 1
J_Push = fall_multiplier × Q_pos
```

Lift·Push의 평가 미완료나 수치 실패는 원본 `J=null`을 보존했다. 승인된 null에 0을 준 것은 Sobol과 MLP의 파생 입력뿐이다.

## 4. 직접 Sobol과 C2 물성

아래 값은 6입력·128 Saltelli 블록의 실제 시뮬레이션 점수에 대한 직접 지수다. Sᵢ는 first-order, STᵢ는 total-order다. 같은 128개 완전 블록을 20,000회 복원 추출한 95% 백분위 구간을 사용했다. 유한 표본 추정에서 음수 또는 1을 초과하는 구간 값도 원본대로 제시한다.

| Task | 입력 키 | Sᵢ | Sᵢ 95% 구간 | STᵢ | STᵢ 95% 구간 |
|---|---|---:|---|---:|---|
| Lift | `mass_kg` | 0.23212 | [0.05911, 0.40791] | 0.51240 | [0.36521, 0.67279] |
| Lift | `keff_N_mm` | 0.05707 | [-0.02830, 0.14846] | 0.11920 | [0.04676, 0.20577] |
| Lift | `mu_table` | 0.00347 | [-0.00022, 0.00974] | 0.00049 | [0.00000, 0.00146] |
| Lift | `grip_force_N` | 0.27568 | [0.09229, 0.46285] | 0.58555 | [0.43255, 0.75097] |
| Lift | `height_ratio` | 0.00765 | [-0.09834, 0.11270] | 0.17686 | [0.09189, 0.27483] |
| Lift | `acceleration_m_s2` | -0.00718 | [-0.02091, 0.00034] | 0.00192 | [0.00002, 0.00582] |
| Push | `mass_kg` | -0.02496 | [-0.13419, 0.07349] | 0.35320 | [0.19134, 0.57704] |
| Push | `keff_N_mm` | 0.06261 | [-0.03345, 0.17285] | 0.21224 | [0.10091, 0.36879] |
| Push | `mu_table` | 0.01930 | [-0.17784, 0.20505] | 0.82703 | [0.56959, 1.17698] |
| Push | `speed_m_s` | 0.23150 | [0.08106, 0.40740] | 0.45527 | [0.28409, 0.67116] |
| Push | `height_ratio` | -0.00548 | [-0.12243, 0.10587] | 0.42124 | [0.22629, 0.67851] |
| Push | `lateral_offset_ratio` | 0.05516 | [-0.09422, 0.20959] | 0.36965 | [0.23097, 0.54856] |

C2는 행동변수를 제외한 **세 물성의 ST 점추정**으로 선정했다. Lift 1위는 **질량**, Push 1위는 **테이블 마찰계수**다. 1·2위 ST 차이의 95% 구간은 Lift [0.21404, 0.58049], Push [0.17700, 0.81475]다. Push 8 mm 데이터에는 직접 Sobol과 MLP 학습만 수행했다. **최신 8 mm 데이터의 선형 PCA는 수행하지 않았다.** 이전 수집의 PCA 그림은 별도 데이터 버전의 기록이다.

## 5. C0/C1/C2 선택기 인터페이스

| 조건 | Lift 입력 | Push 입력 | 기대값에 쓰는 물성 조합 수 |
|---|---|---|---:|
| C0 | `{}` | `{}` | 1,000 |
| C1 | `mass_kg`, `keff_N_mm`, `mu_table` | `mass_kg`, `keff_N_mm`, `mu_table` | 1 |
| C2 | `mass_kg`만 | `mu_table`만 | 100 |

측정된 키 외 값을 전달하면 오류가 발생한다. 미측정 축은 물성 범위 양 끝을 포함한 10점 등간격으로 구성하고 동일 가중치로 평균한다. Lift와 Push 모두 물성 조합별 `g(x) × q(x)`를 계산해 평균한다. 입력 gradient는 `q(x)∇g(x) + g(x)∇q(x)`이며 같은 격자에서 평균한다. 기존 projected Adam은 seed 20261124, 8개 시작점, 학습률 0.03, 50번 갱신으로 방문한 정규화 행동 중 최고를 반환한다. 정규화 행동은 [0,1]에 투영한다. 선택기가 측정 물성 범위를 벗어난 값을 받으면 오류를 반환한다.

CLI와 Python API는 `action_physical`에 표의 물리 단위 행동, `action_units`에 단위, `predicted_expected_score`에 시뮬레이션 모델 기대값을 반환한다. Push 실행의 고정 8 mm는 세 행동값과 별도로 패키지의 `bundle_info.json`에 기록한다. `reference_results.json`에는 패키지에서 실행한 여섯 기준 조합이 들어 있다. C1 예시는 0.105 kg, 0.65 N/mm, 0.55를 사용하고 C2는 해당 키 하나의 예시만 사용한다.

예를 들어 압축을 푼 디렉터리에서 실행한다. 각 모델은 Task를 지정하면 패키지에 동봉된 버전의 체크포인트와 정규화를 자동으로 읽고 체크섬을 확인한다.

```bash
python3 -B run_selector.py --task lift --condition C2 --estimates '{"mass_kg":0.105}' --json
python3 -B run_selector.py --task push --condition C2 --estimates '{"mu_table":0.55}' --json
```

```python
from selector_api import ActionSelector

selector = ActionSelector("push")
result = selector.select("C2", {"mu_table": 0.55})
physical_targets = result["action_physical"]
```

실물 연동 코드는 센서에서 환산한 조건별 물성만 선택기에 넘기고, 선택기 반환값의 물리 단위·범위·모델 버전을 읽는다. 제어 계층의 좌표 변환, 실제 명령 제한 및 실행 궤적은 별도로 검증한다. 8 mm는 시뮬레이션의 위치 명령 보정이다. 실물 PiPER에 필요한 보정량과 적용 여부는 실물 검증에서 별도로 결정한다.

## 6. 실물 구현 시 확인할 항목

- **좌표계와 초기 배치.** 시뮬레이션 world +Z는 테이블 위쪽, +X는 Push 전방, +Y는 양의 측방 offset이다. 실물의 base·table·wrist·TCP 프레임을 실측한 뒤 서로의 원점, 축 부호, 회전 표현과 기준 자세를 확인한다. 시뮬레이션 link6 원점과 원위 두 패드 중심의 중점 TCP는 서로 다르다. 실물의 TCP 오프셋을 측정하고 보정 프로파일을 어느 프레임에 적용할지 명시한다. S/W 시뮬레이터의 arm zero와 물체·테이블 배치를 하드웨어에서 구현할 수 있는지도 별도로 확인한다.
- **단위와 실행 한계.** API의 kg, N/mm, N, m/s, m/s²과 H/W 무차원 비율을 로봇 인터페이스의 길이·관절 각도·속도·힘 단위와 대조한다. 특히 m↔mm, rad↔deg 및 경로 속도↔관절 속도 의미를 확인한다. 학습 명령에 속하는 2.00 m/s를 실제 도달 속도나 하드웨어에서 검증된 상한으로 해석하지 않는다. 모델은 명령 또는 예측 상태를 제공하며 실행 궤적의 workspace, 명령 전환 지연, 안전 여유와 접촉 탐지를 검증하지 않는다.
- **힘과 물성 관측.** Lift의 힘 명령은 양측 접촉 정상력의 합이다. actuator effort·전류·그리퍼 명령 숫자에서 힘을 추정하려면 별도 보정을 적용한다. 실물 유효 강성의 압축 조건과 테이블 마찰의 표면 조건을 학습 정의에 맞춰 확인한다. 그리퍼 접촉의 기준 0.50과 C2 입력 테이블 마찰을 구분한다.
- **점수 관측.** Lift 물체 최하단의 테이블 기준 높이 및 닫힘 방향 폭, Push의 접촉·해제 시간 및 최종 XY 질량중심 추정에 사용할 센서와 측정 방법을 결정한다. 센서의 프레임, timestamp, 비접촉 판정, 누락 자료 처리와 실물 평가 창을 검증한다. 모델이 계산한 기대 J와 실제 측정한 J는 각각 기록한다.

## 7. 데스크톱 원본 근거

아래 경로는 데스크톱 프로젝트 `/home/rllab/selective_probing_minimal_sim/` 기준이다. 이동 패키지에는 행동 계산에 필요한 파일과 이 문서를 포함한다.

- Lift 수집·실행은 `analysis/lift_push_final_20261122T112342Z/lift_main/{base_config.json,source_frozen/minimal_scene/research_tasks.py,source_frozen/minimal_scene/research_spec.py}`에 있다. 최종 Lift 체크포인트와 정규화는 `validation/lift_hurdle_push_20261206T081004Z/lift/`, 검증된 Lift Sobol 값은 `analysis/final_lift_push_20261206T111110Z/analysis/sobol_summary.json`의 Lift 항목이다.
- 최신 Push 수집 컨트롤과 보정은 `data_collection/push_saltelli_compensation8_20261208/{base_config.json,source_frozen/minimal_scene/research_tasks.py,source_frozen/minimal_scene/push_step_diagnostics.py,source_frozen/minimal_scene/upward_reference.py}`에 있다. 8 mm 데이터의 직접 Sobol, 당시 M0 및 수집 결과 보고서는 `analysis/push_compensation8_20261208/artifacts/`에 있다. 최신 Push Hurdle 체크포인트와 보류 비교는 `analysis/unified_hurdle_20261208/artifacts/`에 있다.
- 이전 Push 선형 PCA는 `analysis/final_lift_push_20261206T111110Z/analysis/push_pca_summary.json`에 있다. 이 PCA의 데이터는 현재 8 mm 체크포인트의 학습 자료와 별도다.
