# PiPER + 3D flex 물리 진단 및 최소 수정 결과

상태: **승인된 소규모 진단 완료 / 측정 오류 수정 검증 / 연구용 물리 타당성은 미확정**.
작업 ID: `physics_20261017T222101`. Ubuntu simulation desktop, 기존 Python 3.12.3 / MuJoCo **3.13.0** 환경을 사용했다. 연구 의사결정은 기존 `docs/RESEARCH_DECISIONS.md`를 유지한다.

## 1. 범위와 보존

- 기존 프로젝트는 상위 Git 저장소가 아니므로 `baseline/minimal_scene/`와 `working/minimal_scene/`를 분리했다. **수정본은 working 아래에만 있다. 원래 minimal_scene 실행은 여전히 원래 코드다.** 수정본은 helper를 포함하므로 독립적으로 재사용할 수 있다.
- 원본 코드·설정·문서·실험 데이터·기존 GPU benchmark에서 선정한 **2,475개 파일**을 작업 전후 SHA256으로 비교했다. 변경 0개. 이전 GPU 전용 환경과 캐시는 해시 대상에서 제외했다. 로봇 자산은 원본을 참조하며 Menagerie Git 상태도 깨끗하다.
- 원래 MuJoCo 가상환경, 로봇 XML, 마찰, elasticity/damping, actuator gain/limit, integrator를 변경하지 않았다. 패키지 설치·GPU 실행·실물 장치 작업은 없었다.
- 기존 벤치마크의 REPORT/analysis/verification을 재사용했고 CPU/GPU 성능 벤치마크를 다시 하지 않았다. 이번 wall time에는 상세 계측·압축 저장 비용과 다른 검증 프로세스의 경합이 포함되므로 성능 비교값으로 쓰면 안 된다.
- 짧은 진단 22회 시도 중 21회 완료. 별도 기존 회귀 테스트의 episode 6회를 포함해 28회로 초기 상한 30회 내에서 종료했다. 실패 1회는 Push 측정 scratch 변수 위치 오류로 첫 capture에서 중단되어 physics step은 없었다. 해당 실패 기록을 보존하고 수정·재검증했다.
- 사용한 Grasp/Push는 **과거 개발 controller의 진단**이다. 최신 Lift/Push/Insertion 전체 구현, 성공 판정, Sobol 수집은 수행하지 않았다. Drag 테스트도 실행하지 않았다.

## 2. 좌표계와 측정 정의

책상은 `research_table` 충돌 box다. 현재 장면의 상면은 world z=**0.350 m**이며 시각적 모델 표면을 기준으로 삼지 않았다. 일반화된 측정은 정점을 테이블 local 좌표로 변환해 local z에서 box half-height를 뺀다. 테이블 footprint 안에 있는지도 별도로 기록했다.

- `node_bottom_m`: flex 정점 중심의 최소 상면 clearance.
- `collision_bottom_m`: 위 값에서 flex collision radius **0.300 mm**를 뺀 충돌 외피 clearance. 음수는 외피 겹침이다. 정점이 이미 테이블 아래이면 radius를 반영했을 때 더 깊어진다.
- contact `dist`: 엔진이 생성한 각 접촉 쌍의 signed distance. 정점 최저 높이와 동일한 지표가 아니다. 최대값은 table과 pad를 분리해 해석한다.
- 패드는 primary box `link7_collision_0`, `link8_collision_0`의 위치·자세를 기록했다. 박스 중심 높이를 패드 접촉면 높이로 해석하지 않았다. 두 패드 중심과 회전된 box support extents에서 closing-axis 방향 안쪽 간격을 계산했다. 접촉력 집계에는 두 손가락 각각의 collision_0/1을 모두 포함했다.
- 손목은 body `link6`. 물체 상대 위치는 **패드 중심 중점**을 원점으로, 손목 회전을 축으로 사용한다. 기존 world z 감소를 손목 local z 미끄러짐으로 바로 해석하면 틀린다. 실제 상대 이동은 주로 local x였다.
- 물체 중심은 vertex centroid이며 mass centroid도 따로 기록한다. 현재 정점 질량은 동일하다. 형상은 world AABB뿐 아니라 closing-axis 폭, 강체 회전을 제거한 폭, Kabsch RMS 잔차, tetra signed-volume ratio로 함께 관찰했다. 새 연구 점수 정의로 확정한 것은 아니다.

`mj_step` 직후 qpos/time은 갱신됐지만 `xpos`, `geom_xpos`, `flexvert_xpos`, contact geometry는 직전 단계에 대응하는 경우를 단일 slider 회귀 테스트와 실제 장면에서 확인했다. 기존 코드가 이들을 같은 시각으로 기록했다. 진단한 1 ms Grasp/압축에서 최대 정점 시점 차이는 **0.083631 mm**였다. 이 오류로 17 mm 하강을 설명할 수 없다.

수정은 scratch MjData에 `mj_copyData` 후 `mj_fwdPosition`으로 현재 geometry를 얻는다. 실제 integration state와 warmstart는 건드리지 않는다. 접촉력은 원래 MjData의 해당 step에서 적용된 힘을 사용해 `time_force_s=t−dt`, 갱신 geometry는 `time_state_s=t`로 구분한다. scratch geometry에 복사된 과거 solver force를 붙여 현재 접촉력이라고 부르지 않았다. 압축/Grasp CSV의 actuator 출력에도 별도 시각을 추가했다. 이 출력은 실물 보정 파지력이 아니다.

## 3. 발견한 원인과 적용한 수정

### A. 실제 수정: 시점이 섞인 측정과 Push 이벤트 관측

수정 파일은 `working/minimal_scene/`의 다음 네 개다.

1. `physics_measurements.py`: 원본을 바꾸지 않는 현재 geometry 관측, 회전된 테이블 clearance, 강체 fit.
2. `piper_integration_probe.py`: 현재 geometry로 CSV 및 최종 중심/폭 기록, actuator 출력 시각 구분.
3. `grasp_development.py`: 현재 geometry로 CSV 및 손목 최종 높이 기록, actuator 출력 시각 구분.
4. `push_development.py`: 현재 접촉 geometry로 접촉·해제 감지, CSV와 초기/최종 중심·손목 이동량의 시점 일치.

변경은 `*.py.patch`로 남겼다. `run_diagnostic.py`, `test_measurements.py`, `analyze_results.py`는 검증용 신규 도구다. 초기 XML 생성/IK는 원래 방식을 재사용했다. 접촉에 의존하는 Push 이벤트 시점 외의 행동 제어나 물리 설정을 바꾸지 않았다.

| 지표, 1 ms | 원래 기록 | 수정 후 기록 |
|---|---:|---:|
| Grasp lift 종료 바닥 높이 | 49.892805 mm | 49.913257 mm |
| Grasp hold 종료 바닥 높이 | 32.452139 mm | 32.410463 mm |
| Grasp hold 동안 바닥 감소 | 17.440666 mm | 17.502794 mm |
| Push 첫 접촉 시각 | 1.828 s | 1.827 s |
| Push 접촉 해제 시각 | 5.744 s | 5.742 s |
| Push 해제 후 관측 시간 | 0.300 s | 0.300 s |
| Push 이동 x | 66.651035 mm | 66.618904 mm |
| Push 목표 평면 오차 | 3.377646 mm | 3.407875 mm |

압축 및 Grasp는 수정 전후 같은 초기 qpos와 같은 입력이며, 저장한 qpos/ctrl/flex vertices가 **배열 단위 정확히 동일**하다. 측정만 수정했고 하강을 숨기지 않았다. Push는 접촉 기반 분기가 1~2 step 달라져 궤적 자체도 달라지므로 동역학 동일이라고 주장하지 않는다. 최신 세 episode 모두 summary와 해당 시점 진단 geometry의 일치를 별도로 assert했다.

### B. 테이블 아래 정점: 측정 착시만은 아님

1 ms 압축에서 정점 최저 clearance **−0.508355 mm**, 충돌 외피 최저 **−0.808355 mm**였다. 모든 물리 step에서 집계한 최대 contact 관통은 **1.058330 mm**이며, 이는 주로 pad 접촉이다. 10 ms 간격 contact별 기록의 table 최대는 **0.808083 mm**, finger7 최대는 **1.058252 mm**였다. 최대 관통을 모두 테이블 관통으로 부르던 해석을 분리했다.

손가락 접촉 없는 2초 settle의 마지막 약 0.5초에서 평균 table 지지력은 **0.294153 N**, 물체 무게는 **0.294300 N**, 평균 정점 clearance는 **−0.325733 mm**였다. 계속 테이블을 뚫고 추락하는 상황은 아니지만 soft contact 상태의 실제 겹침이 남는다. 이것이 실물 샘플에 허용 가능한 접촉 변형인지, 시뮬레이터 contact compliance가 과도한지는 아직 보정되지 않았다.

**확인된 설정 선택 문제:** `build_piper_scene.py`는 table과 pad geoms에 friction 선택 목적의 priority=1을 준다. flex priority는 0이다. 저장된 압축 상태를 forward 평가해 실제 접촉 파라미터를 확인했다.

| 접촉 파라미터 | flex에 지정된 값 | 실제 table/pad 접촉에서 선택된 값 |
|---|---|---|
| solref | 0.01, 1 | **0.02, 1** |
| solimp | 0.95, 0.99, 0.0001, 0.5, 2 | **0.9, 0.95, 0.001, 0.5, 2** |
| sliding friction | geom에서 선택 의도 | **0.5**, 의도대로 적용 |

즉 priority가 friction만 선택하는 것이 아니어서 flex의 접촉 softness가 그대로 적용된다고 볼 수 없다. `effective_contact_parameters.json`에 접촉별 증거를 저장했다. 더 부드러운 접촉이 관통에 기여하는 유력 요인이지만, **softness만 변경한 인과 실험은 하지 않았으므로 관통 전체의 단독 원인으로 확정하지 않는다.** solref/solimp를 강제로 바꾸면 접촉 모델의 물리적 의미가 달라진다. 결과 개선을 위한 임의 조정 대신 변경을 보류했다.

### C. Lift 하강: 팔/패드 이동과 상대 이동이 함께 존재

아래는 현재 시각으로 재측정한 1 ms Grasp의 lift 종료 → hold 종료다.

| 항목 | 변화 |
|---|---:|
| 손목 world z | −2.0089 mm |
| 두 primary pad 중심의 중점 world z | **−6.297576 mm** |
| 물체 중심 world z | **−17.710070 mm** |
| 물체 바닥 world z | **−17.502794 mm** |
| 손목 자세 변화 | 2.063268° |
| Kabsch 비강체 RMS | 0.471526 → 0.597188 mm |

`C=P+Rr`에서 P는 pad 중점, R은 손목 회전, r은 상대 중심이다. 중심 하강을 정확히 분해하면 **패드 병진 −6.297576 + 회전 lever 효과 +0.680095 + 물체 상대 이동 −12.092589 = −17.710070 mm**다. 바닥과 중심 변화의 차이 약 +0.2073 mm는 강체 fit의 회전 support 변화 +0.207933 mm와 비강체 바닥 잔차 변화 −0.000656 mm로 분해된다. 이 바닥 잔차 한 값이 모든 변형을 대표하지는 않지만, 해당 하강을 물체 압축만으로 설명할 수 없다는 근거다.

같은 최종 팔 명령을 무접촉으로 4초 유지하면 wrist z=432.562945 mm, pad 중점 z=416.496848 mm였다. **하중을 받았던 최종 관절 위치·속도를 초기 상태로 복사**하고 물체는 원래 테이블에 둔 별도 무접촉 진단에서는 wrist=432.551388 mm, pad=416.474308 mm로 회복했다. 원래 loaded hold 끝 wrist=430.926120 mm, pad=413.877004 mm보다 각각 약 **1.625/2.597 mm** 높다. 접촉 하중에 따른 자세 편차가 있으며 이력만으로 전부 설명하기 어렵다. 이 진단은 독립 episode의 초기 조건을 달리한 것이고, 원래 episode 도중 물체를 옮기지 않았다.

모든 로봇 body는 기존 `gravcomp=1`이다. 따라서 팔 자체 무게 미보상만을 원인으로 단정하면 안 된다. 외부 물체 하중, 유한 position servo, 기존 joint frictionloss=0.3 등이 있는 모델이며 실물 PiPER 부하 추종 특성과 동일한지는 미검증이다. gain/gravcomp를 변경하지 않았다.

파지 종료 시 양 손가락 normal force 합은 각각 **0.297872 / 0.296746 N**, 일부 접촉은 friction cone 한계에 도달했다. 순간 수직 지지력 **0.279596 N**, 마지막 0.5초 평균 **0.292060 N**으로 무게 0.294300 N 근처다. 유지 중 상대 이동 12.1 mm와 함께 보면 지속 미끄러짐/파지 여유 부족의 증거이며, 접촉이 계속 있다는 사실로 유지 성공을 선언할 수 없다. 순간 힘 부족을 유지 구간 전체의 일정한 힘 부족으로 해석하지 않는다. 투영 안쪽 pad gap도 명령 27 mm와 달리 lift 끝 28.281 → hold 끝 28.138 mm였다. 더 큰 마찰·gain·강성으로 결과를 맞추지 않았다.

## 4. Timestep 및 solver 민감도

elasticity를 유지한 기존 discrete integrator, Newton solver를 사용했다. 마찰·재료·gain은 고정했다. 압축과 Grasp는 원래 controller, Push는 현재 접촉 시점 수정 controller로 dt별 비교했다. 시간 기반 명령은 같은 의도이나 기존 controller의 step 반올림 때문에 Grasp episode 길이는 13.1470 / 13.1475 / 13.1470초로 최대 0.5 ms 다르다. 모든 dt에서 이산 입력 배열까지 같다는 뜻은 아니다.

| 지표 | 1 ms | 0.5 ms | 0.25 ms |
|---|---:|---:|---:|
| 압축 최대 applied contact 관통 | 1.058330 mm | 1.031556 mm | 1.028549 mm |
| 압축 hold 끝 정점 clearance | −0.325428 mm | −0.312258 mm | −0.310704 mm |
| Grasp lift 끝 바닥 높이 | 49.913257 mm | 49.950575 mm | 49.968682 mm |
| Grasp hold 끝 바닥 높이 | **32.410463 mm** | **38.793872 mm** | **39.074477 mm** |
| Grasp 최대 applied contact 관통 | 0.871733 mm | 0.859576 mm | 0.855713 mm |
| Push 최대 applied contact 관통 | 1.172305 mm | 1.167986 mm | 1.168064 mm |
| Push 마지막 정점 clearance | −0.333570 mm | −0.297355 mm | −0.286040 mm |

압축 최대 관통의 연속 refinement 차이는 0.026774 → 0.003007 mm로 감소하지만 관통 자체는 사라지지 않는다. Grasp hold 높이 차이는 **6.383409 → 0.280605 mm**로 줄었다. 0.25 ms에서도 lift 후 **10.894205 mm** 하강한다. 공통 기록 시각에서 fine 결과와 중심 z를 비교하면 1 ms RMS/max 차이 **0.724516/6.376120 mm**, 0.5 ms는 **0.033931/0.268049 mm**다. finer 결과와 가까워지는 경향은 있지만 임의의 오차 허용치를 확정하거나 수렴 완료를 선언하지 않았다. 원래 1 ms에서 파지 유지 정량 평가를 진행하기에는 민감도가 크다.

기본 Newton iterations=100, tolerance=1e−8을 200 / 1e−10으로 강화했다. Grasp hold 높이는 1 ms에서 **32.410463 → 32.327441 mm**(−0.083022 mm), 0.25 ms에서 **39.074477 → 38.969443 mm**(−0.105035 mm)였다. 강한 solver에서도 두 dt의 차이는 **6.642002 mm**로 남는다. 압축 최대 관통도 1.058330 → 1.053691 mm에 그쳤다. 기록한 최대 Newton 반복은 전체 조건에서 11회 이하라서 iteration cap 도달로 설명되지 않는다. 정확도 강화가 모든 접촉 상태를 동일하게 만든다는 뜻도 아니다. gradient/improvement는 기록했지만 엔진의 내부 정규화/종료 규칙과 무관한 절대 residual 허용치로 사용하지 않았다.

따라서 수치 민감성과 접촉 모델의 compliance/마찰 한계가 모두 남는다. timestep만 줄여 파지 문제를 해결했다고 판단하지 않는다. 현재 연구 기본 timestep을 일괄 변경하지 않았다.

## 5. 회귀 검증과 재현

- 측정 helper 단위 테스트 **3/3 통과**: post-step 현재 geometry와 원본/warmstart 보존, 회전된 table/radius clearance, 강체 회전을 변형으로 오인하지 않음. 구현 전 누락 함수로 실패한 뒤 구현 후 통과했다. 최종 로그 `measurement_tests_final.log`.
- 기존 압축/Grasp/Push 테스트 **8/8 통과**. 원래 shape penalty 및 미확정 Push score(None), 실제 접촉/해제, 4초 hold, 별도 fast-preview 유지 등을 확인했다. 로그 `regression.log`(74.215초). 이 테스트는 물리 보정 통과를 의미하지 않는다.
- 이후 최종 summary에 남은 stale geometry를 수정하고 **세 episode를 다시 실행**해 `analyze_results.py`에서 endpoint 일치/원본 유지/Grasp 동역학 동일/Push 0.3초 관측을 확인했다. 최종 `runs/{compression,grasp,push}_final/`가 사용할 수정본 결과다.
- 완료된 모든 진단에서 저장 상태 NaN/Inf 없음, 누적 solver warning=0, 관찰한 tetra 반전=0. 최악의 관찰된 volume ratio는 기존 Push 0.924998, 수정 Push 0.926279였다. geometry와 체적은 통상 10 ms 및 phase 끝에서 관찰했으므로 모든 중간 시점의 무반전을 증명하지는 않는다. applied 최대 관통은 모든 step에서 확인했다.
- 수정 Push의 관찰된 post-release 구간은 재접촉 0, 정점의 테이블 footprint 이탈 0. 연구용 tipping/off-table/성공 판정 전체를 구현한 것은 아니다.

가장 간단한 재분석(physics step 없음):

```bash
cd /home/rllab/selective_probing_minimal_sim
OPENBLAS_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B validation/physics_20261017T222101/analyze_results.py
```

수정본을 별도 검증에 재사용할 때는 이 폴더의 `run_diagnostic.py`와 `--source working`을 사용하며 **새로운 label**을 지정한다. 기존 run 폴더는 거부한다. CLI 기본은 baseline이므로 source를 생략하면 수정본이 실행되지 않는다. 예를 들어 `--task grasp --source working --dt 0.0005 --label NEW_UNIQUE_LABEL`이다. 이 보고서 작성 후 불필요한 재실행은 하지 않았다.

각 run은 설정 JSON, 실제 XML 및 hash, 초기 qpos, dt/solver, episode log, legacy CSV, diagnostics CSV, applied contact force/position CSV, qpos/qvel/ctrl/vertices/회전 배열, summary를 보존한다. controller는 난수를 쓰지 않는 결정적 실행이며 임의의 seed를 만들어 기재하지 않았다. 초기 상태·입력은 저장 배열로 추적한다. 초기 파일 중 reference_vertices가 없는 경우 최종 동일 궤적의 reference를 이용해 분석했다. 전체 provenance와 수치 집계는 `analysis.json`, 최종 보존 검사는 `verification.json`을 참조한다.

## 6. 남은 위험과 다음 단계

**진단 도구와 최소 측정 수정은 재사용 가능하지만, 안정적인 연구 Task 물리 기반이 완성됐다고 판정하지 않는다.** 특히 1 ms Grasp 결과의 수치 민감성, 미끄러짐, table/pad soft-contact 겹침, position servo와 실물 effort의 관계가 남아 있다. 경고가 없고 CPU/GPU가 비슷해도 물리 보정 증거가 되지 않는다. 이번 단일 대표 조건을 과거 전체 물성 범위나 실패 조건의 안전성으로 일반화할 수 없다.

다음의 작은 개발 단계는 **접촉 모델의 의도와 실물 기준을 정한 뒤 table/pad contact compliance를 명시·검증하는 작업**을 권장한다. geom priority가 선택하는 모든 contact 파라미터를 명시하는 설계와 영향 범위를 검토하고 승인받아야 한다. flex 지정값을 무조건 정답으로 간주하거나 외관상 관통이 작아지는 값을 선택해서는 안 된다. 실물 샘플의 하중–변형, pad 크기·자세·재료, PiPER 하중 추종/effort 보정 증거가 필요하다. 팔 controller 변경도 실물과의 관계를 확인한 뒤 별도 범위로 진행한다.

완료 기준은 실물 측정 해상도 및 Task 판정에 영향을 주는 최소 길이/시간 척도를 근거로 정하고, 승인된 기준 이하의 timestep·solver 민감도, 접촉 변형의 실물 타당성, 목표 높이 유지/상대 이동, 실제 해제 후 측정의 재현성을 확인하는 것이다. 이번에 임의의 mm/각도 합격선을 확정하지 않았다.

향후 Lift에는 현재 시각의 바닥/패드/상대 이동 및 shape diagnostics, Push에는 현재 접촉 기반 해제·0.3초 관측, Insertion에는 테이블/fixture local 표면 clearance·contact force 시각 분리·signed-volume 진단을 재사용할 수 있다. 미승인 slot 폭, effort 범위, prior, score 계수를 확정하지 않는다. 연구 의사결정과 C0/C1/C2 정보 장벽은 그대로 유지한다.
