# Insertion 최소 실행 시스템 — 2026-10-21

상태: **기하 gate·위치 서보 실행기·관측·기록 구현 및 제한 검증 완료. 실제 슬롯 진입/삽입은 미검증이며 준비 단계에서 중단됐다. 27mm 후보는 현재 명목 파지 경로에서 기하 간섭으로 차단됐다.**

## 1. 범위·환경·보존

기존 `/home/rllab/selective_probing_sim/.venv/bin/python`, MuJoCo **3.13.0** CPU를 유지했다. 패키지 설치, GPU, 대규모 실험, Sobol, 물성/servo/solver 튜닝을 하지 않았다. 기존 PiPER, 30mm 3D flex 블록과 넓은 Push 테이블 장면을 재사용했다. 질량 30g, E 10kPa, 기존 감쇠/마찰/그리퍼 gain 등 기존 개발 장면의 수치를 그대로 유지했다. 이 값들은 실물 교정이나 최종 연구 조건이 아니다.

컴파일된 원래 장면과 새 장면에서 기존 body/geom/flex/actuator/coupling/solver 설정을 대조했다. **고정 fixture geom 3개만 추가**됐으며, dt는 승인된 .5/.25ms 비교다. 기존 Lift/Push/Grasp와 공유 소스, 이전 validation/raw 결과는 보존했다. 프로젝트 root는 Git 저장소가 아니므로 798개 기존 파일의 해시와 독립 결과 폴더를 사용했다. 현황 문서만 요청대로 백업 후 갱신한다. 근거는 `analysis.json`, `verification.json`이다.

연구 원본에서 깊이15mm/삽입·닫힘 속도 목표 각10mm/s는 승인된 값이다. 이번 실행은 **현재 위치 서보 기준선**이며 effort 제어가 아니다. 27mm 슬롯과 .80H0 파지, 0° 진입 및 신규 fixture 값은 개발 조건으로만 사용했다. J_Insertion/research_success 및 최종 허용오차는 null/pending이다.

## 2. 새 코드와 기능

모두 `minimal_scene/`의 추가 파일이다. 원래 실행기나 공유 모듈은 수정하지 않았다.

| 파일 | 역할 |
|---|---|
| `insertion_geometry.py` | box world extent, 개구 내/외 깊이와 정렬 정의, 외곽 기반 넓은 간극 산출 |
| `insertion_scene.py` | 기존 scene builder 출력에 두 벽과 받침 추가 |
| `insertion_preflight.py` | 기존 solve_offset IK, 1mm 이하 명령 간격 FK 경로, 열린 접근/닫힘/닫힌 운반·삽입 충돌 gate |
| `insertion_observation.py` | 기존 PushObserver/FlexObserver 확장; 벽/받침/로봇-fixture 접촉과 힘·깊이·상대 이동 기록 |
| `insertion_task.py` | bounded 위치 서보 실행, 기하 차단, 준비 실패·접촉 상실·간섭·수치 오류 구분 |
| `config/insertion_development.json` | 기하 검사에서 산출된 42mm 넓은 슬롯 단일 개발 기준선 |
| `test_insertion_geometry.py`, `test_insertion_task.py`, `test_insertion_observation.py` | 기하·이벤트·실패 기록·접촉력 좌표계 테스트 |

기존 `build_piper_scene`, `push_development.solve_offset`, `PushObserver`, `FlexObserver`, `EpisodeLog`를 재사용했다. 이 폴더의 Python launcher와 오프라인 분석은 실행 예산 제한 및 증거 대조용이며 연구 데이터 수집 파이프라인이 아니다.

## 3. 기하 검사 — 새 실행기 작성 전 수행

### 실제 손가락 형상과 명목 파지

손가락마다 두 box collision geom이 있다. local halfsize는 **[12,15,2.5]mm**, **[15,15,2.5]mm**로, 전체 크기는 각각24×30×5mm와30×30×5mm다. 시각 mesh만으로 간섭을 판단하지 않았다. 현재 명목 파지(.80H0, 명령 gap27mm)에서 world 수직 반범위는 약13.900/16.873mm이다. 패드 최저점은 명목 물체 바닥보다 약9.600/10.642mm 높다.

따라서 이 상대 자세를 유지하며 물체 바닥을 입구 아래15mm로 내리면 손가락 최저점도 입구 아래로 내려간다. 물체가 그리퍼보다 아래로 미끄러지거나 변형되면 관계가 달라질 수 있으므로, 이 계산을 모든 가능한 파지 상태의 불가능성 증명으로 확대하지 않는다.

### Fixture 치수와 넓은 간극 근거

- 슬롯 좌표: world x=벽 길이, y=간극, z=상향. 입구 중심 **[.560,.0014,.385]m**.
- 벽 길이80mm, 두께5mm, 입구–받침 상면 깊이20mm. 받침 상면 z=.365m, 원래 테이블 상면 z=.350m.
- 목표 node-bottom z=.370m: 목표15mm 위치가 받침보다5mm 위여서 받침이 목표 깊이를 강제하지 않는다. collision radius .3mm는 별도 계산한다.
- 명목 손가락 전체 y 외곽은 슬롯 중심 대비 **[-18.4860,+18.5146]mm**. 중심 대칭 외곽에 **각 측2mm** 기하 여유를 더하고 위쪽1mm 단위로 반올림하여 **42mm**를 선택했다. 이는 개발 여유이지 검증된 물리 오차 허용치가 아니다.
- 슬롯 마찰 [.5,.005,.0001], solref [.02,1], solimp [.9,.95,.001,.5,2], priority1을 개발 fixture의 명시적 고정 설정으로 기록했다. 테이블 설정을 실시간 참조하거나 μ_table에 연동하지 않는다. 실제 접촉에서 어떤 조합이 적용되는지는 raw contact에 저장하도록 구현했지만 이번 native 실행은 슬롯에 도달하지 않았다.

| 기하 gate | 결과 |
|---|---|
| 42mm 넓은 슬롯 | 표본 경로 통과, 로봇–fixture 최소 거리 **+2.485423mm** |
| 27mm 후보 | 손가락–벽 충돌, 최소 signed distance **−4.985898mm** |
| IK 위치 잔차 | 최대0.004122mm |
| 잠정 파지 높이 .70/.75/.80/.85H0 | 같은 gap/방향의 명목 FK 경로 모두 좁은 슬롯 gate 실패; 겹침 약3.900–4.986mm |

열린 접근과 닫힘까지 포함한 최종 검사는 `geometry/final_gate.json`, 높이별 결과는 `geometry/provisional_height_checks.json`에 있다. 모든 기하 검사는 **physics step 0**이며 이상적인 명목 자세다. 연속 전체 경로나 실제 servo 추종/변형을 보장하지 않는다. 실제 실행에서도 로봇–fixture 접촉을 별도 감시한다.

**27mm 조건은 실행기 입구에서도 geometry_blocked/steps0으로 종료했다.** 충돌을 끄거나 그리퍼 형상·파지 방식·진입 방향을 바꾸지 않았다. 해당 고정 명목 파지 경로는 사용할 수 없으며, 다른 파지·fixture 설계의 가능성은 미검증이다.

## 4. 단계·깊이·종료 의미

구현된 경로는 `initial → initial_settle → approach → close → grasp_settle → transfer_up → transfer_over → insert → terminal_observe → done`이다. 입구 위5mm 명목 여유까지 상승, +90mm 수평 이동, 입구 아래15mm까지10mm/s 하강하도록 IK 경로를 생성한다. 닫힘은 gap 속도10mm/s, gap70→27mm로4.3초다. 종료 관측 .2초는 **명령 유지 상태의 개발용 기록**이며, 해제나 승인된 연구 평가 시간이 아니다. 자동 재파지·물체 재배치는 없다.

깊이는 다음을 구분한다.

- `leading_depth_m = mouth_z − min(node_z)`: 개구와 무관한 입구 평면 대비 최저점. 슬롯 밖 물체에도 양수가 될 수 있다.
- `collision_leading_depth_m`: 위 값+.3mm collision radius.
- `inside_leading_depth_m`: x/y 유한 개구 안에 radius 여유까지 포함해 들어오는 정점들의 최저점 기준. 그런 정점이 없으면 **null**이다.
- 개구 내부 정점 수/입구 아래 정점 수, 중심 x/y 정렬, lower-half 폭, best-fit 자세와 비강체 변형을 함께 기록한다. 내부 선단15mm crossing은 raw 사건이며 전체 삽입 성공 판정이 아니다. 단면 전체/부피 삽입률을 계산한 것으로 표현하지 않는다.

초기 파지 후 양쪽 접촉이 없으면 `bilateral_contact_not_established_raw`, 운반 중 전체 도구 접촉이 사라지면 `tool_contact_absent_raw`, 실제 로봇–fixture 접촉은 `robot_fixture_interference_raw`로 보수적으로 중단한다. **운반 중 한 손가락만 남는 경우는 계속 진행할 수 있으며 개별 접촉 수를 상세 표본에 기록한다.** 확정된 grasp-loss 시간/지속 임계값은 도입하지 않았다. 단일 raw 접촉 부재로 중단했다는 사실을 지속적 실물 파지 상실 판정과 구분한다.

## 5. 실제 실행 — 8회 / 상한8회

원래 좁은 슬롯에 배정된 native 검증을 넓은 슬롯 재현성·dt 검증으로 바꿨다. 좁은 조건은 명확한 gate 실패가 있어 충돌 경로를 물리 실행하지 않았다. 변경 근거는 PLAN.md에 기록했다.

| native episode | 횟수 | 결과 |
|---|---:|---|
| 넓은 슬롯 .5ms 초기/반복 | 3 | 모두 transfer_up에서 도구 접촉 소멸로 physical_stop |
| 넓은 슬롯 .25ms | 1 | 같은 준비 단계에서 physical_stop |
| 기존 Lift / Push | 각1 | 이전 궤적과 모든 저장 배열 완전히 동일 |
| 오류 기록·관측 정의 수정 후 넓은 슬롯 .5ms | 2 | 초기 .5ms와 모든 저장 궤적 배열 완전히 동일 |

합계 **8 native episodes**, 오류로 native 재시작한 사례는 없다. 마지막2회는 오류 기록 및 회전/기울기 정의 수정의 정상 경로 회귀 검증이다. 별도로 좁은 슬롯 실행기 gate 진입1회는0step이며8회에 포함하지 않는다. FK/접촉 질의 및 mock-step 단위 테스트도 native episode가 아니다. 반복은 Python이 실행했고 긴 로그는 파일에 보존했다.

최종 고유 단위 테스트 **38개 통과**: 기하6 + 실행기 계열24 + 관측 계열8. 이 중 Insertion17개, 기존 Lift/Push/공유21개다. 원본 Grasp를 다시 물리 실행하지 않았다.

## 6. 관측된 물리 결과

**넓은 슬롯도 실제 운반에 실패했다. 물체가 슬롯으로 이동한 결과는 없다.**

| 측정 | .5ms (최종 포함5회 동일) | .25ms |
|---|---:|---:|
| 중단 시각 | 6.160000s | 6.160250s |
| 파지 정착 후 명령 손목 상승 | 15.790000mm | 15.790000mm |
| 실제 손목 상승 | 15.770931mm | 15.775614mm |
| 실제 패드 중점 상승 | 19.075077mm | 19.082622mm |
| 물체 중심 상승 | 0.007371mm | 0.012862mm |
| 물체−패드 world z 상대 변화 | −19.067706mm | −19.069761mm |
| 종료 테이블 대비 node 바닥 | −0.261032mm | −0.226740mm |
| 종료 테이블 대비 collision 바닥 | −0.561032mm | −0.526740mm |
| 최대 applied 접촉 관통 | 1.011003mm | 0.996522mm |
| 최대 관측 변형 RMS | 0.606341mm | 0.602803mm |
| 실제 개구 내부 선단 깊이 | **null: 개구 밖** | **null: 개구 밖** |

0.5ms 종료 중심은 [.470552455,.001473075,.364521673]m로 슬롯 x=.56m에서 멀리 떨어져 있다. 전체 저장 프레임에서 개구 내부 정점0, 슬롯 접촉0, 로봇–fixture 접촉0이었다. 양쪽 접촉은 정착 단계에 존재했지만 상승 중 패드가 물체 위로 빠져나와 도구 접촉이 없어졌고, 물체는 테이블에 남았다. 손목은 명령 상승을 대체로 추종했다. 이 실행만으로 모든 원인을 마찰 또는 특정 compliance 하나로 단정하지 않는다.

명령27mm 대비 실제 파지 정착 패드 gap은28.162522mm였다(.25ms28.170657mm). 패드 자세/상대 이동 및 기존 contact/coupling 차이가 유지됐다. 종료 table support 표본은 .315367N, 무게는 .294300N이며 동적 단일 표본이다. actuator 출력은 교정된 실물 힘이 아니다.

슬롯 밖 물체의 입구 평면 기준 최저점은 **35.261032mm**였지만, 이것은 삽입 깊이가 아니다. 개구 내부 깊이는 null이며15mm 도달이나 성공을 선언하지 않았다.

0.25ms와 .5ms의 중단 시간 차이는0.25ms, 종료 node 바닥 차이는+.034293mm, 최대 관통 차이는−.014481mm다. **준비/파지 단계 민감도만 확인했으며 삽입 중 접촉의 timestep 수렴성은 측정하지 못했다.** solver 설정은 변경하지 않았다.

## 7. 검증된 것과 검증하지 못한 것

검증된 것:
- .5ms 반복3회와 수정 후2회, 총5회의 모든 저장 trajectory 배열이 정확히 일치했다.
- 기존 Lift/Push native trajectory가 각 이전 결과와 정확히 일치했다. Lift는 여전히 `target_not_reached`, 종료 바닥39.213644mm다. Push의 약1.168mm 관통도 해결된 것으로 취급하지 않는다.
- 실제 실행에 경고0, 관측된 tetra inversion0. force projection 잔차 최대3.39e-16N, 이산 momentum 진단 잔차 최대3.24e-5N(.5ms). 내부 좌표·기록 확인이며 실물 타당성 증명이 아니다.
- finite/시각, 요약값, initial/final state, raw 접촉·형상 배열, 모델·출처를 오프라인으로 대조했다. 벽 양쪽 접촉 분류는 고의 겹침을 준 **무적분 충돌 질의 단위 테스트**로 확인했다. 이것은 물리 삽입 성공 사례가 아니다.

미검증/한계:
- transfer_over / insert / terminal_observe / done은 코드·기하 경로가 있지만 native physics는 그 단계까지 도달하지 못했다. 슬롯 물체 접촉력·마찰과 실제 삽입 변형 기록의 동적 정확성, 성공 후 동작도 아직 검증되지 않았다.
- 기하 gate는 최대1mm 명목 경로 표본, 현재 fixed gap/높이/방향 기준이다. 변형·미끄러짐이나 실제 servo 오차를 보장하지 않는다. 임의 방향·파지에 대한 전역 불가능성 증명은 아니다.
- 원래4×4×4 격자와30mm 블록은 nominal 간격10mm로, 작은 모서리/공차를 정확히 표현한다는 근거가 없다. 깊이는 node 관측이며 전체 면/부피 판정이 아니다. 격자를 임의 변경하지 않았다.
- 상세 힘·변형은10ms와 이벤트/경계의 표본 기록이다. 모든 step의 inversion/변형을 검증한 것은 아니다. 실제 contact/frame/solref/solimp 기록은 applied t−dt, current 형상/접촉 판정은t이다.
- 슬롯 fixture의 재질·접촉·모서리와 실물 힘/변형을 교정할 데이터가 없다. E를 k_eff로 해석하거나 이번 실패를 강성 민감도 결론으로 쓰지 않는다.
- 향후 다른 크기/형상에는 현재30mm 가정의 기하/path helper를 재검증해야 한다. 이번 승인 범위는 고정 형상 단일 조건이다.

## 8. 발견한 구현 오류와 수정

1. 초기 FK gate가 닫힌 gap만 검사했다. 열린 접근이 빠지는 조건을 mock 거리 테스트로 재현하고 열린 접근·25표본 닫힘 검사를 추가했다. 첫 native 실행 전에 수정했다.
2. 독립 검토에서 비유한 시각/최종 상태 archive 오류가 실패 요약 기록을 방해할 수 있음을 발견했다. NaN clock 및 archive 실패 테스트 RED 후 finite 검사/JSON-safe timestamp, archival 예외 기록을 추가해 GREEN을 확인했다.
3. 로봇–fixture force record에 contact frame/robot side가 빠져 있었다. 변환 단위 테스트 RED 후 frame/side 출처를 추가했다. 실제 해당 접촉은 없었으므로 native 사례를 검증했다고 주장하지 않는다.
4. 직접 실행용 unittest.main 위치 때문에 뒤에 정의된 테스트가 빠질 수 있었다. 실제 직접 실행의 누락 개수를 확인하고 main guard를 파일 끝으로 이동했다. 최종 discovery38개 통과.

5. 전체 회전각을 수직 기울기라고 표기한 관측 정의를 수정했다. 순수 yaw에서 수직 기울기0/full rotation90° 테스트 RED→GREEN. 마지막 실행은 두 값을 별도 열로 저장한다. 이전 원시 기록은 보존했으며, 이전 `object_tilt_from_initial_rad` 열은 실제로 전체 회전각이므로 기울기로 사용하지 않는다. 모든 실행의 object_fit_R로 재계산할 수 있다.

원본 연구 코드/물성 문제를 임의 수정하지 않았다. source_v1/source_final/source_verified와 run별 source hash로 수정 전후를 구별했다. 독립 정적 검토1회만 수행했고 검토자는 파일 변경이나 simulation을 실행하지 않았다.

## 9. 다음 단계와 승인 경계

현재 시스템은 기하 차단·준비 실패·수치 오류를 연구 점수와 분리하여 기록하는 기반이다. 물성별 비교 전에 **실제 운반 가능한 파지 상태와 슬롯/손가락 간섭 문제를 해결할 설계가 필요하다.**

- 같은 위치 서보 기준선의 상부 파지에서 하중·접촉영역·패드 자세·상대 이동을 추가 진단할 수 있다. 성공을 위해 마찰/gain을 올리는 방식은 채택하지 않았다.
- 27mm 목표 구조를 유지하려면 손가락 회피 fixture, 파지 방식, 그리퍼 형상 또는 접근 방향의 변경 후보를 비교해야 한다. 이는 핵심 조건 변경이므로 **추가 승인 전 실행하지 않는다**.
- effort 제어 의미·범위와 실제 보정도 별도 과제다. 현재 위치 명령을 effort로 표기하지 않았다.
- fixture scene, 슬롯 좌표/접촉 분류, 깊이 유효성, IK gate, raw 실패 기록과 provenance는 후속 검증에서 재사용할 수 있다. 파지/geometry gate가 해결되기 전 Sobol은 시작하지 않는다.

재현 명령(출력 경로는 반드시 새 경로):

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/insertion_task.py --output validation/NEW_INSERTION_RUN --dt .0005
```

기본42mm는 현재 physical_stop을 재현한다. `--gap .027`은0step geometry_blocked를 재현한다. 이 명령들은 새로운 실행이므로 이번 검증 예산 종료 후 자동 추가 실행하지 않았다.

근거 파일: `geometry/`, `all_executions.json`, `analysis.json`, `verification.json`, `REVIEW.md`, `tests_final_*.log`, 각 실행의 action/model/provenance/XML/events/metrics/trajectory/contacts/state/summary. 폴더의 시각은 UTC, 문서 날짜는 KST다.
