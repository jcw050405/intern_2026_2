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

## 출처

- MuJoCo 3.13.0 XML reference: https://mujoco.readthedocs.io/en/3.13.0/XMLreference.html
- MuJoCo 3.13.0 changelog (`discrete` integrator): https://mujoco.readthedocs.io/en/3.13.0/changelog.html
