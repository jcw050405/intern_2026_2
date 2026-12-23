# Lift·Push 모델/선택기 배포 패키지

기존 코드·가중치를 그대로 복사한 오프라인 추론 패키지다. ROS·MuJoCo·PiPER 구동 명령을 포함하지 않는다. 최신 학습 폴더의 구조를 내부에 유지하므로 외부 프로젝트 경로가 필요하지 않다.

Python 3.12 이상과 NumPy가 필요하다. 데스크톱 검증 환경은 Python 3.12.3, NumPy 2.5.3이다. `requirements.txt`는 NumPy 2.5.3을 고정한다. 기존 ROS/시스템 Python은 변경하지 않고 필요할 때 별도 venv를 사용한다.

```bash
# 압축을 해제한 패키지 경로에서 실행한다.
sha256sum -c SHA256SUMS
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B verify_bundle.py
```

의존성이 없을 때만 사용할 설치 명령(자동 설치하지 않음):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -B verify_bundle.py
```

CLI 예시:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B run_selector.py \
  --task lift --condition C0 --estimates '{}' --seed 20261124
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B run_selector.py \
  --task lift --condition C1 \
  --estimates '{"mass_kg":0.105,"keff_N_mm":0.65,"mu_table":0.55}' --seed 20261124
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -B run_selector.py \
  --task push --condition C2 --estimates '{"mu_table":0.55}' --seed 20261124
```

Python API(패키지 루트를 모듈 탐색 경로에 추가):

```python
from selector_api import select_action
result = select_action("lift", "C2", {"mass_kg": 0.105}, seed=20261124)
print(result["action_physical"], result["predicted_expected_score"])
```

`select_action`과 CLI 기본 seed는20261124다. 원본 `ActionSelector.select`의 과거 기본 seed는20261117이므로 그 저수준 API를 직접 호출할 때는 반드시 `seed=20261124`를 명시한다. 알고리즘·가중치·전처리·범위는 변경하지 않았다.

- 물성 단위: `mass_kg`는 kg(105g→0.105kg), `keff_N_mm`는 N/mm, `mu_table`은 무차원. 강성 입력은 학습에 사용한 설계 목표 좌표다.
- C0는 빈 사전, C1은 물성3개, Lift C2는 질량만, Push C2는 마찰만 받는다. 추가/누락 키와 범위 밖 값은 거부한다.
- Lift 행동: 힘0.3–6N, 높이0.55–1H, 가속도0.05–0.20m/s². Push: 속도0.01–0.05m/s, 높이0.55–0.90H, offset±0.15W.
- H/W는 시뮬레이션 물체 치수 기준 비율이다. 로봇 이동거리·그리퍼 명령으로 자동 변환하거나 실제 힘 보정을 수행하지 않는다.
- 출력 예측 기대 J는 실제 Task 측정 점수나 성공률이 아니다. C0/C2는 미측정 물성에 대한 평균이며 Push C2=마찰은 불확실성이 있는 ST 점추정 선택이다.
- 검증 입력6개는 모의 추정값이며 실제 센서 결과가 아니다. `verify_bundle.py`는 정규화 행동 rtol1e-7/atol1e-8, 기대 점수 rtol/atol1e-10으로 데스크톱 저장 결과와 비교한다. 모델 파일 SHA256은 정확히 일치해야 한다.
- `SHA256SUMS`는 자신을 제외한 배포 payload 전체를 기록한다. 실행 로그·venv 등 수신 후 생성되는 파일은 포함하지 않는다.
- 내부 원본 `artifact_manifest.json`/`protected_inputs.json`은 로더의 기존 무결성 검사를 위해 보존한 메타데이터다. 여기에 열거된 구버전 모델·학습/연구 데이터 파일은 복사하지 않았으며 실행에도 필요하지 않다.

확인되지 않은 원격 경로에 설치하거나 기존 ROS 작업공간을 수정하지 않는다. `rsync --delete`는 사용하지 않는다. 파일 전송만으로 하드웨어 실행이 검증된 것은 아니다.
