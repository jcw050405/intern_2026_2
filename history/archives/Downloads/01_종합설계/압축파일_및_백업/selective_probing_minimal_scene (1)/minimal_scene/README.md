# MuJoCo 최소 장면 — 개발 단계 1

대상: Ubuntu 데스크톱, Python 3.12, MuJoCo 3.13.0 (CPU 엔진)

이 패키지는 약 30 mm 변형 블록, 평면 책상, 두 손가락을 가진 단순 그리퍼의 **첫 장면**입니다. `smoke.py`는 장면을 읽고 0.5초 동안 책상 접촉을 확인합니다. 블록은 책상에서 약 0.5 mm 위, 그리퍼 중앙에서 시작합니다. 압축력·복원·미끄러짐의 물리 타당성은 아직 검사하지 않았습니다.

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

## 개발용 임시값

`config/development.json`에 표기했습니다. `E=50,000 Pa`, `c=0.01 s`, Poisson 비 `0.2`, 질량 `0.03 kg`, 30 mm 큐브, 메시 4×4×4, 시간 간격 `0.001 s`는 실제 시료 측정값이 아닙니다. 모델 파일에는 현재 접촉 탐색을 위한 단일 마찰값 `0.5`가 들어 있습니다. `mu_grip`과 `mu_table`의 독립 입력·검사는 다음 단계에서 구현합니다.

초기 블록 중심 `[0, 0, 0.0155] m`는 격자를 바르게 배치하기 위한 개발용 값입니다. `compression_probe.py`는 설정 파일의 E와 flex 감쇠를 읽어 모델에 적용합니다. `smoke.py`는 기본 XML을 사용합니다. 초기 위치·질량·마찰은 아직 설정 파일에서 모델로 자동 연결되지 않았습니다.

## 현재 단순화

- 손가락은 PiPER 형상이 아닌 평평한 상자입니다. 미끄럼 조인트와 위치 구동기를 사용해 닫고 엽니다.
- `flexcomp`의 3차원 탄성을 사용하며, 이 설정이 실제 실리콘·폼의 압축 및 느린 복원을 재현하는지는 미검증입니다.
- 이번 기록은 MuJoCo 내부 참상태입니다. 실제 D435i 영상이나 힘 센서 관측으로 취급하지 않습니다.
- 외부 ROS, GPU, 로봇 연결이 필요하지 않습니다.

## 출처

- MuJoCo 3.13.0 XML reference: https://mujoco.readthedocs.io/en/3.13.0/XMLreference.html
- MuJoCo 3.13.0 changelog (`discrete` integrator): https://mujoco.readthedocs.io/en/3.13.0/changelog.html
