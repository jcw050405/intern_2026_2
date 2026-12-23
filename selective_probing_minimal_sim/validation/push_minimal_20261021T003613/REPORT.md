# Push 최소 실행 시스템 구현·검증 결과 — 2026-10-21

상태: **개발용 실행·관측·기록 구현 및 제한된 회귀 검증 완료. 실물 물리 정확성과 최종 연구 평가는 미검증.**

## 범위와 보존

기존 CPU MuJoCo **3.13.0** 환경을 사용했다. PiPER, 3D flex 질량·강성·감쇠, 접촉 마찰·compliance, actuator gain/한계와 기존 연구 코드를 바꾸지 않았다. 기존 Push의 넓은 테이블 장면과 IK/궤적을 재사용했다. 컴파일된 새 장면과 원래 Push 장면의 질량/관성, geom 크기·마찰·solref/solimp/priority·충돌 비트, flex, coupling, actuator, solver/integrator 설정을 비교하여 동일함을 확인했다. timestep만 승인된 0.5/0.25ms로 선택했다. 원본 파일 보존 검증은 `verification.json`에 기록한다.

GPU, Drag 복구, Sobol, 물성 조정, 성공률 최적화는 수행하지 않았다. **70mm와 해제 후 0.3초는 개발 조건**이다. 최종 위치 허용오차, tipping/off-table 연구 판정, Q_pos/J_Push/research_success는 확정하지 않았으며 결과에는 null로 남긴다. Lift의 유지 중 하강도 미해결이다.

## 추가한 파일과 재사용

- `minimal_scene/push_task.py`: 고유 출력 폴더, 고정된 초기 상태와 명령, 단계 전환, 매 step 실제 접촉 이벤트, 해제 시계, 오류 분류 및 개발 결과 요약. 기존 `push_development.solve_offset`/scene builder를 재사용한다.
- `minimal_scene/push_observation.py`: 기존 `sim_observation.FlexObserver`를 확장하는 얇은 어댑터. 양쪽 손가락뿐 아니라 body 계층을 통해 전체 도구, 다른 로봇 부위, 테이블, 기타 접촉을 분리한다. 기존 `EpisodeLog` 기록 형식을 그대로 사용한다.
- `minimal_scene/config/push_task_development.json`: 단일 개발 물성/행동 조건. 기존 scene config 참조.
- `minimal_scene/test_push_task.py`, `test_push_observation.py`: 접촉 없음, 실제 해제, 다른 로봇 접촉, 조기 접촉 상실, 재접촉, 실패 기록, 접촉력 벡터/분류와 설정 검증.
- 이 폴더의 `run_validation.py` / `analyze_validation.py`: 6회 제한 실행과 **시뮬레이션을 재실행하지 않는** 결과 검증. 대규모 실험 파이프라인이 아니다.

원래 `push_development.py`, `grasp_development.py`, `lift_task.py`, `sim_observation.py`, `episode_log.py`는 수정하지 않았다. 전체 프로젝트는 Git 저장소가 아니므로 원본 해시 목록과 독립 출력 폴더를 사용했다. 기존 dirty 작업을 초기화하거나 저장소를 생성하지 않았다.

## 실행과 종료 의미

`initial → settle → approach → push → release → post_release → done`. 초기 정착은 0.5초, 접근은 실제 도구–flex 접촉까지 유한 거리, 밀기는 첫 접촉의 **명령 좌표**에서 70mm, 후퇴는 전체 로봇–물체 접촉이 사라질 때까지 제한 거리다. 그 뒤 마지막 명령을 유지하며 정확히 0.3초 관측한다. 물체 목표는 **정착된 물체 중심 +70mm**이며 로봇 명령 거리와 다르다.

접촉 없음/해제 없음도 물리적 실패로 정상 종료한다. 밀기 중 전체 로봇 접촉이 먼저 끊기면 남은 밀기 명령을 중단하고 그 실제 해제부터 관측한다. 계획 거리와 실제 실행 거리를 분리한다. 해제 후 재접촉하면 최초 해제 시계는 유지하면서 유효한 해제 후 측정에서 제외한다. 다른 로봇 부위가 물체를 건드려도 별도 flag와 무효화 사유를 남긴다. `observation_completed`는 프로토콜 완료를 뜻하며 연구 성공이 아니다.

NaN/Inf, 비단조 시뮬레이션 시계, MuJoCo 경고 및 관측된 뒤집힌 tetrahedron은 `numerical_invalid`, 일반 구현 오류는 `execution_error`로 분리한다. 물리적 미끄러짐/목표 오차는 수치 오류로 분류하지 않는다. 알려진 실패 분기들은 단위 테스트로 검증했으며, 별도 물성 변경으로 실패 사례를 인위적으로 생성하지 않았다.

## 기록 정의와 데이터

각 실행에 action/scene config, XML, 모델 설정, 소스·로봇 해시/버전/실행 ID, initial/final integration state, summary, events.jsonl, metrics.csv, trajectory.npz, contacts.jsonl을 저장했다. 상태/접촉 여부와 이벤트는 매 물리 step 판정하고, 상세 프레임은 10ms와 접촉 변경·단계 경계에서 저장한다. **접촉력 전체의 매 step 원시 덤프는 아니다.**

- 현재 형상과 접촉 유무: `time_state_s=t`, 별도 scratch `mj_forward` 결과. raw contact의 dist<=0, exclude==0을 사용한다. 최초 접촉은 이 기하학적 기준이며 최초 양의 힘 시각과 같다고 가정하지 않는다.
- 실제 적용된 접촉력/actuator 출력: 직전 적분 step의 `time_force_s=t-dt`를 명시한다. MuJoCo local contact frame을 flex 측에 작용하는 world force로 변환한다. 첫 프레임의 힘은 유효하지 않음을 명시한다. 두 시각을 같은 시각의 상태로 오해하지 않는다.
- 실제 테이블 표면 대비 정점 최저 높이, collision radius를 포함한 바닥, 강체 best-fit 물체 자세, 고유 변형 RMS·tetra volume/inversion, 테이블 footprint, 패드/손목 위치·자세, qpos/qvel/ctrl/actuator 출력, 상대 위치, 테이블/도구/다른 로봇 접촉·normal/tangent 힘·마찰 파라미터를 기록한다. 변형 물체의 best-fit 자세는 고유한 강체 자세나 tipping 연구 판정이 아니다.
- 해제 위치는 **실제 모든 로봇 접촉 소멸 step**의 물체 중심이다. 최종 위치와의 차이를 부호 있는 추가 이동으로 저장한다. 단순한 명령 후퇴 시작 시각을 해제로 쓰지 않는다.

## 실제 검증 실행: 총 6회 / 초기 상한 8회

| 실행 | 횟수 | 결과 |
|---|---:|---|
| 새 Push 0.5ms | 3 | 전 단계 완료, 기록된 모든 trajectory 배열 완전히 동일 |
| 새 Push 0.25ms | 1 | 전 단계 완료, timestep 비교 |
| 기존 Lift 실행기 | 1 | 이전 최종 0.5ms trajectory와 모든 배열 완전히 동일 |
| 기존 Push 원본 회귀 테스트 | 1 | 원본 코드 사본에서 통과, 출력은 독립 폴더 |

반복 실행은 Python subprocess launcher가 수행했다. 오류 재실행은 없었다. 단위 테스트의 mock step/상태 계산은 native episode가 아니며 위 6회와 별도다. 최종 빠른 단위/회귀 테스트 **21개 통과**(실행기 16, 관측 5), 기존 Push native 회귀 테스트 1개 통과. 새 Push 4회 모두 경고 0, 기록된 tetra inversion 0, 테이블 밖 정점 최대 0, 다른 로봇–물체/로봇–테이블 접촉 관측 0이었다. 이것만으로 물리적 타당성이 입증되지는 않는다.

## 측정 결과

| 측정 | 0.5ms (3회 동일) | 0.25ms |
|---|---:|---:|
| 계획/실행 명령 거리 | 70 / 70mm | 70 / 70mm |
| 실제 손목 push 구간 이동 | 70.142489mm | 70.140662mm |
| 물체 실제 순이동 Δx | 66.545739mm | 66.564677mm |
| 물체 순이동 Δy | -0.321676mm | -0.316649mm |
| 최종 평면 목표 오차 | 3.469206mm | 3.449886mm |
| 최초 실제 도구 접촉 | 1.826000s | 1.826750s |
| 실제 로봇 접촉 해제 | 5.743500s | 5.743750s |
| 해제 후 관측 | 0.300000s | 0.300000s |
| 해제 후 Δx | -0.005980mm | +0.001201mm |
| 해제 후 Δy | -0.000060mm | +0.007117mm |
| 최대 applied contact 관통 | 1.167986mm | 1.168064mm |

0.5ms 단계 종료: settle 0.5s, approach 1.826s, push 5.326s, release 5.7435s, post_release/done 6.0435s. Push 중 조기 접촉 상실, 해제 후 재접촉은 관측되지 않았다. 최초 접촉 이벤트/실제 release의 raw contact count와 단계 기록을 대조했다. 해제 후 모든 저장 프레임의 로봇 접촉은 0이다.

세 번의 0.5ms 실행은 시간·phase·qpos·qvel·ctrl·물체 정점·패드·손목·힘 관련 배열이 모두 정확히 일치했다. 첫 실행 뒤 추가한 설정/경고 guard도 정상 궤적을 바꾸지 않았다. 원본 Push 1ms 회귀는 66.651035mm 이동/3.377646mm 오차였다. **서로 다른 dt 및 기존 stale-contact 검출 기준의 차이가 있으므로 새 구현 전후 동등성 수치로 사용하지 않는다.**

0.25ms−0.5ms 순이동 차이는 Δx **+0.018937mm**, 평면 오차 **-0.019320mm**. 최종 중심 차이는 x +0.026297mm, y +0.002969mm, z +0.005339mm이며 정착 기준 자체가 dt에 따라 달라 순이동 차이와 다르다. 최초 접촉은 0.75ms, 해제는 0.25ms 달랐다. 두 dt에서 결과 민감도가 작게 관측됐지만 정식 허용오차, 수렴 차수 또는 실물 정확성을 확정하지 않는다.

## 물리적 해석과 남은 한계

0.5ms에서 push 상세 표본의 도구 평균 x 힘은 +0.139878N, 테이블 평균 x 힘은 -0.139637N이었다. 두 힘은 대부분 상쇄되며 단순히 손목 명령과 물체가 같은 거리를 움직이지 않는 것을 수치 실패로 판단할 수 없다. 해제 후 평균 테이블 z 지지력은 0.293835N, 중력 하중은 0.294300N이다. 실제 contact sliding μ는 도구와 테이블 모두 0.5였고 변경하지 않았다. 이 값들은 표본 평균이며 실물 힘 교정값이 아니다.

- force projection 잔차 최대 2.80e-16N, 기록된 이산 momentum 진단 잔차 최대 3.00e-5N. 좌표/기록 내부 일관성 확인이며 실물 일치 증명이 아니다.
- 관측 변형 RMS 최대 0.488000mm. collision 바닥 최저는 테이블 표면 대비 -0.816537mm였다. 전체 접촉 최대 관통 1.167986mm는 테이블 바닥 지표와 다른 지표다. soft contact/compliance를 유지했으므로 관통을 없앴다고 보고하지 않는다. 현재 연구에서 허용할 수 있는지는 미확정이다.
- 내부 solver 경고나 sampled inversion이 없더라도 접촉 물리 정확성은 미검증이다. 모든 step의 deformation 상세/inversion을 저장·검사한 것은 아니다.
- 단일 물성·행동 조건만 검증했다. 무접촉/해제 없음/조기 상실/재접촉 실패 분기는 단위 테스트 검증이며 native simulation으로 전부 재현한 것은 아니다.
- 기존 Lift 회귀 결과는 `target_not_reached`, 종료 바닥 39.213644mm로 이전과 같았다. 목표 후 하강/파지 유지 문제가 해결된 것으로 간주하지 않는다.
- 실물 테이블/패드 마찰, contact compliance, 접촉 위치 및 변형 계측이 없어 실물 정확성과 외적 타당성은 검증할 수 없다. 최종 연구 성공 기준을 임의로 추가하지 않았다.

## 발견한 코드 문제와 수정

새 개발 설정 validator가 양수인 임의의 목표/관측 시간을 허용한다는 독립 검토 지적을 테스트로 재현했다. 승인된 70mm/0.3s 개발 프로토콜을 명시적으로 검사하도록 수정했다. 매우 짧은 관측 시간이 0 step으로 반올림되어 유효한 결과처럼 보일 가능성을 막는다.

추가로 solver 경고 상태에서 상세 힘 직렬화가 먼저 실패하면 `execution_error`로 분류될 수 있음을 mock 테스트로 재현했다. 경고를 상세 기록보다 먼저 검사해 `numerical_invalid`로 분리했다. RED 로그에 3개 assertion 실패(설정 2 subtest, 경고 1), 수정 후 21개 모두 통과했다. 기존 연구/모델 오류를 근거 없이 수정하지 않았다. 최초 source_v1 스냅샷과 각 실행 source hash로 수정 시점을 보존했다.

## 다음 개발 및 실행법

Insertion에서 공통 observation/logger, body 계층 접촉 분류, 상태/적용힘 시각 분리, 단계별 provenance, 수치 실패 분류와 유효 측정 구분을 재사용할 수 있다. fixture/slot 형상, 접근·삽입 동작과 평가 기준은 별도 승인 범위이며 이번에 구현하지 않았다. 접촉 보정과 실물 교정은 별도의 검증 과제로 남긴다.

새 단일 Push 실행 예시(반드시 존재하지 않는 출력 경로 사용):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/push_task.py --output validation/NEW_UNIQUE_PUSH_RUN --dt 0.0005
```

근거: `executions.json`, `analysis.json`, `verification.json`, `tests_final_task.log`, `tests_final_observation.log`, `legacy_push.log`, 각 실행의 원시 기록. wall time은 병렬 검증 및 기록 비용을 포함하므로 이 작업을 CPU 성능 벤치마크로 해석하지 않는다.
