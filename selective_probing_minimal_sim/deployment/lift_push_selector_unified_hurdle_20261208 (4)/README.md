# Lift·Push 최종 오프라인 행동 선택기

두 Task는 각각 독립적인 Hurdle B 체크포인트를 사용한다. 공통 구조는 tanh·tanh·sigmoid의 6→32→16→1 Gate와 Quality 두 개이며, Task별 1,538개 파라미터로 구성된다. 이 패키지는 물성 추정값으로 행동과 시뮬레이션 모델의 예측 기대 J를 계산한다. Python 표준 라이브러리와 NumPy로 실행된다.

## Ubuntu 설치 및 무결성 확인

Python 3.12 이상이 필요하다. 시뮬레이션 데스크톱 검증 환경은 Python 3.12.3 및 NumPy 2.5.3다. 아카이브와 SHA-256 파일을 같은 폴더에 복사한 뒤 아래 명령을 실행한다.

```bash
sha256sum -c lift_push_selector_unified_hurdle_20261208.tar.gz.sha256
tar -xzf lift_push_selector_unified_hurdle_20261208.tar.gz
cd lift_push_selector_unified_hurdle_20261208
sha256sum -c SHA256SUMS
```

필요할 때만 패키지 폴더에 별도 가상환경을 만든다. 기존 Ubuntu 시스템 Python이나 ROS 작업공간과 독립적으로 설치된다.

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B verify_bundle.py
```

`verify_bundle.py`는 포함된 여섯 예시를 각각 한 번 실행한다. 검증부터 결과 기록까지 실행은 로컬에서 끝난다. `verify_bundle.py --checksums-only`를 쓰면 모델 선택을 실행하지 않고 파일 해시만 확인한다.

## 여섯 가지 CLI 예시

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B run_selector.py --task lift --condition C0 --estimates '{}' --seed 20261124
python3 -B run_selector.py --task lift --condition C1 --estimates '{"mass_kg":0.105,"keff_N_mm":0.65,"mu_table":0.55}' --seed 20261124
python3 -B run_selector.py --task lift --condition C2 --estimates '{"mass_kg":0.105}' --seed 20261124
python3 -B run_selector.py --task push --condition C0 --estimates '{}' --seed 20261124
python3 -B run_selector.py --task push --condition C1 --estimates '{"mass_kg":0.105,"keff_N_mm":0.65,"mu_table":0.55}' --seed 20261124
python3 -B run_selector.py --task push --condition C2 --estimates '{"mu_table":0.55}' --seed 20261124
```

CLI 기본 출력은 사람이 읽을 수 있는 보고서다. `--json`은 표준 출력에 JSON을 기록하며, `--json-output result.json`은 같은 선택 결과를 새 파일에 저장한다. 예시 수치는 실제 센서 결과 대신 사용하는 고정 입력이다. 출력의 시간은 projected Adam만 계측한다.

| 측정값 키 | 단위 | 허용 범위 |
|---|---|---|
| `mass_kg` | kg | 0.01–0.20 |
| `keff_N_mm` | N/mm | 0.3–1.0 |
| `mu_table` | 무차원 | 0.1–1.0 |

C0는 빈 객체, C1은 표의 세 키 전부, Lift C2는 `mass_kg`, Push C2는 `mu_table` 하나를 사용한다. 키가 누락되거나 추가되면 실행을 거부한다. 허용 범위를 벗어난 값도 거부한다. 강성은 모델 학습에 사용한 목표 유효 강성 좌표이며, 질량 105 g은 0.105 kg으로 전달한다. Push C2는 8 mm 고정 보정 데이터의 물성 ST 점추정 중 1위이며, 추정 불확실성과 근거는 `c2_selection.json`에 기록되어 있다.

| Task | 선택 행동 | 범위 |
|---|---|---|
| Lift | `grip_force_N` | 양쪽 접촉 정상력 합 0.3–6.0 N |
| Lift | `height_ratio` | 물체 높이의 0.55–1.00배 |
| Lift | `acceleration_m_s2` | 상승 가속도 0.05–0.20 m/s² |
| Push | `speed_m_s` | 명령 속도 0.05–2.00 m/s |
| Push | `height_ratio` | 물체 높이의 0.55–0.90배 |
| Push | `lateral_offset_ratio` | 물체 폭의 −0.15–0.15배 |

미측정 물성은 범위 양 끝을 포함하는 등간격 10개 점의 곱집합에서 동일 가중치로 평균한다. C0/C1/C2의 조합 수는 각각 1,000/1/100이다. Hurdle 모델은 각 조합에서 gate와 양의 점수 추정치를 곱한 뒤 평균한다. 선택기는 기본 seed 20261124의 초기점 8개에서 학습률 0.03으로 projected Adam을 50회 갱신하고, 방문한 점 중 예측 기대 점수가 가장 높은 점을 반환한다.

## Python API 및 파일

패키지 루트에서 모듈을 불러온다. 같은 모델을 연속 호출할 때는 `ActionSelector`를 한 번 생성해 재사용할 수 있다.

```python
from selector_api import ActionSelector, select_action

lift = select_action("lift", "C2", {"mass_kg": 0.105})
push = ActionSelector("push")
chosen = push.select("C2", {"mu_table": 0.55})
print(chosen["action_physical"], chosen["action_units"])
print(chosen["predicted_expected_score"], chosen["selector_elapsed_s"])
```

- `selector_api.py`와 `run_selector.py`는 공개 API와 CLI다. `_lift_push_core/`에는 기존 NumPy MLP와 수치 선택기 소스가 들어 있다.
- `models/`에는 최종 NPZ 체크포인트, 입력 순서·범위·단위·정규화, 학습 메타데이터가 들어 있다.
- `bundle_info.json`, `c2_selection.json`, `reference_cases.json`은 패키지 버전, 모델별 체크섬, C2 근거, 고정 예시 입력을 기록한다.
- `SHA256SUMS`에는 검증 스크립트를 포함한 패키지 파일의 해시가 들어 있다.

PiPER 통합 시에는 기존 물성 추정 모듈이 조건에 맞는 입력 객체를 구성하고, 선택기가 반환한 물리 단위 행동을 별도의 로봇 실행 계층에 넘긴다. 실행 계층에서 물체 치수에 따른 H/W 비율, 그리퍼 힘 보정, 로봇 속도와 가속도 한계 및 궤적을 검증한다. 정규화된 행동은 모델 진단용으로도 출력한다. 이 패키지의 검증 범위는 오프라인 추론과 파일 무결성이다.

## 고정 Push 보정과 인계 자료

Push의 8 mm는 최종 전진 70 mm에 대응하는 위치 명령의 고정 상승량이다. 최초 접촉 뒤 Push에서 진행량에 비례해 적용하며, 마지막 명령 높이에서 후퇴한다. 선택기가 반환하는 세 행동에는 포함되지 않는다. 시뮬레이션의 구체적인 실행 정의, 점수식, Sobol 구간 및 실물 좌표계 확인 항목은 [LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md](LIFT_PUSH_HARDWARE_IMPLEMENTATION_HANDOFF_20261208.md)에 있다.

패키지 실측 CLI 출력 여섯 건과 검증에 사용한 환경은 `reference_results.json`에 기록했다.

Insertion의 공통 Hurdle 아키텍처는 확정됐으며, 모델 학습과 C2 선정은 향후 과제다.
