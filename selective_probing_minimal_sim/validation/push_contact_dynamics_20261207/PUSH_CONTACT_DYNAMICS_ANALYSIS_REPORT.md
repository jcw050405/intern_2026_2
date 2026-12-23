# MuJoCo Push 접촉 동역학 분석

## 1. 결과

**지속적인 하향 접촉 반력은 네 사례의 EE 하강을 설명하지 못했다.** 최초 접촉 순간에는 PiPER에 −0.031~−0.038 N의 수직 반력이 나타났다. 이 힘은 거의 전부 접선 마찰 성분이었다. 이후 EE가 더 내려간 구간에는 반력이 대부분 위를 향했다. 물체 접촉의 joint5 모멘트도 대부분 관측된 하향 회전과 반대 방향이었다. 반면 목표 각도와 실제 각도 차이는 물체에 닿기 전부터 있었고, 속도를 높이면서 joint2, joint4, joint5, joint6 오차와 EE 하강 폭이 함께 커졌다.

네 회차만 동일 조건으로 재실행했다. 이전 실행과 scene XML·설정·보정 파일, 종료 상태, J 및 스텝 수가 각각 일치했다. 0.20 m/s·0.65H는 다시 테이블에 닿았다. 이번 작업은 접촉 계측 및 Viewer 표시를 추가했으며 수평 Push 실행 코드는 보존했다.

## 2. 실험과 시간 정렬

- 기존 [수평 궤적 수정 보고서](../push_trajectory_correction_20261207/PUSH_TRAJECTORY_AND_EE_ORIENTATION_CORRECTION_REPORT.md)의 네 사례를 사용했다. 기존 기록의 Flex 접촉력은 상세 프레임에 맞춰 일부 저장되어 있었으나, 동일한 스텝의 Flex 정점 및 6D 힘·토크나 rigid–rigid 접촉 전체가 들어 있지 않아 네 회차를 각각 한 번 재실행했다.
- MuJoCo 3.13.0, 기존 Discrete integrator, 0.5 ms를 사용했다. 실제 `mj_step` 직후 원래 솔버의 `data.contact`와 `mj_contactForce`를 복사했다. 접촉과 힘은 적분 **시작** 상태에 해당하므로 직전 콜백의 종료 qpos/qvel 및 시각과 연결했다. 네 회차의 모든 분석 프레임에서 해당 qpos를 위치 전파한 결과와 기록한 솔버 Flex 정점이 정확히 일치했다(최대 오차 0 m). qacc·액추에이터·bias·중력 보상 등도 해당 구간의 솔버 배열을 같은 시각에 저장했다. [MuJoCo 3.13 시뮬레이션 API](https://mujoco.readthedocs.io/en/3.13.0/programming/simulation.html)
- 분석 시간은 기존 최초 EE–물체 접촉 이벤트가 **t=0**이다. 네 회차에서 첫 비영 접촉력은 같은 시각에 기록됐다. −0.25 s부터 Push, 후퇴, 해제·관측, 평가 또는 환경 접촉까지 이어 붙였다. 마지막 적분 종료 자세는 기존 Viewer 형식으로 보존했다.
- 종료 · 0.20 m/s, 0.65H. t=+290.5 ms에 `link7_collision_1`과 `research_table`이 (260.181, −1.251, 229.118) mm에서 처음 닿았다. 이 시점의 판정은 마지막 적분의 **종료 위치** 검사다. 충돌 즉시 종료되어 그 위치의 테이블 반력을 계산하는 후속 스텝은 없었다. 해당 접촉의 자세·기하 위치는 있으며, 힘은 **N/A**다.

## 3. 힘·표면·모멘트 계산

### 힘과 접촉 상태

한쪽이 Flex이면 `contact.flex/elem/vert`를 우선 사용하고, rigid 쪽은 `contact.geom`과 body ancestry로 식별했다. 원래 솔버 `efc_address ≥ 0`이며 wrench 크기가 10⁻⁹보다 클 때 힘이 있는 접촉으로 표시했다. 접촉 후보, 솔버에서 0인 접촉, 기하만 있는 복원 접촉은 힘이 있는 원본 접촉과 구분했다.

`contact.frame`은 축을 행으로 저장한다. 첫 행은 side 0에서 side 1을 향하는 법선이다. `F¹ = frameᵀ f_local`, `T¹ = frameᵀ τ_local`, side 0은 반대 부호다. 법선력은 첫 성분에 world 법선을 곱하고, 마찰은 전체 힘에서 법선 성분을 뺐다. 힘과 토크를 별도로 변환했다. `Fz > 0`은 PiPER에 위 방향이다. 원본 적용력과 기존 저장 Flex 부분력의 표시 출처는 패널에서 구분했다. [MuJoCo 3.13 mjContact](https://mujoco.readthedocs.io/en/3.13.0/APIreference/APItypes.html#mjcontact) · [mj_contactForce](https://mujoco.readthedocs.io/en/3.13.0/APIreference/APIfunctions.html#mj-contactforce)

### 국소 표면과 EE

- Flex tetrahedron 하나만 소유하는 삼각형을 경계면으로 만들었다. 접촉 element나 vertex로 후보를 좁히고 접촉점에 가장 가까운 경계 삼각형을 선택했다. 외향 법선은 `normalize((v2−v1)×(v3−v1))`을 반대편 tetrahedron 정점으로 방향 검증한 값이다. 네 회차의 분석 접촉은 모두 기록된 element의 경계면에 대응했다. 정점 ID·좌표, 접촉점–삼각형 간 거리, 외향 법선 및 솔버 법선을 개별 접촉 CSV에 기록했다. 한 스텝의 산술 평균과 법선력 가중 단위벡터, 최대 각편차 및 pitch 범위를 별도로 기록했다.
- 최초 접촉 전은 두 닫힌 원위 패드에서 +X 쪽 면 중심과 가까운 물체 전면 경계면을 **예상** 접촉으로 표시했다. 접촉 약 0.5 ms 전 네 사례의 예상 면 간 3D 각은 1.98~2.05°였다. 예상 물체 법선 pitch는 −0.018~−0.015°이고 그리퍼 면 법선은 물체 법선과 같은 방향으로 정렬한 후 약 −0.52°였다.
- 실제 EE 전방은 link6의 +Z이며, pitch는 `asin(u_EE·n_table)`이다. 그리퍼 접촉면은 실제 충돌 box의 회전으로 계산했다. 국소 좌표에서 접촉점에 가장 가까운 면을 찾고 0.25 mm 안에서 여러 면이 가능한 모서리는 후보 수 및 대표 면을 기록했다. 이 경우 솔버 방향과 가장 잘 맞는 후보를 대표로 선택했으므로 **고유한 면으로 단정할 수 없다**. 거의 모든 관측이 이 기준의 모서리 후보였고, 물체 접촉은 원위 패드에 집중했다. 종료 충돌의 근위 패드와 구분한다.
- 면 비교에서는 양쪽 외향 법선이 같은 반구를 가리키게 정렬했다. 기록한 부호 있는 pitch는 수직 면의 **법선 고도각**이다. 면–면 3D 각, pitch 및 yaw 차이는 별도 열이다. Push 중 스텝별 힘 가중 상대 3D 각의 중앙값은 4.18~8.46°, 최대값은 7.22~37.86°였다. 가중 솔버–메시 각의 중앙값은 약 0.0008~0.0022°였지만 순간적으로 33.38°까지 달랐다. 전체 Flex 강체 맞춤 회전 또는 평균 한 개로 국소 변형을 대체하지 않았다.

### joint5 일반화 토크

각 측정 시각의 `xanchor`·`xaxis`를 사용해 `τ5 = a5·Σ[(p−xanchor)×F + T]`를 계산했다. joint5 상류 링크의 접촉은 이 관절의 일반화 토크에 포함하지 않았다. 물체–EE 모멘트는 같은 상태의 contact point Jacobian에 `JpᵀF + JrᵀT`를 적용한 값과 최대 **1.4×10⁻¹⁷ N·m** 차이였다. 관측된 물체–EE 접촉 차원에서 직접 토크는 0이었다. 수평 및 수직 힘 기여는 cross product를 선형 분해한 것이다.

joint5 증가에 따른 전방 pitch의 편미분 `(a5×u)·n / sqrt(1−(u·n)²)`는 관측 구간에서 음수였다. 따라서 이 자세에서 양의 접촉 모멘트는 단독으로 joint5를 하향시키는 방향이다. 전체 로봇 각가속도는 질량행렬, bias, 다른 관절, 마찰·다른 제약의 영향을 함께 받는다. CSV에는 각속도·각가속도, `qfrc_actuator`, `qfrc_bias`, `qfrc_gravcomp`, `qfrc_passive`, `qfrc_constraint`와 전체 관절 목표·실제가 있다. bias는 중력과 속도 의존 항을 포함하고, 중력 보상 항은 별도 열이다.

## 4. 회차별 결과

하강 폭은 최초 접촉 직전 실측 Z와 Push 중 최저 Z의 차이다. 수직 반력 시간 비율의 분모는 EE–물체 활성 접촉이 있었던 Push 시간이다. Δpitch는 Push 중 최저 실제 EE 전방 각도다.

| 회차 | J | 최대 하강 [mm] | 최저 pitch [°] | 하향 반력 구간 | 평균 Fz [N] | 평균 물체 τ5 [N·m] | 최대 절대 j5 오차 [°] |
|---|---:|---:|---:|---:|---:|---:|---:|
| `grid_v005_h075` | 0.89356 | 5.06 | −2.64 | 6.6% | +0.0513 | −0.0100 | 3.30 |
| `grid_v010_h075` | 0.90667 | 6.43 | −3.49 | 4.4% | +0.0647 | −0.0115 | 4.65 |
| `grid_v020_h075` | 0.09468 | 7.85 | −4.45 | 5.0% | +0.0878 | −0.0133 | 6.46 |
| `grid_v020_h065` | N/A · 환경 접촉 | 6.94 | −3.96 | 6.9% | +0.0889 | −0.0133 | 6.13 |

최초 20 ms까지 네 사례의 EE pitch는 약 +0.52°에서 +0.56°로 오히려 증가했고 Z도 0.02~0.03 mm 올라갔다. 예를 들어 0.20 m/s·0.75H에서 100 ms 시점은 EE가 접촉 직전보다 이미 0.34 mm 낮아졌지만, Fz는 **+0.078 N**, 물체 모멘트는 **−0.016 N·m**였다. 같은 사례의 Push 종료 1 ms 전과 후퇴 20 ms 후에는 pitch가 −4.45°에서 −4.59°로, Z 오차는 −7.55 mm에서 −7.79 mm로 더 나빠졌다. 후자의 순간에는 EE–물체 활성력이 0이었다.

## 5. 가설 판정

| 가설 | 판정 | 관측 근거 |
|---|---|---|
| A. 물체 면 기울기가 아래 방향 지속 반력과 EE 하강을 유발 | **지지되지 않음** | 최초 하향 반력은 관측됐지만 거의 전부 마찰이었다. 예를 들어 0.05 m/s에서 Fz −0.0311 N 중 법선 +0.0002 N, 마찰 −0.0313 N. Push 활성 시간의 93.1~95.6%에서 Fz는 음수가 아니었고, 하강 후에는 위 방향이 주였다. |
| B. 거의 수평인 힘의 레버암이 하향 모멘트를 생성 | **일부 지지됨** | 접촉 20 ms 후 0.20 m/s·0.75H에서 수평 힘만의 τ5 +0.0327 N·m은 하향 방향이었다. 하지만 Push 전체에서 수직 힘의 절대 모멘트 시간 적분이 수평 힘보다 2.3~8.7배 컸고, 평균 순 모멘트는 네 조건 모두 반대 방향이었다. |
| C. 두 표면의 상대 기울기와 모서리가 비대칭 접촉·마찰에 관여 | **일부 지지됨** | 예상 3D 각 약 2°에서 활성 후 중앙값 4.18~8.46°로 변하고, 접촉 패드의 좌우 분포가 달랐다. 활성 구간의 수직 마찰 절대 충격량은 수직 법선 성분보다 25~40배 컸다. 상대각 변화만 따로 조작하지 않아 그 원인이나 하강 기여량은 확정할 수 없다. |
| D. 기존 position actuator의 부하/동역학 추종 한계 | **일부 지지됨** | joint5 오차 약 −2.3~−2.45°가 최초 접촉 전에 이미 있었다. Push 중 속도 상승과 함께 joint2/4/5/6 오차가 커졌으며 0.20 m/s·0.75H에서 최대 4.91/20.82/6.46/24.08°였다. joint5 servo 절대값 최대 약 0.355 N·m는 ±100 N·m 제한과 크게 떨어졌다. 접촉 부하, 마찰 데드밴드, 관절 결합을 독립적으로 분리하지 않았다. |
| E. 접근→Push와 Push→후퇴 속도 전환의 과도 오차 | **일부 지지됨** | 동일 0.75H에서 속도 증가와 함께 하강폭이 커졌다. 0.20 m/s 후퇴 초기에 물체 힘 없이도 하강이 이어졌다. 속도 전환과 초기 접촉이 같은 시점이라 두 효과의 독립적 크기는 판단할 수 없다. |

관측이 우선 가리키는 것은 **속도에 따라 커지는 다관절 추종 오차와 전환 후의 지연**이다. 접촉 초기 순간 모멘트가 하향 방향이었다는 점은 남는다. 향후 사용자 승인 시에는 70 mm와 끝 자세를 유지하면서 접근→Push 및 Push→후퇴에 가속도 제한을 둔 명령을 먼저 짝지어 비교하고, 동일 궤적에서 접촉 유무를 대조해 부하 성분을 분리할 수 있다. 이후에도 오차가 크면 gain 변경 전에 손목 자세와 관절 속도/응답 시간을 함께 진단할 수 있다. 이번에는 제어를 변경하지 않았다.

## 6. Viewer와 기록 형식

`minimal_scene/replay_episode.py`에 `--contacts`를 추가했다. 기존 상세 메시/카메라와 native GPU 재생, 좌상단 J 패널을 사용한다. 접촉 패널은 왼쪽 아래다. 수치 패널과 화살표는 저장 파일을 읽으며 legacy의 기하 재구성은 위치 계산만 하고 캐시한다. 현재 pose 재생에 원래 파일의 qpos·qvel·Flex를 사용한다.

- **구:** EE–물체 노랑, 물체–테이블 하늘색, 로봇–테이블 분홍, 기타 환경 보라, 물체 self-contact 민트. 흐린 구는 힘이 없거나 실제 힘 증거가 없는 기하다. 활성 여부를 판정할 수 없는 복원 기하에서 반력을 만들어 표시하지 않는다.
- **화살표:** 빨강은 PiPER 반력, 파랑은 물체에 작용하는 반대 방향 힘, 초록은 법선 방향, 연두는 법선력, 주황은 마찰력. 테이블 등에서 물체에 작용하는 힘은 연한 청회색이다. 점별 화살표의 시작은 실제 contact position이다. 합력은 접촉군별 힘 크기 가중 접촉 중심에 그린다. 힘 벡터 배율은 **6 mm/N**, 시각 길이 상한은 **120 mm**이고 법선 방향 자체는 **12 mm** 고정이다.
- **조작:** `Space` 일시정지, `[`·`]` 또는 좌우 화살표 프레임 이동, `R` 다시 재생. `C` 벡터·점, `D` 패널, `A` 개별/합력, `G` 후보, `B` 반대 힘. `F` 전체 힘, `N` 법선 방향, `L` 법선력, `T` 마찰력. `1` EE/로봇–물체, `2` 물체–테이블, `3` 로봇–테이블, `4` 기타 환경, `5` 물체 self, `6` 로봇 self/기타. 창을 닫으면 다음 회차로 넘어간다.
- **기존 Lift:** 저장된 Flex 접촉 위치와 힘을 사용했으며 미저장 rigid 힘·직접 토크·국소 면 진단은 N/A다. 기존에는 applied force가 저장 상태보다 0.5 ms 앞서는 형식이어서 힘의 원본 시각을 함께 표시한다. 원본 파일을 편집하거나 Lift를 다시 실행하지 않았다.
- **공통 계측:** [contact_telemetry.py](../../minimal_scene/contact_telemetry.py)가 원본 시뮬레이션의 `mj_step` 이후 6D wrench와 접촉 상태를 읽고 기록한다. 새 실행의 runner에서 초기 state를 `seed`로 전달하면 첫 구간부터 저장할 수 있다. Lift/Insertion 실행 경로에는 이번 변경을 연결하지 않았다. 복원 뷰어는 힘을 얻기 위해 forward dynamics를 다시 풀지 않는다.

GUI 재생 확인에서 접촉 오버레이를 켠 Push와 Lift의 동기화 루프는 각각 **60.53**, **60.55회/s**였고 표시한 Flex 정점 오차는 0 m였다. 이는 화면 swap FPS와 구분되는 루프 계측이다. RTX 2080 Ti의 그래픽 프로세스에서도 Viewer를 확인했다. 기존 Lift는 저장된 접촉이 많아 합력 모드에서 시작한다. [Push GUI 기록](logs/push_verified_viewer.log) · [Lift GUI 기록](logs/lift_verified_viewer.log) · [GPU 프로세스 기록](logs/nvidia_viewer_pmon.log)

## 7. 데이터와 그림

[동일 시간축 Fz·joint5 토크·EE pitch·Z](analysis/12_shared_time_force_moment_pose.png) · [가설 정량 근거 JSON](analysis/hypothesis_evidence.json) · [이벤트 시각 JSON](analysis/events.json)

1. [EE Z 목표·실제·오차](analysis/01_z_tracking.png)
2. [EE pitch 목표·실제](analysis/02_ee_pitch.png)
3. [Flex 표면과 그리퍼 면의 pitch](analysis/03_surface_pitch.png)
4. [상대 pitch·yaw·3D 각과 국소 편차](analysis/04_relative_surface.png)
5. [PiPER 반력 Fx·Fy·Fz](analysis/05_reaction_components.png)
6. [법선·마찰 합력과 Z 성분](analysis/06_normal_and_friction.png)
7. [joint5 접촉 모멘트·servo·bias](analysis/07_joint5_moments.png)
8. [joint5 목표·실제·오차](analysis/08_joint5_angles.png)
9. [접촉점 집합의 중심 변화](analysis/09_contact_position.png)
10. [EE X–Z 궤적과 접촉 반력](analysis/10_xz_and_reaction.png)
11. [접촉 삼각형 국소 3D 형상](analysis/11_local_flex_triangles.png)

| 회차 | 스텝 별 상태 CSV | 개별 활성 EE–물체 접촉 CSV | 전체 원본 솔버 접촉 및 상태 NPZ |
|---|---|---|---|
| `grid_v005_h075` | [steps](analysis/grid_v005_h075_steps.csv) | [points](analysis/grid_v005_h075_contacts.csv) | [raw](episodes/grid_v005_h075/contact_steps.npz) |
| `grid_v010_h075` | [steps](analysis/grid_v010_h075_steps.csv) | [points](analysis/grid_v010_h075_contacts.csv) | [raw](episodes/grid_v010_h075/contact_steps.npz) |
| `grid_v020_h075` | [steps](analysis/grid_v020_h075_steps.csv) | [points](analysis/grid_v020_h075_contacts.csv) | [raw](episodes/grid_v020_h075/contact_steps.npz) |
| `grid_v020_h065` | [steps](analysis/grid_v020_h065_steps.csv) | [points](analysis/grid_v020_h065_contacts.csv) | [raw](episodes/grid_v020_h065/contact_steps.npz) |

[재실행 래퍼](run_measured.py) · [표면·모멘트 분석](analyze.py) · [그래프·요약 생성](plot_results.py) · [Viewer 접촉 오버레이](../../minimal_scene/replay_contacts.py)

## 8. Viewer 실행

`--start-time`은 에피소드 절대 시간이며, 접촉 직전부터 표시한다. 원래 처음부터 재생하려면 해당 옵션을 생략한다.

```bash
cd /home/rllab/selective_probing_minimal_sim
P=validation/push_contact_dynamics_20261207/episodes
L=validation/lift_hurdle_push_20261206T081004Z/lift/episodes/lift/lift_S002_C1

/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py --contacts --start-time 10.30 "$P/grid_v005_h075"
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py --contacts --start-time 10.30 "$P/grid_v010_h075"
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py --contacts --start-time 10.30 "$P/grid_v020_h075"
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py --contacts --start-time 10.08 "$P/grid_v020_h065"
/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py --contacts --start-time 8.10 "$L"
```
