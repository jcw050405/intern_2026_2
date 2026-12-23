# 2026-12-06 MuJoCo Viewer 및 Push 연구 범위 갱신

## 1. 변경 파일

| 경로 | 변경 내용 |
|---|---|
| `replay_episode.py`, `replay_scores.py` | 저장 trajectory 전용 Viewer, 점수·평가 상태·재생 프레임 패널, 소프트웨어 렌더링용 가벼운 로봇 표시, 실제 swap 계측 |
| `push_base_config.json`, `push_source/minimal_scene/config/push_action_domain.json`, `push_source/minimal_scene/research_spec.py` | 복제본에 신규 Push 명령 범위 도입 |
| `push_source/minimal_scene/research_tasks.py`, `push_step_telemetry.py` | 복제본의 Push에서만 opt-in 스텝별 관측 콜백 연결, 저장 상태를 변경하지 않는 속도 계측 |
| `push_design.py`, `test_revision.py` | 기존 Saltelli 구성·검증과 worker 봉인 형식을 재사용한 Push 전용 준비, 새 정규화, 회귀 테스트 |
| `benchmark_passive.py`, `measure_swaps.c`, `baseline_replay_episode.py` | 기존 Viewer의 실제 GLFW swap 및 업데이트 경로 측정, 기준 소스 복제 |
| `docs/RESEARCH_DECISIONS.md`, `docs/SIMULATION_TECHNICAL_STATUS.md`, `docs/CHAT_HANDOFF_LATEST.md` | 최신 사용자 결정, 후속 연구 폐지, Insertion에 향후 적용할 표시 원칙과 승인 상태 기록 |

## 2. 실제 J와 표시 값

**Lift.** 물체 하단 충돌 외피가 테이블 기준 0.05 m에 최초 도달하면 최대 4 s의 유지 평가가 시작된다. 유효 유지 시간은 이 구간에서 하단 외피가 0.05 m 이상인 물리 스텝의 시간 합이다. 최초 도달 기록이 없는 유효 평가의 `R_hold`는 0이다. 압축률 ε는 기록에 사용된 닫힘 축의 전체 물체 폭과 초기 기준 폭 W의 상대 감소량 중 최대 양수값이다. 최신 Lift margin은 0이고, 확인한 2026-11-15 동결 버전은 0.10이다.

```text
R_hold = 유효 유지 시간 / 4 s
R = clip(R_hold, 0, 1)
δ = max(0, ε − margin)
z = min(700, (δ − 0.08) / 0.03)
Q_raw = (1 + exp(−0.08 / 0.03)) / (1 + exp(z))
Q_shape = min(1, Q_raw)
J = R × Q_shape
```

Viewer는 유지 도달 시점·유효 시간·경과 시간, 원래 R_hold와 제한값, 최대 압축률·margin·δ, 형상식의 상수·지수·분자·분모·제한 전후 Q_shape 및 저장 J를 표시한다. 정상 평가와 평가 완료된 물리 실패가 같은 Lift 계산식을 사용한다.

**Push.** 기준 XY는 정착 종료 시 질량가중 물체 중심이다. 목표는 기준에서 world +X 70 mm이며, 평가 중심은 연속 비접촉 0.3 s 확인 시의 물체 중심이다. 평가 전 재접촉이 발생하면 해제 트래커가 후보 구간을 다시 시작한다. 모든 물체 정점이 테이블 XY 영역 밖이고 중심 z가 table top보다 낮을 때 `fallen=true`다.

```text
target_xy = baseline_xy + (0.070 m, 0)
error_xy = evaluation_center_xy − target_xy
e_mm = 1000 × norm(error_xy)
z = min(700, (e_mm − 5) / 2)
Q_pos = (1 + exp(−5 / 2)) / (1 + exp(z))
fall_multiplier = 0 if fallen else 1
J_raw = fall_multiplier × Q_pos
J = J_raw when the evaluation emits a valid score
```

Viewer는 기준·목표·평가 중심, 오차 벡터 및 e, 위치식의 상수·지수·분자·분모·Q_pos, 낙하 판정에 쓰인 정점 수와 두 z값, 낙하 multiplier, 해제 후 비접촉 평가와 raw J·최종 J를 표시한다. 코드의 Push 정상 분기에는 recontact일 경우 J를 null로 남기는 조건이 있고, 물리 실패를 별도로 평가하는 분기에는 이 불리언이 저장되지 않을 수 있다. 수치 오류, 안전 중단, 해제 불확정 등으로 기록된 null은 null로 보존한다.

좌상단 `FINAL / frozen score`는 저장값과 점수식에서 복원한 상수를 사용한다. `FINAL / evaluation status`는 종료·오류·유효성을 표시한다. `PLAYBACK / saved snapshot`에서는 현재 저장 프레임의 진단 기록을 표시한다. 예를 들어 Push의 순간 위치 점수는 최종 평가 전에도 보이는 프레임 진단값이다. CSV와 trajectory의 시각·단계가 일치할 때만 프레임 진단에 CSV를 사용한다. 정량 재현에서는 Lift J 0.7153074891469, Push J 0.7979669414236이 각각 저장값과 일치했다. 미기록 값과 점수 버전 미확인 계산은 N/A로 표시한다. [Lift 화면](viewer_final_lift.png) · [Push 화면](viewer_final_push.png)

## 3. FPS 원인과 실제 측정

- **렌더러.** NVIDIA 커널에 로드된 모듈은 `595.99.02`, 설치된 GLX/NVML 라이브러리와 디스크의 모듈은 `595.112.07`이었다. 기본 X11 GLX 컨텍스트 생성에서 `BadValue`, NVML에서 `Driver/library version mismatch`가 재현됐다. `__GLX_VENDOR_LIBRARY_NAME=mesa`로 GLX vendor 선택을 바꾸고 `LIBGL_DRI3_DISABLE=1`을 적용한 실행의 GL renderer는 `llvmpipe (LLVM 20.1.2, 256 bits)`였다. 이 경우 CPU 소프트웨어 렌더링이다. `LP_NUM_THREADS=4`는 이 렌더러의 스레드 수 설정이다. 드라이버나 데스크톱 세션은 변경하지 않았으므로 하드웨어 가속 FPS는 미확인이다.
- **기존 루프.** 두 기존 Viewer 모두 Python에서 기록 시각을 찾고, 매 루프에서 잠금 아래 qpos·qvel·ctrl을 복원 및 비교한 뒤 텍스트를 설정하고 `viewer.sync()`와 `sleep(.005)`를 호출했다. 직전 버전은 정적 점수 텍스트를 한 번 준비했으나 재생 시각과 결합한 두 overlay를 매 루프 제출했다. native render thread는 swap interval 1을 요청했다. `sync()`와 잠금 대기 비용은 프로파일에 관찰됐고, 5 ms sleep은 updater 루프의 상한 요인이다. 실제 렌더링 스레드의 FPS와 updater 호출 수는 서로 다르다.
- **상대 비용.** 기존 두 버전의 저장 상태 복원과 flex 비교는 프로파일에서 1회 약 0.08 ms였다. NPZ 읽기·압축 해제는 시작 시 약 49 ms였다. 새 경로의 1280×800 상세 메시 실험에서는 점수 overlay 사용 시 38.78 FPS, 제거 시 46.46 FPS였다. 점수식의 계산과 정적 문자열은 한 번 준비하므로 이 비교에는 글리프 렌더링 및 제출 비용이 포함된다. 디스플레이는 60 Hz 모드였고, 가벼운 장면을 사용한 최종 경로가 목표에 접근했다. VSync 요청 변경과 오프스크린 축소·확대 시험만으로는 목표에 도달하지 않았다.
- **수정.** GLFW 단일 스레드에서 선택한 저장 인덱스가 바뀔 때만 물리 상태를 복원하고 flex 좌표를 대조한다. 최종 점수는 한 번 준비하고 프레임 진단 문구를 최대 15 Hz로 갱신한다. 장면은 독립적으로 벽시계 기준 60 Hz를 목표로 그린다. VSync는 선택 가능하며 측정 기본값은 꺼짐이다. 소프트웨어 GL에서는 로봇의 상세 시각 메시 대신 충돌 형상을 표시하고 반사·그림자를 기본으로 끈다. 물체 flex와 테이블·저장 관절 상태는 유지한다. `--robot-display detail`로 원래 상세 메시를 볼 수 있다.
- **재생 시각.** 기록의 물리 timestep은 0.5 ms, 일반 저장 주기는 10 ms이고 이벤트 기록이 추가될 수 있다. 표시 프레임은 타임스탬프상 재생 시각 이하의 최신 저장 샘플을 사용한다. 화면 갱신이 늦어도 저장 시간축과 1배속은 유지된다. 보간이나 물리 스텝은 사용하지 않았다. 확인한 모든 표시 프레임의 flex 좌표 오차는 0 m였다. 버퍼 제출률은 모니터 광학 출력 계측과 구분한다.

같은 `lift_S000_C0` 궤적과 같은 Mesa GL vendor에서 실제 `glfwSwapBuffers` 완료 시각을 수집했다. 아래 FPS는 첫 1 s 이후의 평균이며 프레임 시간은 연속 버퍼 교환 완료 간격이다. 마지막 행은 같은 최종 코드에서 별도로 확인한 Push 결과다.

| Viewer | 궤적·창 | FPS | 평균 ms | 중앙값 ms | p95 ms |
|---|---|---:|---:|---:|---:|
| 기존 기준 | Lift · 2560×1440 | 14.00 | 71.43 | 70.71 | 78.53 |
| 직전 점수 Viewer | Lift · 2560×1440 | 12.87 | 77.67 | 77.17 | 86.27 |
| 직접 렌더링, 상세 메시·효과 | Lift · 2560×1440 | 18.66 | 53.60 | 54.47 | 61.36 |
| 새 Viewer, 최종 | Lift · 1280×800 | 59.48 | 16.81 | 16.65 | 20.26 |
| 새 Viewer, 최종 | Push · 1280×800 | 59.87 | 16.70 | 16.64 | 17.74 |

사용자가 이전에 관찰한 약 60 FPS의 드라이버·창 크기·세션은 이번과 동일하다고 확인되지 않았다. 비교 표의 두 기존 실행은 현재 환경에서 재현한 수치다. 새 창의 상세 메시 모드와 프레임 지연 꼬리에서는 60 FPS가 보장되지 않는다. [원시 swap 통계](frame_stats.json)

## 4. 실행 명령

```bash
cd /home/rllab/selective_probing_minimal_sim
P=analysis/desktop_revision_20261206
V=validation/ab_independent_20261124T115800Z/episodes
PY=/home/rllab/selective_probing_sim/.venv/bin/python
__GLX_VENDOR_LIBRARY_NAME=mesa LIBGL_DRI3_DISABLE=1 LP_NUM_THREADS=4 \
  "$PY" -B "$P/replay_episode.py" "$V/lift/lift_S000_C0" "$V/push/push_S000_C0"
```

`Space`로 일시 정지하고 `R`로 다시 시작한다. `Esc` 또는 창 닫기로 다음 궤적으로 넘어간다. `--robot-display detail`은 메시 상세도가 더 높은 표시 모드다.

## 5. 신규 Push 범위와 수집 전 남은 작업

- 사용자 확정 범위는 명령 속도 **[0.05, 2.00] m/s**, 높이 **[0.55, 0.90] H**, 오프셋 **[−0.15, +0.15] W**다. 구 제안 **[0.05, 3.00] m/s**는 폐기했다. 복제본의 config에만 반영했고 초기 자세·물성·물리·정식 점수식은 기존 검증 버전과 함께 유지했다.
- 입력 도구에서 기존 A/AB/B 구조를 재사용해 D=6, N=128, 1,024개 입력의 여섯 열, A/B 및 AB 단일 열 교환, 범위 끝값, 물리↔[0,1]을 검증했다. 검사용 시드 20261206은 실제 수집 seed 결정으로 사용하지 않았다. 기존 worker 형식의 Push 전용 시험 봉인 디렉터리는 임시 경로에서 검증했고 회차 ledger와 episode는 0개였다.
- 파일럿 후보 0.05·0.1·0.2·0.5·1·2 m/s는 제안 상태다. 매 `mj_step` 직후 `link6` 손목의 world 위치·속도 xyz·속력, 목표 위치, 단계·유한성·경고를 CSV로 남기는 opt-in 콜백을 준비했다. 저장 상태에서 `J(q)qvel` 계산을 검증했다. 실제 파일럿의 전 스텝 로그는 실행 승인 후 검증할 수 있다.
- 다음 승인은 대표 조건·파일럿 후보와 실행 횟수다. 승인된 파일럿에서 실제 속도 추종, 변형·침투·충돌·수치 상태, 최종 J 및 해제 유효성을 확인한 후 본수집 지표와 seed·버전을 고정한다. 별도 승인 이후에만 Push 1,024행을 실행한다.

정적 검증은 아래 명령으로 재현한다. MuJoCo episode는 생성하지 않는다.

```bash
"$PY" -B "$P/push_design.py" --seed 20261206
"$PY" -B -m unittest discover -s "$P" -p test_revision.py -v
```

## 6. 보존 및 연구 종료

최신 학습 산출물 42개, 독립 평가 32개, 수집 입력 파일 10개와 재생한 두 회차의 봉인된 scene·summary·trajectory, 기존 생산 및 동결 소스 168개 해시를 대조했다. 원본 Push 데이터와 동결 범위, 기존 모델 및 정규화와 독립 평가를 보존했다. 복제본의 차이는 Push 범위와 opt-in 계측 호출뿐이다. [보존 검증](verification.json)

Kernel PCA·관련 clustering·sigmoid→clip 및 Hard Clip/Linear + Clip 비교는 현재 작업계획에서 종료했다. 기존 산출물은 보존했고 점수식과 행동 범위 투영의 Clip 및 현 MLP 구조를 유지했다. 신규 MLP 구조는 별도 논의를 기다린다. 이번 작업에서 신규 파일럿·대규모 물리 실행·Sobol 재분석·MLP 재학습·Insertion 개발 또는 PiPER 구동은 0건이다.
