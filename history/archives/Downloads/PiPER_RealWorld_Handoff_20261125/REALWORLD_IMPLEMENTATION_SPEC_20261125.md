# PiPER 실물 C0/C1/C2 실행 설계 초안 — 2026-11-25

**상태: 설계 초안 / 미승인 세부값 / 코드 미구현 / 실물 검증 없음.** 이 문서는 구체적인 실행 동작과 인터페이스를 정하기 위한 작업 항목이며, 로봇 작동 권한 자체를 부여하지 않는다. 최신 연구결정 및 상태는 `REALWORLD_HANDOFF_20261125.md` 참조.

## 1. 공통 상태 기계 (모든 C조건)
`IDLE -> PREFLIGHT -> CAMERA_ACQUIRE -> OBJECT_LOCALIZE -> ALIGN_VERIFY -> APPROACH -> [PROBE_C1|PROBE_C2|SKIP_C0] -> PROPERTY_VALIDATE -> ACTION_SELECT -> TASK_READY -> TASK_EXECUTE -> TASK_EVALUATE -> RESET -> DONE`

각 단계에서 timeout, missing feedback, calibration invalid, workspace/clearance violation, out-of-range/NaN, object loss, emergency stop이 발생하면 안전 중단 상태로 전이하고 오류와 시점을 기록한다. 정확한 수치 경계값은 실제 캘리브레이션 결과와 제조사 제한을 바탕으로 확정한다. C0은 PROBE 생략; Property Validate는 빈 입력만 검증하며 물성 참값 불허.

## 2. D435i 공통 정렬 설계
입력: 캘리브레이션된 RGB-D, camera intrinsics, T_base_camera, 로봇 현재 TCP/관절 상태, 작업대 평면 및 물체 세그먼트. 출력: 물체 중심 pose, width W/height H, 유효 confidence, base-frame 접근 target.
- 이미지 획득 → 깊이·평면 검사 → 물체 마스크/3D 중심 및 크기 추정 → base frame 변환 → Lift/Push별 접근 경로 생성 → 위치·각도·높이 허용오차 만족 시에만 Task 진입.
- 카메라 외부파라미터가 없으면 base frame 목표를 추정값으로 대신하지 않는다.
- 접근은 물체와 최초 접촉 전의 공통 준비 단계; T_probe에 미포함.
- D435i 객체 크기/자세는 정렬 목적으로 모든 C조건에 허용하며, 해당 정보로 질량/강성/마찰을 추정하여 C0/C2에 몰래 제공하지 않는다.

## 3. 물성 Probing 후보와 필수 계측 게이트
| 물성 | 단계별 동작 후보 | 필요 관측량 | 실물 구현 전 확인 |
|---|---|---|---|
| m | 파지→짧은 안전 상승→정지 및 자세별 effort 취득→모델/보정 추정 | 관절 토크 또는 effort, 관절 위치, 그리퍼 유지, 중력 방향 | effort 측정인지 명령인지, 토크 보정, 무부하 baseline, 가속도 영향 |
| k_eff | 접촉 탐지→단계별 작은 압축→힘/변위 샘플→기울기 추정→release | 실제 접촉력·그리퍼 위치/변위, 물체 양면 접촉 | 실측 힘 가능 여부, 장치 강성 보정, 가역 안전 범위 |
| μ_table,eff | 물체를 테이블에 둔 채 일정 수평 힘/속도 접촉→시작 미끄럼/정상력 파악→추정 | 접선 힘과 법선 힘 또는 검증된 대체 센서 | 실제 힘 측정 기능과 모델 일치, 정지/운동 마찰 구분, 테이블 조건 |

센서가 없다면 추정값을 조작하거나 oracle 참값으로 대체하지 않는다. 가능한 보조 센서/식별 동작을 검토한 뒤 연구자에게 선택지를 제시한다.

## 4. 조건별 순서와 정보 제한
- C0: 카메라 정렬 → probing 생략 (T_probe=0) → 무정보 선택기 → Lift/Push.
- C1: 카메라 정렬 → 질량·강성·마찰 모두 추정 → 3개 유효한 결과가 준비된 후 행동 선택. 상호간 간섭/안전성 때문에 순서는 실측 하드웨어 확인 후 결정; 필요하면 매 단계 reset과 재정렬.
- Lift C2: 카메라 정렬 → 질량 추정만 → 1개 물성 결과로 행동 선택.
- Push C2: 카메라 정렬 → 테이블 마찰 추정만 → 1개 물성 결과로 행동 선택.
- 모든 조건: 같은 물체·초기상태 목표, 동일한 MLP/최적화 설정, 물성 미측정값 추론 금지. 특정 probing을 위해 사전 물성 탐지가 필수라면 **정보 장벽과 실행 가능성** 문제로 표시.

## 5. 물리 단위 및 API 계약 (실제 파일 확인 후 확정)
예상 입력: `{task: "lift"|"push", condition: "C0"|"C1"|"C2", estimates: {mass_kg?, k_eff_N_per_mm?, mu_table?}, seed}`. **실제 selector_adapter.py의 key는 코드에서 확인해야 함**; 예전 CLI 예시 Push C2 `{"mu_table":0.55}`가 관찰됨. 신규 스키마를 임의로 구현해 기존 모델과 불일치시키지 않는다.

출력: 정규화 행동, 물리단위 행동, 예측 기대 J, 모델/최적화 설정 fingerprint. 실물 구동층에서 Lift (F_total[N], h/H, a[m/s²]), Push (v[m/s], h/H, offset/W)로 변환하되 힘 측정/장치 명령/관절 한계 확인 후 실행.

## 6. Probing/Task 로그 스키마 (제안)
`run_id,task,condition,object_id,initial_alignment_pose,alignment_error,calibration_id,estimate_keys,estimate_values,estimate_uncertainty,probe_first_contact_time,probe_result_ready_time,T_probe,action_normalized,action_physical,commanded_trajectory,measured_trajectory,mlp_expected_J,real_task_J,physical_success_if_defined,error_type,error_phase,abort_reason,model_hash,software_revision,raw_sensor_log_uri`.

## 7. 단계별 사용자 승인 대기 항목
1. 카메라 부착 형태 및 카메라–베이스 보정 방법, 객체 검출 방식.
2. 실제 force/effort 관측의 존재와 정확도; 그리퍼 접촉력/테이블 마찰 추정의 물리적 가능성.
3. Probing 물성별 접촉 동작/순서/최대 압축·힘·속도/복귀 조건.
4. 초기 정렬 허용오차 및 재시도/실패 기준.
5. 실물 Task J 측정 방법·성공 판정/메시 반전과 실제 물리적 실패의 대응.
6. 사용자 입회 하에서의 PiPER 연결·저위험 단일 동작 허용 시점.

## 8. Codex 첫 업무 (실물 노트북)
코드·센서/토픽·모델 파일 목록을 읽기 전용 점검하여 [이미 동작 검증]/[설치 확인]/[미구현]/[보류]를 분리 보고. 이어 각 요소별 최소 구현 순서와 필요한 사용자 하드웨어 점검 절차를 작성. **읽기 전용 단계에서는 모션 publish, CAN 활성화, MuJoCo 실행, 설치/코드 변경 금지.**
