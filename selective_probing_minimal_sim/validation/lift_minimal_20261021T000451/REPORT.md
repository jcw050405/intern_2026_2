# Lift 최소 구현 및 물리 검증 결과

상태: **실행기·관측·기록 구현 및 제한된 검증 완료 / 연구용 성공 판정·물리 보정 미확정**.
Run-ID: `lift_minimal_20261021T000451`. 기존 Ubuntu simulation desktop / MuJoCo **3.13.0** 환경을 사용했다.

## 1. 구현 내용

기존 Grasp/Push와 로봇 XML을 수정하지 않고 다음 파일을 추가했다.

| 파일 | 역할 |
|---|---|
| `minimal_scene/lift_task.py` | 기존 Grasp의 수직 IK 재사용, 유한 단계 실행, 목표·접촉 이벤트, 실패·수치 오류 분리 |
| `minimal_scene/sim_observation.py` | scratch 기반 현재 geometry, 테이블 clearance, 패드·상대 이동·변형, 적용 접촉력·운동량 검산 |
| `minimal_scene/episode_log.py` | Task 공통 CSV/JSONL/NPZ 저장, provenance, 기존 run 디렉터리 재사용 거부 |
| `minimal_scene/config/lift_development.json` | 승인된 단일 개발 조건; 연구 최종 설정 아님 |
| `minimal_scene/test_lift_task.py`, `test_sim_observation.py` | 상태·오류·기록·좌표 회귀 테스트 |

scene builder 및 `grasp_development.solve_vertical_pose`를 그대로 재사용했다. 검증된 과거 관측 정의를 새 공통 모듈로 옮겼으며, 과거 validation 폴더를 런타임 의존성으로 만들지 않았다. 원래 Grasp/Push의 stale geometry 기록은 이번 범위에서 교체하지 않았다.

실행 순서는 `initial → initial_settle → approach → close → grasp_settle → rise → hold 또는 observe_failure → done`이다. 초기 정착 0.5초, 닫은 후 정착 0.5초를 구분한다. 정착 시간이 지났다는 이유만으로 안정 파지라고 판정하지 않는다.

목표 높이 50 mm, 유지/실패 관찰 4초, 최대 상승 명령 50 mm는 **이번 개발 검증값**이다. 기존 position-drive 행동을 사용하며, 최종 연구의 effort 행동이나 평가 조건을 확정하지 않는다. 재파지·추가 상승·마찰/강성/gain 증가·접촉 파라미터 변경은 없다.

## 2. 목표와 실패의 의미

이번 raw 목표 높이는 과거 개발 코드와 비교 가능한 **flex 정점 중심의 테이블 상면 clearance 최솟값**이다. flex 충돌 radius 0.300 mm를 뺀 외피 높이도 별도로 저장한다. 두 값을 혼동하지 않으며, 이 정의를 실물 물체 바닥의 보정된 정의로 확정하지 않는다.

- 상승 중 raw 높이가 목표 이상이면 현재 상승 명령을 멈추고 4초 `hold`를 실행한다.
- 최대 상승 명령까지 목표에 도달하지 못하면 `observe_failure`를 4초 실행한다. 이후 목표를 통과해도 hold를 소급 시작하지 않는다.
- 따라서 `engineering_result="target_not_reached"`는 **제한된 rise 단계 안에서의 미도달**이다. 전체 episode 내내 50 mm를 넘지 않았다는 뜻이 아니다. 늦은 통과는 `late_target_crossing_s`와 이벤트로 구분한다.
- `hold` 중 목표 아래로 내려간 표본은 raw 높이 상실로 기록한다. 순간 접촉 소실, 허용 오차·hysteresis·slip 합격선은 연구 기준으로 확정하지 않는다.
- `research_success`, `grasp_loss_confirmed`, `J_Lift`는 **null**이다. 수치 오류는 `numerical_invalid`, 실행·입출력 오류는 `execution_error`로 물리 실패와 구분한다.

## 3. 실제 실행 결과

**총 7회**의 실제 개발 episode를 실행했다. 0.5 ms Lift 최초 1회 + 동일 조건 2회 + 0.25 ms 1회 + 격리된 원래 Grasp/Push 각 1회 + 최종 오류 회복 수정본 Lift 1회다. 예산 상한 8회 이내에서 종료했다. 반복은 Python이 실행하고 전체 stdout/stderr는 로컬 파일로 저장했다. 빠른 단위 테스트와 physics를 실행하지 않는 오류 주입 테스트는 episode 반복과 별도다.

| 지표 | 0.5 ms 최종본 | 0.25 ms |
|---|---:|---:|
| 정상 실행 종료 | completed | completed |
| rise 종료 정점 바닥 | **49.977627 mm** | **49.996566 mm** |
| rise 뒤 최대 정점 바닥 | 51.291710 mm | 51.309859 mm |
| 늦은 목표 통과 시각 | 9.649000 s | 9.647250 s |
| 실패 관찰 종료 정점 바닥 | **39.213644 mm** | **39.410312 mm** |
| 실패 관찰 시간 | 4초 | 4초 |
| 최대 applied contact 관통, 전체 step | 0.859613 mm | 0.855725 mm |
| 관찰 최소 tetra volume ratio | 0.956001 | 0.956153 |
| 종료 실제 패드 간격 | 28.152311 mm | 28.157763 mm |
| 종료 coupling 오차 q7+q8 | −0.547323 mm | −0.553948 mm |
| 종료 접촉 접선속도, normal-force 가중 | 8.558955 mm/s | 8.086536 mm/s |
| 누적 solver warning / 관찰 tetra 반전 | 0 / 0 | 0 / 0 |

모든 실제 Lift는 `rise → observe_failure → done` 분기로 종료했다. 상승 종료 직후 관성·제어 정착에 의해 잠시 목표를 넘었지만, 이후 약 39 mm까지 내려갔다. 접촉은 계속됐고 양쪽 접촉 부재 구간은 관찰되지 않았다. **접촉 유지가 목표 높이 유지나 안정 파지를 뜻하지 않는다는 이전 진단과 일관된다.**

0.5 ms의 늦은 통과는 rise 종료 약 1.5 ms 뒤, 0.25 ms는 약 0.25 ms 뒤였다. 상승 종료 미달량은 각각 약 22.4 µm와 3.4 µm로 매우 작다. 이 경계의 이진 판정은 더 미세한 timestep·허용 오차·샘플링 정의에 민감하다. 현재 raw 분기를 최종 연구 실패 기준으로 확정하지 않는다. 다만 이후 약 10 mm 하강은 단순한 목표 경계 반올림과 구별되는 관측 사실이다.

실제 물리 실행에서는 `hold` 분기를 거치지 않았다. 도달·유지·유지 중 높이 상실의 이벤트 논리는 단위 테스트로 검증했으나, 목표를 만족하는 실제 `hold` episode의 end-to-end 검증은 아직 없다. 성공을 만들려고 물성이나 목표를 바꾸는 추가 실행은 하지 않았다.

## 4. 물리적으로 확인한 범위

0.5 ms에서 rise 끝부터 실패 관찰 끝까지 중심 이동은 다음으로 분해된다.

`−11.030665 mm = −6.308779 mm (pad 병진) +0.682624 mm (회전 lever) −5.404510 mm (상대 이동)`.

따라서 새 실행기에서도 로봇·패드 이동과 물체 상대 미끄러짐이 함께 있다. 변형체의 자세는 고정 material correspondence에 대한 강체 fit으로 기록하고 비강체 잔차·정점·체적을 함께 남긴다. 첫 정점 body의 회전을 물체 전체의 참 자세라고 사용하지 않았다.

종료 command gap은 27 mm인데 실제 pad gap은 28.152 mm다. coupling 오차와 actuator 출력은 별도로 기록한다. 출력은 시뮬레이터의 모델 출력이며 실물 보정 파지력이 아니다.

물체 무게는 0.294300 N이다. 0.5 ms 종료 finger 수직 지지력은 0.294166 N, 현재 normal force에서 계산한 낙관적 수직 지지 상한은 0.294270 N으로 무게 근처다. **지지력이 순간적으로 mg와 비슷해도 이미 존재하는 하강 속도가 0이 되지는 않는다.** 접촉 접선속도와 상대 이동을 함께 봐야 한다. 이번 terminal 상한의 작은 부족분만으로 지속적인 힘 부족을 단정하지 않는다.

변환한 contact force 합과 flex constraint force 합의 최대 오차는 0.5 ms에서 **4.998×10⁻¹⁶ N**, 0.25 ms에서 **4.459×10⁻¹⁶ N**이었다. Δmomentum/dt와 contact+gravity의 최대 차이는 각각 **4.098×10⁻⁵ / 4.794×10⁻⁵ N**이다. 접촉력 방향·합은 내부적으로 일관되지만, 이것이 실물 접촉 모델의 정확성을 증명하지 않는다.

이전 contact compliance/friction regularization 진단을 재사용했으며 새 parameter sweep은 하지 않았다. 모든 Lift의 질량·관성·중력보상·geom 크기/마찰/priority/solref/solimp·flex 강성/damping/radius·joint friction·coupling·actuator gain/bias/범위 및 solver 설정이 이전 기준 모델과 동일함을 배열 비교로 확인했다. timestep만 지정된 두 값으로 달리했다. `impratio100`, 강한 coupling, NoSlip, 고정 로봇은 사용하지 않았다.

## 5. 재현성·수치 불확실성

- 0.5 ms 최초/반복 2회/최종 수정본의 기록 time·phase·qpos·qvel·ctrl·flex vertices·actuator 출력은 **정확히 동일**했다.
- 0.5/0.25 ms의 관찰 종료 높이 차이는 **0.196667 mm**, rise 종료 차이는 **0.018939 mm**, 최대 관통 차이는 **0.003888 mm**였다.
- 기존 controller의 step 반올림 때문에 episode duration도 조금 다르다. 동일 의도의 시간 기반 명령이지 두 timestep의 이산 입력 배열이 같다는 뜻은 아니다.
- 두 timestep의 물리적 경향은 같지만 임의 허용 오차를 정하거나 수렴 완료를 선언하지 않았다. 목표 직전 수 µm와 단계 전환 수 ms의 차이는 특히 최종 기준 확정 전에 검토해야 한다.
- 저장 상태에서 NaN/Inf 없음, 누적 warning 0, 관찰 tetra 반전 0. geometry·체적 상세는 통상 10 ms 및 이벤트/단계 끝이므로 모든 중간 시각의 체적 극값을 증명하지 않는다. 목표/접촉/경고는 매 step, applied 최대 관통도 매 step 확인했다.
- 상세 계측과 병렬 검증 실행이 포함되므로 이번 wall time은 CPU 성능 벤치마크가 아니다. summary의 `wall_seconds`는 최종 NPZ 압축·저장 전까지의 시간이다.

## 6. 기록·오류 처리·테스트

각 run은 action/resolved scene config, 생성 XML과 hash, 모델 설정, 소스 hash·환경·호스트, 초기 상태, 최종 전체 integration state, `events.jsonl`, `metrics.csv`, `contacts.jsonl`, `trajectory.npz`, `summary.json`을 저장한다. directory 이름이 run-ID이며 기존 디렉터리는 거부한다. 난수는 사용하지 않는다.

`metrics`와 NPZ의 geometry는 현재 post-step 상태다. 적용된 force와 actuator 출력 시각은 `t−dt`로 따로 저장한다. force를 현재 scratch contact에 재연결하지 않는다. contacts의 `phase`는 **기록 당시 단계 문맥**이며 힘의 실제 적용 시각은 `time_force_s`로 해석한다. 예컨대 `done` snapshot의 힘은 직전 관찰 step에서 적용된 힘이다. 초기 snapshot에는 적용 force가 없으므로 JSON/CSV는 null/빈 값, NPZ는 `applied_force_valid=false`, force time −1을 사용한다.

고속 회귀 테스트는 최종 **10/10 통과**했다.

- 미도달·늦은 통과와 실제 hold의 구별, 유지 중 높이 상실, 접촉 부재 interval, 미확정 점수/null 유지.
- 기존 run 거부, 기록 roundtrip.
- 현재 geometry의 live state/warmstart 무변경, 회전된 table/radius clearance, 강체 fit.
- 접촉력 부호·world 변환과 constraint force 검산.
- physics 실행 전 오류 주입을 통한 numerical_invalid 저장.
- provenance 실패 시 execution_error 저장과 열린 파일 닫기.

독립 정적 리뷰에서 초기 provenance 쓰기가 try/finally 밖에 있던 오류 1건을 발견했다. 실패 테스트로 재현한 후 보호 구간으로 옮겼으며 전체 테스트와 7번째 실제 Lift로 검증했다. 성공 경로의 동역학은 바뀌지 않았다. 첫 버전은 `source_v1/`에 보존했다.

기존 Grasp/Push는 원본 코드·테스트를 격리 복사하여 **각 1개 실제 episode 테스트 통과**를 확인했다. 생성 모델과 CSV도 복사본 아래에 보존했다. 과거 전체 테스트 suite를 다시 실행했다고 보고하지 않는다.

## 7. 재사용과 실행

프로젝트 root에서 기존 환경으로 실행한다. 아래 예시는 **새 디렉터리**를 지정해야 한다.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/lift_task.py \
  --output validation/NEW_UNIQUE_LIFT_RUN
```

0.25 ms 비교는 `--dt 0.00025`를 추가한다. 재분석만 하려면 다음 명령을 사용한다. physics step은 실행하지 않는다.

```bash
/home/rllab/selective_probing_sim/.venv/bin/python -B \
  validation/lift_minimal_20261021T000451/analyze_validation.py
```

공통 관측·기록은 향후 Push/Insertion에 재사용할 수 있지만 현재 observer는 이 PiPER와 단일 3D flex 장면을 대상으로 한다. 다른 물체/접촉 차원/로봇으로 일반화한 프레임워크는 아니다.

## 8. 보존·완료 범위·다음 단계

원본 코드·데이터·이전 검증 자료의 작업 전 해시를 저장했다. 기존 기술 현황 문서에 검증된 사실만 추가하고, 원문 백업과 승인된 문서 diff를 별도로 남긴다. 연구 의사결정 문서는 변경하지 않는다. 원래 프로젝트에 Git 이력을 새로 만들거나 검증 디렉터리를 삭제하지 않고 신규 소스와 결과를 유지한다. 최종 검사: `verification.json`.

최소 실행 시스템은 완료했으며 실패 원인 분석이 가능한 기록을 확보했다. **실물 물리 검증과 최종 연구 평가 준비가 완료된 것은 아니다.** 특히 soft contact 관통, 상대 미끄러짐, 실제 gap/coupling, 부하에 따른 pad 자세 변화는 남아 있다. 접촉 경고가 없다는 사실이나 짧은 반복의 일치로 이를 유효한 실물 모델이라고 판단하지 않는다.

다음 최소 작업은 실물 pad·coupling·부하 추종·샘플 힘–변형 자료를 이용한 기준 확인, 실제 바닥 정의와 허용 오차·유지 판정의 승인, 그 기준에 따른 Lift 상태 전이 검토다. 그 뒤 필요할 때만 선택된 후보의 추가 timestep 검증이나 controller 변경을 제안한다. 성공률을 높이기 위한 임의 물성 조정이나 이번 범위를 넘는 데이터 수집은 하지 않았다.
