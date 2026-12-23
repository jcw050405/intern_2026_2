# MuJoCo 최소 장면 — 개발 단계 1

대상: Ubuntu 데스크톱, Python 3.12, MuJoCo 3.13.0 (CPU 엔진)

이 패키지는 약 30 mm 변형 블록, 평면 책상, 두 손가락을 가진 단순 그리퍼의 **첫 장면**입니다. `smoke.py`는 장면을 읽고 0.5초 동안 책상 접촉을 확인합니다. 블록은 책상에서 약 0.5 mm 위, 그리퍼 중앙에서 시작합니다. 개발용 압축과 해제의 정성적 반응은 사용자 데스크톱에서 확인했습니다. 실제 시료의 힘·복원·미끄러짐에 대한 물리 적합성은 아직 검증하지 않았습니다.

## 실행

1. ZIP을 `~/selective_probing_sim`에 압축 해제합니다. 압축 해제 후 `~/selective_probing_sim/minimal_scene` 폴더가 생깁니다.
2. 데스크톱 터미널에서 다음 명령을 실행합니다.

```bash
cd "$HOME/selective_probing_sim/minimal_scene"
../.venv/bin/python smoke.py
```

정상 실행 시 `MuJoCo: 3.13.0`, `flex count: 1`, `simulated seconds: 0.500`, `contacts at end: ...`가 표시됩니다. 오류가 나면 전체 오류 메시지를 보내주세요. 모델을 눈으로 확인하려면 다음 명령으로 뷰어를 열 수 있습니다(종료: 창 닫기).

```bash
cd "$HOME/selective_probing_sim/minimal_scene"
../.venv/bin/python -m mujoco.viewer --mjcf=model/scene.xml
```

## 다음 개발 검사: 압축·해제

```bash
cd "$HOME/selective_probing_sim/minimal_scene"
../.venv/bin/python compression_probe.py
```

닫기, 유지, 열기 후 복원 구간의 물체 폭·높이, 명령/실제 손가락 간격, 구동기 출력, 접촉 수와 최솟값을 `results/development_compression.csv`에 기록합니다. 구동기 출력은 **실제 시료 접촉 정상력으로 보정된 측정값이 아닙니다**. 이번 동작 속도와 대기시간은 개발용이며 A6의 실제 E probing 승인 동작을 구현한 것으로 취급하지 않습니다. 수치가 정상적으로 출력되어도 실제 힘–변위 및 느린 복원 적합 여부는 별도 검증이 필요합니다.

### 동작을 화면으로 보기

압축 실험의 동일한 코드를 `--view`로 실행하면 MuJoCo 창이 열리고, 동작을 실제 시간의 1/4 속도로 보여 줍니다. 녹색 접촉점을 표시합니다. 실험이 끝나면 창은 열린 상태로 남으며, 창을 닫으면 터미널 명령도 종료됩니다. GUI가 있어야 하며 ROS/GPU 가속은 필요하지 않습니다.

```bash
cd "$HOME/selective_probing_sim/minimal_scene"
../.venv/bin/python compression_probe.py --view
```

현재 사용자 PC는 압축 해제 위치가 `~/selective_probing_minimal_sim/minimal_scene`, 가상환경 위치가 `~/selective_probing_sim/.venv`로 나뉘어 있습니다. 이 상태에서는 다음 명령을 사용합니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" "$HOME/selective_probing_minimal_sim/minimal_scene/compression_probe.py" --view
```

화면상의 눌림만으로 물성이 타당하다고 판단할 수 없습니다. 같은 실행에서 생성된 CSV의 관통 거리와 힘·복원 기록을 함께 검토합니다.

### 개발용 E/c 변화 검사

`compression_probe.py`는 `config/development.json`의 기본 E·감쇠를 사용하며, CLI로 한 번의 실행에 한해 변경할 수 있습니다. 실제 연구 범위에서 E = 10,000 Pa 및 200,000 Pa를 각각 소수의 개발 실행으로 비교하는 예:

```bash
"$HOME/selective_probing_sim/.venv/bin/python" "$HOME/selective_probing_minimal_sim/minimal_scene/compression_probe.py" --young-pa 10000
"$HOME/selective_probing_sim/.venv/bin/python" "$HOME/selective_probing_minimal_sim/minimal_scene/compression_probe.py" --young-pa 200000
```

`--damping-s 0.1`도 지정할 수 있습니다. E는 Pa이고 MuJoCo `flexcomp/elasticity young`에 대응합니다. 이 모델의 감쇠는 `flexcomp/elasticity damping`의 Rayleigh 계수이며 단위는 초입니다. 사용자의 연구에서 정의할 실제 시료의 느린 복원 파라미터 `c`와 같다고 아직 확정할 수 없으므로 별도로 보정해야 합니다. 매 실행에서 적용된 E/c를 CSV에 기록하고, 값이 변경되면 `results/development_compression_E..._c....csv`로 저장합니다. 기본 실행은 기존 파일명 `development_compression.csv`를 유지합니다.

### CSV 데이터 읽기

`results/development_compression_E50000_c0.001.csv`처럼 실행 조건이 파일명에 기록됩니다. 터미널에서 특정 파일의 처음 몇 행은 `head -n 6 파일경로`로 볼 수 있습니다. Python으로 `phase`별 대표 값을 읽을 때는 다음과 같이 실행합니다. 단위 변환은 m → mm입니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" - <<'PY'
import csv
from pathlib import Path
root = Path.home() / "selective_probing_minimal_sim/minimal_scene/results"
for damping in (0.001, 0.1):
    path = root / f"development_compression_E50000_c{damping:g}.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    for phase in ("settle", "hold", "open", "recovery"):
        row = next(row for row in reversed(rows) if row["phase"] == phase)
        print(path.name, phase, "t(s)", row["time_s"],
              "width(mm)", round(float(row["block_width_m"]) * 1000, 3),
              "gap(mm)", round(float(row["actual_gap_m"]) * 1000, 3))
PY
```

`time_s`는 전체 실행 시작부터 지난 시뮬레이션 시간입니다. `command_gap_m`는 제어 명령, `actual_gap_m`는 실제 손가락 안쪽 간격, `block_width_m`는 변형 격자 x방향 폭입니다. `left_actuator_force_N`는 위치 구동기 출력이며 시료 접촉력 측정값은 아닙니다. `min_contact_dist_m`의 음수는 기록된 접촉 중 가장 큰 관통을 뜻하며 접촉쌍은 아직 구분하지 않습니다. `open`은 손가락이 움직이는 동안, `recovery`는 손가락 열기가 끝난 다음입니다.

### 다음 개발 검사: 두 접촉면의 마찰 입력

`friction_contact_probe.py`는 블록–손가락 접촉에 `mu_grip`, 블록–책상 접촉에 `mu_table`을 각각 적용하고 실제 생성된 접촉의 접선 미끄럼 마찰 계수를 JSON에 기록합니다. 두 실행에서 설정을 서로 바꾸면 입력이 독립적으로 적용되는지 확인할 수 있습니다. 이 값은 무차원이며 물체의 실제 미끄럼 임계값이나 Push/Drag 결과는 아직 검증하지 않습니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" "$HOME/selective_probing_minimal_sim/minimal_scene/friction_contact_probe.py" --mu-grip 0.2 --mu-table 0.8
"$HOME/selective_probing_sim/.venv/bin/python" "$HOME/selective_probing_minimal_sim/minimal_scene/friction_contact_probe.py" --mu-grip 0.8 --mu-table 0.2
```

예상 출력의 `configured / effective`는 각 면에서 `0.8 / [0.8]`, `0.2 / [0.2]`처럼 일치해야 합니다. JSON은 같은 폴더의 `results/development_friction_grip..._table....json`에 저장됩니다. MuJoCo 접촉의 마찰값은 충돌하는 두 요소의 설정과 `priority` 규칙으로 정해지므로 이 검사에서는 책상과 손가락의 우선순위를 유연체보다 높입니다.

### 다음 개발 검사: 고정된 책상 위에서 밀기

`table_slide_probe.py`는 상대편 손가락을 이 검사에만 제거하고 왼쪽 손가락 하나를 같은 경로로 움직입니다. 책상은 고정하며 `mu_pad=0.5`를 유지하고 `mu_table`만 0.2와 0.8로 비교합니다. 블록 중심 위치, 손가락 명령·실제 이동, 구동기 출력과 접촉 수를 CSV에 기록합니다. 이 검사에서 설정한 30 mm 손가락 명령과 시간은 **개발용 임시값**이며 승인된 Push 행동·점수식·실험 결과가 아닙니다. 높은 마찰에서 반드시 특정 크기의 힘 차이가 나야 한다고 가정하지 않고 사용자 실행 결과를 확인합니다.

사용자 PC의 첫 실행에서는 블록이 두 조건 모두 약 24 mm 이동하고, 밀기 중 평균 절대 서보 출력은 책상 마찰 0.2에서 0.0638 N, 0.8에서 0.0888 N이었습니다. 이는 정성적 확인이며 서보 출력이 물체–책상 마찰력이라는 뜻은 아닙니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" "$HOME/selective_probing_minimal_sim/minimal_scene/table_slide_probe.py" --mu-table 0.2 --mu-pad 0.5
"$HOME/selective_probing_sim/.venv/bin/python" "$HOME/selective_probing_minimal_sim/minimal_scene/table_slide_probe.py" --mu-table 0.8 --mu-pad 0.5
```

출력의 `block center x`는 블록이 옆으로 이동했는지 보여 줍니다. `last push command / actual travel`의 차이가 크면 해당 비교를 마찰 효과라고 바로 해석할 수 없습니다. `mean abs servo output`은 위치 구동기가 낸 출력의 평균이며 블록 접촉의 수평 힘을 직접 측정한 값은 아닙니다. CSV는 `results/development_slide_table..._pad....csv`에 저장됩니다.

## 개발용 임시값

`config/development.json`에 표기했습니다. `E=50,000 Pa`, flex Rayleigh 감쇠 `0.01 s`, Poisson 비 `0.2`, 질량 `0.03 kg`, 30 mm 큐브, 메시 4×4×4, 시간 간격 `0.001 s`는 실제 시료 측정값이 아닙니다. 기본 XML과 압축 검사에는 단일 접촉 마찰값 `0.5`가 들어 있습니다. 두 면의 독립적인 `mu_grip` 및 `mu_table` 입력은 `friction_contact_probe.py`에서 적용·검사했으며, `table_slide_probe.py`에서 책상 마찰을 바꿔 실제 밀기 반응을 기록합니다. 밀기 결과의 타당성은 아직 검토 중입니다.

초기 블록 중심 `[0, 0, 0.0155] m`는 격자를 바르게 배치하기 위한 개발용 값입니다. `compression_probe.py`는 설정 파일의 E와 flex 감쇠를 읽어 모델에 적용합니다. `smoke.py`는 기본 XML을 사용합니다. 초기 위치·질량·마찰은 아직 설정 파일에서 모델로 자동 연결되지 않았습니다.

## 현재 단순화

- 손가락은 PiPER 형상이 아닌 평평한 상자입니다. 미끄럼 조인트와 위치 구동기를 사용해 닫고 엽니다.
- `flexcomp`의 3차원 탄성을 사용하며, 이 설정이 실제 실리콘·폼의 압축 및 느린 복원을 재현하는지는 미검증입니다.
- 이번 기록은 MuJoCo 내부 참상태입니다. 실제 D435i 영상이나 힘 센서 관측으로 취급하지 않습니다.
- 외부 ROS, GPU, 로봇 연결이 필요하지 않습니다.

## PiPER 모델 후보 확인

별도 디렉터리에 받은 Google DeepMind MuJoCo Menagerie `agilex_piper` 장면은 사용자 데스크톱 MuJoCo 3.13.0에서 컴파일 성공했습니다(커밋 `4d038b3feae26ec82b46a4d586379114012a8ac7`). 팔 관절 6개와 추가 관절 2개, 팔 구동기 6개와 `gripper` 구동기 1개가 보고됐습니다. 다음 명령은 **로봇만** 화면에 보여 주며 실제 PiPER를 움직이지 않습니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" -m mujoco.viewer \
  --mjcf="$HOME/selective_probing_minimal_sim/robot_models/mujoco_menagerie/agilex_piper/scene.xml"
```

모델 라이선스와 출처는 Menagerie의 해당 디렉터리에 보존합니다. 실제 장착 장비와의 형상·충돌·구동 일치는 아직 검증하지 않았습니다.

## PiPER와 변형 블록의 개발용 통합 장면

`build_piper_scene.py`는 사용자의 별도 `robot_models/mujoco_menagerie/agilex_piper/piper.xml`을 읽어 `model/generated_piper_scene.xml`을 만듭니다. 로봇 원본은 수정하지 않습니다. 생성 XML은 **해당 PC의 로봇 mesh 절대 경로**를 가지므로 다른 PC로 복사하지 말고 그곳에서 다시 생성하세요. Menagerie assets와 라이선스는 원래 폴더에 둡니다. 이 통합 장면은 기본 `model/scene.xml`의 평평한 그리퍼 장면과 별개입니다.

아래 한 명령으로 장면 생성, 0.5초 정착 → 1초 손가락 닫기 → 0.5초 유지 → 1초 열기 → 0.5초 복원, CSV 저장과 요약 출력을 실행합니다. `--view`를 붙이면 동작을 화면으로 볼 수 있습니다. 명령은 **그래픽카드가 있는 우분투 데스크톱**에서 실행하며 실제 PiPER 통신 노트북에는 필요하지 않습니다. 이 물리 검사는 CPU만으로도 동작합니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" \
  "$HOME/selective_probing_minimal_sim/minimal_scene/piper_integration_probe.py" --view
```

결과: `~/selective_probing_minimal_sim/minimal_scene/results/development_piper_integration.csv`. 창을 닫으면 터미널에 `simulated_seconds`, `peak_finger_flex_contacts`, `peak_robot_table_contacts`, `max_penetration_m` 등이 JSON으로 표시됩니다. CSV의 `phase`, `command_joint7_m`, `actual_joint7_m`, `actual_joint8_m`, `finger_inner_gap_approx_m`, `block_width_y_m`, `gripper_actuator_force_N`를 비교하세요. 명령과 실제 손가락 위치가 달라질 수 있습니다. `finger_inner_gap_approx_m`는 두 조인트의 상대 변위로 산출한 **근사치**이며 실제 장착 그리퍼 패드의 캘리퍼 측정값이 아닙니다. `gripper_actuator_force_N`는 시뮬레이션 구동기 출력이고 실제 시료 접촉력 센서값이 아닙니다. 접촉 수와 관통 거리는 시뮬레이터 참상태입니다.

이 작업 공간에서 동일한 MuJoCo 3.13.0 및 Menagerie 커밋으로 3.5초 개발 동작을 실행한 결과, 열린 자세의 블록 책상 접촉, 손가락–블록 최대 77개 접촉, 로봇–책상 접촉 0개, 최대 접촉 관통 0.727 mm, 실행 약 4.1초를 기록했습니다. 정착→유지→복원의 y폭은 30.038→30.026→30.037 mm이고, 유지 시 명령 joint7=13.0 mm, 실제 joint7=15.145 mm였습니다. **눌림이 매우 작습니다.** 공식 모델의 그리퍼 위치 구동 설정과 개발용 E=50 kPa의 조합이므로 이를 실제 파지력·복원 물성의 일치로 해석하지 않습니다. 사용자 데스크톱에서 화면과 같은 로그가 나오는지는 별도로 확인해야 합니다.

`config/development.json`의 `piper_scene_development_only`는 책상 중심·크기, 블록 중심, 초기 개도와 동작 시간/목표를 분리합니다. E(Pa)와 flex 탄성 Rayleigh 감쇠(s), 질량(kg), 치수(m), `mu_grip`/`mu_table`(무차원)도 같은 설정에 있고, 통합 장면 생성 시 각각 반영됩니다. 그리퍼 충돌 상자에는 `mu_grip`, 책상에는 `mu_table`을 우선 적용합니다. 정식 E, 연구의 느린 복원 c, 실제 그리퍼 패드·시료 치수와 질량, 접촉 형상은 아직 측정·보정되지 않았습니다. 이 닫기/열기 동작은 승인된 Grasp 범위나 점수식이 아닙니다.

### 화면으로 눌림을 확인하는 별도 시연

기본 통합 장면에서 블록 폭 감소는 약 0.012 mm라 육안으로 보기 어렵습니다. `--visual-demo`는 `config/piper_visual_demo.json`을 선택합니다. 이 파일은 기본 설정을 참조하면서 **개발용 임시값**으로 E를 10 kPa, 그리퍼 위치 구동 `kp`를 2,000 N/m로 바꿉니다. 원본 Menagerie의 `kp=40 N/m`와 기본 실행 설정은 그대로 유지합니다. 시연의 결과와 생성 XML/CSV는 별도 파일로 기록됩니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" \
  "$HOME/selective_probing_minimal_sim/minimal_scene/piper_integration_probe.py" --visual-demo --view
```

같은 MuJoCo 3.13.0에서 시연 3.5초 실행: 정착/유지/복원 y폭 약 30.174/29.106/30.196 mm, 최대 접촉 관통 약 1.058 mm, 로봇–책상 접촉 0개였습니다. 화면에서 변화가 작으면 마우스 휠로 블록 근처를 확대하세요. CSV는 `results/development_piper_visual_demo.csv`입니다. **화면상 눌림은 물리적 타당성의 근거가 아닙니다.** 관통이 약 1 mm여서 접촉 설정 및 실제 시료 힘–변위 자료를 검토해야 합니다. 이 시연의 `kp`는 실제 PiPER 그리퍼의 제어 강성이나 힘 한계로 취급하지 않습니다.

## Grasp 단일 개발 실행 — 점수 판정 이전

`grasp_development.py`는 승인된 행동 범위 안의 **한 가지 개발용 임시 행동**을 반복 실행합니다. `config/grasp_development.json`에서 최종 명령 간격 `0.9W0`(30 mm 블록에서 27 mm), 책상 기준 패드 접촉 중심 높이 `0.55H0`(16.5 mm), 양손가락 간격 닫힘 속도 7 mm/s를 설정했습니다. 5 cm 들어 올리기 속도 2 cm/s와 목표 도달 후 유지 4초는 승인된 고정 조건입니다. 초기 정착 0.5초와 사전 위치 맞춤 속도는 개발용 설정입니다. 재파지는 실행하지 않습니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" \
  "$HOME/selective_probing_minimal_sim/minimal_scene/grasp_development.py" --view
```

같은 작업 공간의 CPU 실행에서는 손가락–블록 최대 접촉 79개, 로봇–책상 접촉 0개, 최대 접촉 관통 0.872 mm였습니다. 물체 바닥의 책상 위 높이는 들어 올리기 끝 약 49.89 mm였다가 4초 유지 끝 **32.45 mm**로 낮아졌습니다. 그리퍼 명령과 실제 관절 간격도 다릅니다. 이 개발 실행을 Grasp 성공으로 취급하지 않습니다. `results/development_grasp.csv`에 명령/실제 손목 높이, 접촉부 높이, 물체 바닥 높이, 블록 폭, 그리퍼 출력과 접촉쌍별 수가 남습니다. 화면·CSV가 서로 다른 결과를 보이면 로그 전체와 장면을 비교해야 합니다.

연구계획 A5의 형상 항은 정착 후 측정한 초기 폭 W0와 닫기·들어 올리기·유지 구간 최대 압축률을 사용해 `Q_shape`로 계산합니다. 이번 실행의 최대 압축률 약 2.92%에서 `Q_shape=1`입니다. 목표 높이 도달 판정 허용오차, 4초간 파지 유지 상태·가림 처리, 형상 신호 필터는 아직 미정이므로 `R_hold`와 최종 `J_grasp`는 JSON의 `null`로 유지합니다. CSV의 flex 좌표·접촉과 점수용 폭은 **시뮬레이터 참상태**이며 D435i 영상 관측을 대체하지 않습니다. 이 실행에 사용한 E=10 kPa, 그리퍼 `kp=2,000 N/m`, 질량·마찰·형상은 실제 장비에 보정된 값이 아닙니다.

### 빠른 화면 미리보기

사용자 요청에 따라 `--fast-preview`는 사전 위치 이동·그리퍼 닫기·들어 올리기의 **명령 속도만 각각 5배**로 합니다. 목표 높이 도달 후 유지 4초와 초기 정착 0.5초는 그대로입니다. 닫힘 35 mm/s와 들어 올리기 10 cm/s는 승인된 연구 행동 범위 밖이므로 결과 JSON의 `assessment_eligible=false`이며 점수나 성능 비교에 사용하지 않습니다. 기본 `grasp_development.py` 실행의 승인 속도는 바뀌지 않습니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" \
  "$HOME/selective_probing_minimal_sim/minimal_scene/grasp_development.py" --fast-preview --view
```

결과는 별도 `results/development_grasp_fast_preview.csv`입니다. 같은 작업 공간에서 미리보기 실행 시간은 시뮬레이션 약6.23초/CPU 벽시간 약14.8초였으며, 물체 바닥 높이는 들어 올리기 끝50.90 mm→4초 유지 끝42.88 mm입니다. 빠른 명령이 접촉·하강 결과 자체를 바꾸므로 승인 동작의 시간을 압축 재생한 것과는 다릅니다. 실제 연구 속도를 이 값으로 바꾸려면 설계 채팅에서 행동 범위·제어 추종·접촉 안정성과 평가 비교 가능성을 검토해야 합니다.

## Push 단일 개발 실행

`push_development.py`는 닫힌 PiPER 그리퍼의 외측을 사용합니다. 접근 시 책상 기준 접촉 높이는 `0.55H0`(30 mm 블록에서 16.5 mm)이며, **첫 손가락–블록 접촉부터** 명령 거리를 셉니다. 그 뒤 7 cm를 2 cm/s로 밀고, 접촉을 해제한 시각부터 0.3초 후 물체의 평면 중심을 기록합니다. 명령 거리 7 cm/속도 2 cm/s/높이0.55H0는 각각 A4 승인 범위(5~9 cm/1~5 cm/s/0.2~0.6H0)의 한 **개발용 임시 행동**입니다. 목표 물체 이동 7 cm는 별도로 고정된 값입니다. 모든 수치와 접근·후퇴 속도는 `config/push_development.json`에 있습니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" \
  "$HOME/selective_probing_minimal_sim/minimal_scene/push_development.py" --view
```

CSV는 `results/development_push.csv`에 저장됩니다. `first_contact` 행을 기준으로 `command_contact_based_distance_m`를 보세요. `push` 단계의 명령/실제 손목 x, 블록 중심 x·책상 위 바닥 위치, 손가락·책상 접촉 수와 관통을 기록합니다. 실제 접촉 해제를 찾은 뒤에는 움직임을 멈추고 0.3초를 관측합니다. 모델의 참상태를 사용한 개발 기록이며 실제 카메라의 접촉 판정이나 센서 힘이 아닙니다.

기존 책상은 7 cm 이동 뒤 물체가 가장자리에 닿을 수 있어 **Push 장면의 책상 길이만** 늘렸습니다. 표면 높이와 마찰 설정은 유지합니다. `config/push_scene_development.json`은 `development.json`에서 책상 범위와 시연용 E/그리퍼 강성을 덮어쓰는 개발 설정입니다. 실제 책상 치수와 장착 구조는 아직 보정하지 않았습니다.

작업 공간 MuJoCo 3.13.0 한 번의 실행: 첫 접촉1.828 s, 접촉 후 손목의 실제 수평 이동70.15 mm, 접촉 해제5.744 s, 정확히 그0.3 s 후 물체 이동66.63 mm, 고정 목표 대비 평면 거리 오차3.395 mm. 밀기 중 책상–블록 접촉 최소20개, 로봇–책상 접촉0개, 최대 접촉 관통1.169 mm, 6.044 simulated s/약8.3 wall s였습니다. 이는 단일 개발 실행의 결과이지 시료·로봇·마찰 모델의 물리 적합성이나 Push 성공률이 아닙니다.

승인된 `Q_pos(d)` 함수 형태는 `position_score`로 구현했습니다. `r_pos`, `s_pos` 숫자는 연구 설계에서 **미정**이므로 결과 JSON의 `Q_pos`는 `null`입니다. 책상 밖 낙하는 승인된 0점 규칙이지만 현재 개발 실행은 책상 위에 남아 있으며, 전도/경로 예외 판정도 아직 확정되지 않았습니다.

## Drag 단일 개발 실행

`drag_development.py`는 승인된 고정 파지 높이 `0.5H0`와 닫힘 속도 `7 mm/s`를 사용합니다. 한 번의 **개발용 임시 행동**은 명령 최종 간격 `0.9W0=27 mm`, 수평 명령 거리 `7 cm`, 이동 속도 `2 cm/s`입니다. 정착→높이 맞춤→양측 접촉 파지→바닥에서 +x 방향 이동→그리퍼 열기→실제 접촉 해제 `0.3초` 후 최종 위치 기록 순서로 실행합니다. 재파지나 이동 후 4초 대기는 없습니다. `config/drag_development.json`에 미정인 사전 자세 이동·해제 속도도 구분했습니다. 유연체·책상·그리퍼 강성은 `config/drag_scene_development.json`의 개발용 값입니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" \
  "$HOME/selective_probing_minimal_sim/minimal_scene/drag_development.py" --view
```

결과 `results/development_drag.csv`의 `drag_start`, `drag`, `contact_release_confirmed`, `post_release` 행에서 손목 명령/실제 x, 물체 중심, 책상 접촉, 각 손가락 접촉, 그리퍼 좌표계 상대 이동을 볼 수 있습니다. 접촉 해제는 두 손가락 접촉이 20 ms 연속 사라진 것을 확인한 뒤 첫 무접촉 순간으로 소급해 기록합니다. 5 mm 상대 이동은 **이탈 의심 표시**일 뿐 실패 판정이 아닙니다. 각 시점의 양측 접촉 여부는 개발 진단이며 실제 파지 유지율 `R_grip`과 동일시하지 않습니다. 연구 설계의 실제 파지 상실 판정, 불확실 구간 처리, 위치점수 계수 `r_pos`/`s_pos`가 미정이므로 `Q_pos`, `R_grip`, `J_drag`는 `null`입니다.

작업 공간에서 MuJoCo 3.13.0 단일 실행: 닫기 완료 시점 약6.722 s, 3.5초 수평 명령으로 실제 손목68.31 mm·물체68.60 mm 이동, 최종 목표 평면 오차1.417 mm, 양쪽 손가락 접촉이 감지된 이동 구간의 진단 비율1.0, 5 mm 의심 없음(최대 상대 이동1.315 mm). 이동 중 책상 접촉 최소10개, 로봇–책상 접촉0개, 최대 관통0.872 mm, 실제 패드 중심 높이의 명령 높이 대비 최대 오차2.492 mm. 접촉 해제10.311 s에서0.300 s 후 최종값을 기록했으며 약10.611 simulated s/16.75 wall s였습니다. 위치·접촉은 시뮬레이터 참상태로 얻은 단일 결과이고 실제 시료와 PiPER의 힘·미끄러짐·성공률을 입증하지 않습니다.

## 통합 물성 변화 검사

`integrated_material_check.py`는 PiPER·변형 블록 장면에서 E, flex 감쇠, 그리퍼 마찰, 책상 마찰을 각각 한 번에 하나씩 바꾸어 총 6회 개발 실행을 합니다. E·감쇠는 동일한 닫기/열기 궤적의 압축 폭과 복원 폭을, 두 마찰은 동일한 Drag 궤적의 물체 이동·상대 이동·구동기 출력·접촉을 비교합니다. 각 실행의 구체 설정은 `config/integrated_material_check.json`, 수치와 남은 한계는 `검증_통합물성.md`를 보세요. 이 작업 공간의 원본 CSV는 배포 패키지의 `reference_results/integrated_material_check/`에 보존합니다. 사용자 PC에서 새로 실행하면 별도의 `results/integrated_material_check/`에 저장되므로 기존 실행 결과를 덮어쓰지 않습니다. 이 검사는 연구 점수나 실물 물성값을 결정하지 않습니다.

```bash
"$HOME/selective_probing_sim/.venv/bin/python" \
  "$HOME/selective_probing_minimal_sim/minimal_scene/integrated_material_check.py"
```

## 출처

- MuJoCo 3.13.0 XML reference: https://mujoco.readthedocs.io/en/3.13.0/XMLreference.html
- MuJoCo 3.13.0 changelog (`discrete` integrator): https://mujoco.readthedocs.io/en/3.13.0/changelog.html
