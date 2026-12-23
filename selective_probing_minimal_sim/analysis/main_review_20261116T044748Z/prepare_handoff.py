"""Prepare the one requested new Markdown and additive updates to existing docs."""
from pathlib import Path
import json,datetime,hashlib
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
s=json.loads((OUT/'lift_sobol.json').read_text())
v=json.loads((OUT/'viewer_selection.json').read_text())
status=json.loads((OUT/'stopped_collection_status.json').read_text())
missing=json.loads((OUT/'push_missing_block_structure.json').read_text())
COL='data_collection/saltelli_main_20261115T052708Z'
AN=str(OUT.relative_to(ROOT))
files=['AGENTS.md','docs/RESEARCH_DECISIONS.md','docs/SIMULATION_TECHNICAL_STATUS.md',
       'docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md','docs/CHAT_HANDOFF_LATEST.md']
backup={f:(ROOT/f).read_text() for f in files}
with (OUT/'documentation_before.json').open('x') as f:json.dump(backup,f,ensure_ascii=False,indent=2)
newfile=ROOT/'docs/CHAT_HANDOFF_20261116.md'
assert not newfile.exists()
labels={'mass_kg':'질량 m','keff_N_mm':'목표 유효 강성 k_eff','mu_table':'테이블 마찰 μ','grip_force_N':'파지 정상력 합','height_ratio':'파지 높이/H','acceleration_m_s2':'상승 가속도'}

def fmt(x):
 return f'{x:.6g}'

def ci(a):return '['+', '.join(fmt(x) for x in a)+']'

def soboltable():
 lines=['| 변수 | S1 | S1 95% CI | ST | ST 95% CI |','|---|---:|---|---:|---|']
 for r in s['estimates']:lines.append(f"| {labels[r['variable']]} | {fmt(r['S1'])} | {ci(r['S1_CI95'])} | {fmt(r['ST'])} | {ci(r['ST_CI95'])} |")
 return '\n'.join(lines)

counts='''| Task | 계획 | 종료 | 실행 중 | 대기 | 유효 J | J=1 | J=0 | 부분 점수 | J=null |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Lift | 1024 | 1024 | 0 | 0 | 1024 | 321 | 690 | 13 | 0 |
| Push | 1024 | 1024 | 0 | 0 | 814 | 0 | 0 | 814 | 210 |
| Insertion | 1024 | 674 | 0 | 350 | 590 | 0 | 587 | 3 | 84 |
| 합계 | 3072 | 2722 | 0 | 350 | 2428 | 321 | 1277 | 830 | 294 |'''
errors='''| Push null 유형 | 개수 | 확인된 단계·원인 |
|---|---:|---|
| IK 오류 | 0 | 해당 없음 |
| numerical_invalid | 88 | push 87, release 1; `Observed tetrahedron inversion` |
| robot_environment_contact | 89 | push 단계의 실제 로봇–환경 접촉 안전 조건 |
| release_not_observed | 33 | post_release 32, release 1; 제한 시간 내 연속 비접촉 0.3초 확보 실패 |
| 기타 오류 | 0 | 해당 없음 |'''
followup='''**[후속 제안·실행 미승인]** Push의 210개 ID/원래 입력을 고정한 채 오류별 해결안을 작성해 사용자 승인을 먼저 받는다. 동일 Task 정의·접촉 물리·수치 설정을 보존하는 실행상의 수정으로 해결할 수 있는 경우에만 별도 후속 버전에서 해당 210개를 재시도하고 원본을 보존한다. 기존 814개와 새 결과의 통합은 source/config 차이와 물리적 동등성 검증을 거친 명시적 채택이 필요하다. 제어 경로·물리·solver·점수/안전 중단 의미를 변경해야 한다면 기존 814개와 섞지 말고 승인 후 새 Push 1024개를 일관된 버전으로 수집해야 한다. 단순 재실행이 결정론적 오류를 해결한다고 가정하지 않는다. 모든 1024개 대응 J가 유효해진 뒤 전체 A/B/AB 블록을 검증해 직접 Sobol을 계산한다. 지금은 수정·재실행·보간·0 대체·행 삭제 모두 하지 않는다.'''
real='''| 구분 | 다음 준비 작업 | 현재 경계 |
|---|---|---|
| D435i 초기 정렬 | 카메라–로봇–테이블 좌표변환, 테이블 평면, 물체 W/H·초기 위치와 방향, 영상/관절 타임스탬프 및 가림 오차 확인 | simulator truth를 실물 센서 검증 결과로 취급하지 않음 |
| 실제 물성 Probing | 관절 effort 기반 질량 추정·분해능, 힘–변위 유효 강성, 실제 표면의 테이블 마찰 추정 절차·오차 확인 | 하드웨어 노트북에서 별도 승인 후 수행. 압축 후 복원 관찰을 probing으로 다시 추가하지 않음 |
| MuJoCo→PiPER 행동 대응 | zero/닫힌 Push 준비, +X 축, 속도·높이/H·측방/W·상승 가속도·70mm 거리 대응, 실제 양면 정상력 합의 N 환산·분해능/포화 측정 | effort/actuator 출력을 보정된 파지력으로 간주하지 않음. 시뮬레이션 그리퍼μ=.5가 실물에서 실증된 것은 아님 |
| 실제 Task J | Lift 바닥50mm·4초 유지 비율과 최대 폭 압축, Push 70mm 목표의 XY 위치오차와 실제 해제 후 연속 비접촉0.3초 측정 | 기존 점수식 유지; 힘·형상·위치 측정 오차/가림/재접촉 판정을 SOP로 확정해야 함 |
| C0/C1/C2 | 동일 Task MLP/행동 후보/탐색 예산/평가기준; 미측정 물성은 승인 prior로 주변화하고 동일 물체에서 조건 비교 | C0 추정0개, C1 실제추정3개(oracle 아님), Lift C2 질량1개. Push C2는 완전한 직접 Sobol 이후 결정; 참값은 평가 로그에만 둠 |
| Probing 시간 | 최초 물체 접촉→추정값 사용 가능 시점의 실제 wall-clock 기록, 실패/재시도·C1 공유 동작/합산 규칙 명시 | 모든 probing을 해 놓고 정보만 숨겨 비용 절감을 주장하지 않음. 반복수·시간초과·통계적 비열등성 기준은 별도 확정 필요 |'''
actionkeys={'lift':['grip_force_N','height_ratio','acceleration_m_s2'],'push':['speed_m_s','height_ratio','lateral_offset_ratio'],'insertion':['grip_force_N','height_ratio','tilt_deg']}
catlabels={'one':'J=1','zero':'J=0','partial':'0<J<1','null':'J=null'}
lines=['입력 표의 수치는 표시용 반올림이며 정밀값은 `viewer_selection.json`/원래 config에 보존했다. 물성 순서는 **m[g], k[N/mm], μ**다. 행동 순서는 Lift=**F[N], h/H, a[m/s²]**, Push=**v[m/s], h/H, offset/W**, Insertion=**F[N], h/H, θ[°]**다. 실제 episode 경로는 `'+COL+'/episodes/<Task>/<ID>`이며 아래 명령에 모두 명시돼 있다.','',
 '| Task/유형 | ID | 물성 (m,k,μ) | 행동 3개 | J | 종료 상태 | 오류/물리 실패 기록 |',
 '|---|---|---|---|---:|---|---|']
for r in v['episodes']:
 props=', '.join(fmt(x) for x in [1000*r['mass_kg'],r['keff_N_mm'],r['mu_table']])
 actions=', '.join(fmt(r[k]) for k in actionkeys[r['task']])
 reason=r['error_type'] or '없음'
 if r['J'] is None:reason+=' / '+str(r['phase'])
 lines.append(f"| {r['task']} / {catlabels[r['category']]} | {r['sample_id']} | {props} | {actions} | {'null' if r['J'] is None else fmt(r['J'])} | {r['status']} | {reason} |")
selectiontable='\n'.join(lines)
commands=(OUT/'viewer_commands.sh').read_text()
header='''# 연구·개발 지식 이전 — 2026-11-16

이 파일은 새 ChatGPT/Codex 대화를 위한 현행 인계다. **최신 사용자 결정 > 당시 승인 연구설계 > 실제 실행 원자료/동결 소스 > 역사 기록/제안**을 구분한다. 실제 구현 여부는 현 파일·원자료로 확인한다. 아래의 관측은 해당 시뮬레이션 분포와 구현의 결과이며 실물 검증 완료를 의미하지 않는다.

## 1. 현재 우선순위와 금지 사항

- **[최신 사용자 확정]** Lift·Push 연구를 우선 진행하고 Insertion은 수집/중단 상태 그대로 보존한다.
- 수집 자동 재개, 신규 작업 배정, Insertion 대기350개 실행, 신규 MuJoCo 시뮬레이션, 오류 행 재실행은 금지다. 과거 실행 승인으로 현재 금지를 우회하지 않는다.
- 원본 collection의 입력/점수/summary/trajectory/행/중단 파일을 변경·삭제·이동·덮어쓰지 않는다. null을0으로 대체하거나 Saltelli 행을 삭제/임의 표본으로 교체하지 않는다.
- 현재 요청에서 수행한 것은 기존 데이터 분석과 Viewer 선정/명령, 문서 정리뿐이다. Viewer를 자동으로 열거나 실물 로봇을 제어하지 않았다.
- 실행 환경은 Ubuntu simulation desktop (`rllab-pc`)이다. 실제 PiPER/CAN/ROS 작업은 다른 노트북이며 이 데스크톱에 하드웨어 스택을 복구/설치하지 않는다.
- 이전 `saltelli_main_20261109T151700Z/episodes/`는 사용자가 삭제했다. 복구/백업을 시도할 대상이 아니다. 남은 이전 설계/분석 기록과 이번 collection을 혼합하지 않는다.

## 2. 연구 목적·전체 구조

POSTECH 종합설계 **Task-aware Selective Probing for Deformable Object Manipulation**. 동일 형상 물체의 θ=(m,k_eff,μ_table)와 Task별 행동u를 입력받아 실제 MuJoCo J를 수집한다. 동일 `(θ,u,J)` 구조화 데이터로 직접 Sobol과 Task 점수 예측 MLP를 준비하며, 별도의 동등 Sobol 예산을 추가하는 구조가 아니다.

직접 Sobol의 물성3개 ST 중 top1만 C2의 측정 대상이다. 행동변수는 점수 민감도 분석에는 포함하지만 측정 대상으로 선택하지 않는다. C0는0개, C1은실제추정3개, C2는Task별1개를 제공한다. 동일 모델/행동 후보/예산으로 미측정 물성에 대해 기대 점수를 주변화하고 행동을 선택한다. oracle 참값 유출을 막는다. MLP 학습·독립 실물 비교·통계적 가설 검증은 이번 분석에서 수행하지 않았다.

## 3. 승인 범위와 실제 구현

공통 **독립 균등** 물성: **m10–200g, k_eff0.3–1.0N/mm, μ_table0.1–1.0**. 물체–그리퍼 마찰은고정.5이며 table μ 변화에 따라 바뀌지 않는다. 시뮬레이션은45mm cube다. 목표 k_eff는 가상 압축 프로토콜로 Young값을 보정해 사용하며, 보정된 실제 k도 별도 기록한다. Sobol 입력은 목표 k좌표를 그대로 사용한다. 실물 형상/재료·μ/N환산은 별도 검증 대상이다.

| Task | 행동1 | 행동2 | 행동3 |
|---|---|---|---|
| Lift | 양면 접촉 정상력 합0.3–3.0N | 파지 높이0.55–1.00H | 상승 가속도0.05–0.20m/s² |
| Push | 속도0.01–0.05m/s | 접촉 높이0.55–0.90H | 측방 Offset−0.15–+0.15W |
| Insertion | 정상력 합3.0–6.0N | 파지 높이0.50–0.90H | 좌우 기울기−15–+15° |

위 값은 `minimal_scene/research_spec.py` 및 동결 설계/실제 config/action에 대응한다. 과거 고정 강성.05–.4 탐색이나 제한 물성에서22/40 J1이라는 결과는 별도 validation 기록이며 정식 전체 분포·이번 결과와 혼합하지 않는다.

## 4. Task별 고정 로직·점수

- 공통 arm zero `[0,0,0,0,0,0]rad`; MuJoCo3.13.0. timestep Lift/Push=.0005s, Insertion=.00025s, 기존 solver/관절 제한/실제 접촉 물리 유지. 6worker/headless/각BLAS·OMP1thread, 중앙 잠금/작업 배정/원자적 결과/보정cache/무손실 trajectory 구조다.
- **Lift:** 기존 접근·힘 파지·상승·높이50mm·4초 유지/평가. `J=R_hold*Q_shape`; 최대 폭 압축 ε에 대해 δ=max(0,ε−.10), `Q_shape=(1+exp(−.08/.03))/(1+exp((δ−.08)/.03))`. 기존의 정상 물리 실패는 관측 후 J=0도 유효하다.
- **Push:** zero에서 finger qpos/ctrl 모두 닫힘, 닫힌 형상 기준 초기 배치, world+X로70mm 명령, 해제 후 연속 비접촉.3초 평가. XY목표오차 e(mm) 점수 `(1+exp(−5/2))/(1+exp((e−5)/2))`; 낙하 시0. 실제 e가0이 아니라면 J가1미만일 수 있으며 임의 성공 임계값을 만들지 않는다.
- **Insertion(보존만):** J1/J4=0명령 고정, J2/J3/J5 위치제어, J6 좌우 기울기 및삽입후0복귀. 접근→파지→상대78mm상승→운반→기울기→정렬→Insert→복귀→해제→평가. 하강은각경로의 기존 nominal signed world-z descent×.6(고정mm거리/네번째행동변수가아님). 슬롯.95W=42.75mm, 평가목표15mm. 파지상실조기중단비활성, Insert의사전EE–슬롯차단비활성. 실제접촉/IK/수치/관절제한검사는유지한다.
- **Insertion점수:** 초기형상으로고정한양끝정점ID의변형후실제좌표로world−z깊이를계산, `d_eff=min(d_left,d_right)`; `clip(d_eff/.015,0,1)*Q_shape`, 기존fully_out 판정시0/해제완료조건유지. 한쪽최대leading깊이로점수를대체하지않는다.

## 5. 현재 collection과 중단 상태

'''
report=header+f'현재 collection: `{COL}/`.\n\n'+counts+'''

**[실측 종료]** STOP요청2026-11-16 13:28:50KST→실행중episode완료후13:33:59KST `stopped_by_request`. 과거PID996533은현재종료,coordinator/workers잠금비점유,실행worker0,interrupted0. 대기350개는미실행이며 J=null294개와다르다. 현재중단상태에서는monitor가표시하는가상ETA를재개계획으로해석하지않는다. 자동재개금지다.

설계는D6/N128/2차제외/Task당1024(128×8),ID0–1023,기저행별순서A,AB_0…AB_5,B. AB_i는A의i열만B값으로교환한다. seed Lift20261103/Push20261104/Insertion20261105. 기존정규화구조·ID를새범위에매핑한별도설계이며이전결과상속없다. source/config/design fingerprint,3072행교환구조,2722종료행의설계↔config/action↔summary/receipt/CSV점수와보정값일치를검증했다.

## 6. Lift 직접 Sobol 결과

'''+soboltable()+'''

**물성 ST 순위: 질량 m > 강성 k_eff > 테이블 μ. Lift C2=질량1개.** 행동ST를C2후보로섞지않는다. 질량은이번bootstrap20,000개중물성top1이100%였으나모집단확률/실물검증을의미하지않는다.

J=0을포함한실제1024점수전부사용했다. S1=Saltelli `mean(Y_B*(Y_AB_i−Y_A))/var([Y_A,Y_B])`, ST=Jansen `mean((Y_A−Y_AB_i)^2)/(2var([Y_A,Y_B]))`. 전체Y평균으로한번중심화,모집단분산ddof0,128개완전블록을복원추출한20,000회bootstrap(seed20261116)의점별95%percentile구간이다. 2차지수는계산하지않았다. 음의S1은유한표본추정오차일수있으며0으로자르지않았다. ST신뢰구간이1을넘을수있고ST합을분산설명비율로해석하지않는다. 실물·다른분포로일반화하지않는다.

## 7. Push null 및 최소 후속 작업

'''+errors+f'\n\n128개블록중영향블록{missing["affected_base_blocks"]}개,완전유효블록{missing["fully_valid_base_blocks"]}개. 814개만추려일반Sobol을계산하지않았다.\n\n'+followup+'''

## 8. Insertion 현황 보존

674개종료/590개유효(J0=587,부분점수3,J1없음)/null84/대기350이다. null은메시반전71,release_not_observed12,운반중early_fixture_contact_transport1. 전체1024개가완료된데이터가아니며Insertion Sobol/C2결정은수행하지않는다. 향후작업을자동재개하지않는다. 부분 점수 3개는 `insertion_0208`, `insertion_0210`, `insertion_0211`이다. 구조화된 인접 행이어서 질량·행동은 같고 강성/마찰만 다르다.

## 9. Viewer 대표 사례·재생

'''+selectiontable+'''

총24개선정,모두완료표시/scene·summary·trajectory해시/ZIP CRC/필수배열크기·유한값/mesh파일존재를검사했다. Liftnull,PushJ1/J0,InsertionJ1은해당없음이다. 실제GUI재생은사용자가수행하며이번에는자동으로창을열지않았다. 재생은저장상태복원이며새물리적분을하지않는다. 중단실험은마지막저장프레임까지만재생한다. 창닫으면다음실험으로넘어가며CPU/RAM을추가사용한다.

```bash
'''+commands+'''
```

현재상태/입력/결과조회(읽기전용):

```bash
cd /home/rllab/selective_probing_minimal_sim
PY=/home/rllab/selective_probing_sim/.venv/bin/python
COL=data_collection/saltelli_main_20261115T052708Z
"$PY" -B minimal_scene/collection_monitor.py --collection "$COL" status
"$PY" -B minimal_scene/collection_monitor.py --collection "$COL" list --task push --state failed --limit 20
"$PY" -B minimal_scene/collection_monitor.py --collection "$COL" show push_1017
```

## 10. Real-world Lift·Push 검증 준비

'''+real+'''

**후속 우선순위(제안)**: Lift의동일데이터로MLP학습/검증분할·행동선택기를정하고(Saltelli관련행의데이터누출주의),물성질량만제공하는C2와C0/C1평가프로토콜을준비한다. 병행해Pushnull해결안을승인받을수있는구체안으로만든다. 실물은카메라좌표/힘단위대응과probing정확도부터독립적으로확인하고Lift·Push동일점수관측·시간기록프로토콜을확정한다. Insertion은현상태보존이다. 모델구조/정규화/분할·실물반복수·통계기준을확정됐다고기록하지않는다.

## 11. 재현 자료·읽기 순서

'''+f'''분석루트: `{AN}/`.

- `review_collection.py`: 원본읽기전용분석코드,MuJoCoimport/실행없음.
- `lift_sobol.json`, `lift_sobol.csv`, `lift_inputs_scores.csv`, `lift_bootstrap.npz`: 지수/입력·점수/seed·복원추출블록보존.
- `source_samples.jsonl`, `source_lift_design.npz`, `source_*manifest.json`, `consumed_input_sha256.json`: 사용한설계·출처해시.
- `push_null_classification.json`, `push_missing_block_structure.json`: 210개ID/유형/단계/블록누락목록.
- `viewer_selection.json`, `viewer_commands.sh`: 정밀입력/실제경로·재생검증/명령.
- `stopped_collection_status.json`, `analysis_verification.json`: 중단상태·보존·대응검증. 원본 collection 91,191개 파일의 크기/mtime 불변을 확인했다.
- `documentation_before.json`: 이번정리전기존MD전문보존. `initial_analysis_attempt/`는점수계산후Viewer선정계산을중단한첫분석산출물보존본이며최종결과는상위파일이다. 새로운MuJoCo실행과무관하다.

읽기순서: `AGENTS.md` → 이파일 → `docs/RESEARCH_DECISIONS.md` → `docs/SIMULATION_TECHNICAL_STATUS.md` → 필요시 `docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md`와원문. 10월감사는당시시점기록이며현재정식범위/완료상태로읽지않는다. `docs/CHAT_HANDOFF_LATEST.md`는이파일의포인터를최우선으로읽는다.

## 12. 새 대화 시작 프롬프트

> `/home/rllab/selective_probing_minimal_sim`에서 AGENTS.md, docs/CHAT_HANDOFF_20261116.md, docs/RESEARCH_DECISIONS.md, docs/SIMULATION_TECHNICAL_STATUS.md를순서대로읽고현상태를확인하라. Lift·Push연구를우선하고Insertion은대기350개를포함해그대로보존한다. collection은saltelli_main_20261115T052708Z이며중단완료상태다. 자동재개·신규MuJoCo실행·Pushnull재실행·데이터삭제/수정은하지않는다. Lift직접Sobol은1024개전부사용했고물성ST1위질량을C2로선택했다. Push는814유효/210null이므로불완전행을제외한일반Sobol계산금지다. 승인연구설계/실제코드/완료분석/미해결/제안작업을구분하고내다음지시를기다려라.
'''
with newfile.open('x') as f:f.write(report)
# Preserve complete prior texts below additive, explicitly current records.
agents='''## Current user restrictions and handoff — 2026-11-16
- Read `docs/CHAT_HANDOFF_20261116.md` before acting on older launch/development instructions.
- Latest explicit user decisions take precedence over dated research summaries; implementation claims require actual frozen sources/results.
- Current collection `data_collection/saltelli_main_20261115T052708Z/` is stopped. Do not resume, assign rows, run new MuJoCo episodes, rerun Push errors, or execute the 350 pending Insertion rows without a new explicit instruction.
- Prioritize Lift/Push research. Preserve Insertion and all raw inputs/results unchanged; never replace null with zero or discard incomplete Saltelli rows for ordinary Sobol analysis.
- Lift1024 valid; direct Sobol selects mass for Lift C2. Push814 valid/210null; no Push Sobol yet. Insertion674 finished/350 pending,590 valid/84null.
- This is the simulation desktop, not the hardware PiPER laptop. No real-robot commands are authorized by the handoff task.

'''
first,_,rest=backup['AGENTS.md'].partition('\n')
(ROOT/'AGENTS.md').write_text(first+'\n\n'+agents+rest.lstrip('\n'))
summary='''## 2026-11-16 最新ユーザー決定・中断完了・分析結果

**[사용자 확정]** Lift·Push를 우선 연구하고 Insertion은 그대로 보존한다. 신규배정/자동재개/350개Insertion실행/새시뮬레이션/원자료변경·삭제/Push210개재실행금지. **이절과 `docs/CHAT_HANDOFF_20261116.md`가아래의과거‘현행/진행중/미실행’표현보다우선한다. 아래날짜별본문은당시기록이며삭제하지않는다.**

**[승인·실제반영]** 공통독립균등m10–200g/k_eff.3–1N/mm/μ_table.1–1,그리퍼μ=.5고정. Lift(.3–3N,.55–1H,.05–.20m/s²),Push(.01–.05m/s,.55–.90H,±.15W),Insertion(3–6N,.50–.90H,±15°). zero arm,Push초기닫힘/+X70mm/해제+.3초,Insertion제한관절/78mm/하강.6/슬롯.95W/15mm양끝점수,파지상실중단및InsertEE–슬롯사전차단비활성유지. 실제동결설계·config/action대응검증.

**[실행종료·미완료분보존]** `data_collection/saltelli_main_20261115T052708Z/`는11월16일13:33:59KST중단완료,collector/worker0. 총2722종료/350대기/2428유효/294null;Lift1024유효(J1=321/J0=690/부분13),Push1024종료(814유효/210null;J1/J0없음),Insertion674종료(590유효=J0 587+부분3/84null)/350대기. null과대기를혼동하지않는다.

**[Lift분석완료·C2선정]** 1024실제점수(J0포함),D6/N128/A–AB6–B순서검증,物性ST質量.877629285>강성.0538940035>테이블마찰2.52595e−9로Lift C2=질량. 나머지행동ST는파지력.465679320/높이.107778262/가속도2.07703e−5. S1및점별95%CI는인계파일/JSON참조,완전블록20,000회bootstrap seed20261116. 음의S1/1초과ST구간을자르지않았다. 실물검증완료나MLP학습완료를뜻하지않는다.

**[Push미해결·분석보류]** null210=실제robot_environment_contact89+메시반전88+release_not_observed33,IK/기타0. 영향블록70/128,완전유효58. null대체/누락행제외Sobol미실행. 후속수정·동일입력재시도는별도승인이필요하며버전동등성없이기존814와혼합금지,물리/제어/점수변경시전체Push신규버전필요성을검토한다. 현재어떤후속실행도하지않았다.

**[자료·검증]** `ANALYSIS_PATH/`에읽기전용분석코드/점수/설계해시/S1·ST/신뢰구간/24개Viewer정밀입력·경로·명령보존. 3072설계와2722종료행의입력·점수·보정·receipt대응,24개재생asset해시/CRC/배열/mesh검사통과. 원본91,191개파일크기/mtime불변. `docs/CHAT_HANDOFF_20261116.md`에Real-world준비와작업제한포함. 과거실험/연구본문은하단보존한다.

'''.replace('最新ユーザー決定','최신 사용자 결정').replace('物性ST質量','물성 ST 질량').replace('ANALYSIS_PATH',AN)
for name in ('docs/RESEARCH_DECISIONS.md','docs/SIMULATION_TECHNICAL_STATUS.md'):
 first,_,rest=backup[name].partition('\n');(ROOT/name).write_text(first+'\n\n'+summary+rest.lstrip('\n'))
audit='''> **2026-11-16 현행 안내:** 아래는 **2026-10-27 당시의 읽기 전용 감사 원문**이며 당시 미정/제안 범위를 현행으로 해석하지 않는다. 최신 승인 범위·중단 상태·분석은 `CHAT_HANDOFF_20261116.md` 및 `RESEARCH_DECISIONS.md` 맨 위 절을 따른다. 현재 k_eff.3–1N/mm·최신행동범위·Lift1024분석완료,Push814유효/210null,Insertion보존/자동재개금지다. 아래 감사 당시 원문·해시·결론은 역사 기록으로 그대로 보존했다.

'''
first,_,rest=backup['docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md'].partition('\n')
(ROOT/'docs/RESEARCH_PLAN_AUDIT_STAGE_A_2026-10-27.md').write_text(first+'\n\n'+audit+rest.lstrip('\n'))
pointer='''> **최신 인계는 [CHAT_HANDOFF_20261116.md](CHAT_HANDOFF_20261116.md)입니다.** 현재 collection은중단완료이며자동재개·새MuJoCo실행금지,Insertion보존,Lift C2=질량,Push210null미해결입니다. 아래본문은11월9일이전의역사적인인계기록이므로현재범위·완료상태로사용하지않습니다. 원문은보존합니다.

'''
first,_,rest=backup['docs/CHAT_HANDOFF_LATEST.md'].partition('\n')
(ROOT/'docs/CHAT_HANDOFF_LATEST.md').write_text(first+'\n\n'+pointer+rest.lstrip('\n'))
with (OUT/'documentation_changes.json').open('x') as f:json.dump(dict(modified=files,created=['docs/CHAT_HANDOFF_20261116.md'],historical_texts_preserved=True),f,ensure_ascii=False,indent=2)
print('Prepared',newfile)
print('Updated existing:',files)
