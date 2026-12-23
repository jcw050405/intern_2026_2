"""Select only recorded score/null cases; document replay and input-only PCA."""
from pathlib import Path
import json,csv,hashlib,math,difflib
import numpy as np
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[1]
PY='/home/rllab/selective_probing_sim/.venv/bin/python'
VIEW=OUT/'support/presentation_viewer.py'
collections={'lift':ROOT/'analysis/lift_push_final_20261122T112342Z/lift_main','push':ROOT/'data_collection/push_saltelli_compensation8_20261208','insertion':ROOT/'data_collection/insertion_saltelli_slot098_20261217'}
choices=[('low_push_A','push','push_0617',None),('low_push_B','push','push_0971',None),('low_insertion_A','insertion','insertion_0016',None),('low_insertion_B','insertion','insertion_0988',None),('null_lift_numerical','lift','lift_0002',11.97),('null_insertion_numerical','insertion','insertion_0010',22.14),('null_insertion_physical','insertion','insertion_0298',18.345)]
reasons={
'push_0617':'해제 후 추가 X 이동 220.871mm를 포함해 총 X 이동 255.985mm로 목표70mm를 크게 초과했다. 최종 XY 오차186.903mm가 위치 점수를 거의0으로 만든다. fallen=False이므로 낙하0점이 아니다. 고속·낮은 마찰이라는 입력은 확인되지만 단일 물성의 인과효과는 확정하지 않는다.',
'push_0971':'총 X 이동57.603mm로 목표70mm에 못 미치고 최종 XY 오차12.516mm가 남았다. 낙하 없이 위치 점수0.024666이 계산된다. A의 과도한 이동과 달리 목표 미달을 보여주는 저속 사례다. 마찰만을 원인으로 단정하지 않는다.',
'insertion_0016':'force_settled=False이고, 상승 단계 말 두 패드 접촉이 모두0이다. 물체 중심 Z는 파지 후269.086mm에서 상승 후268.684mm로 올라가지 않았다. 이후에도 슬롯 중심 X보다39.818mm 뒤에 남고 슬롯 내부 정점0개, fully_out=True다. 깊이항1·형상항1이어도 슬롯 밖 판정의 승수0으로 실제 J=0이다. 파지/운반 실패를 시각적으로 확인할 수 있다.',
'insertion_0988':'물체를 상승·운반한 기록과 최종 슬롯 내부 정점19개가 있다. 최종 양끝 깊이4.536mm/8.774mm 중 작은 값을15mm로 나누어 Q_depth=0.302398이다. fully_out=False,Q_shape=1이므로 낮은 점수는 형상 페널티가 아니라 얕고 비대칭인 삽입 깊이에서 나온다.',
'lift_0002':'원본은 hold 15.970초에 Observed tetrahedron inversion으로 수치 무효. 복원 재실행도 동일 시각·단계·오류·null을 재현했고 최소 사면체 부피비−0.0780777이다. 이 값은 정상 변형 측정으로 해석하지 않는다.',
'insertion_0010':'insert 26.140초에 Observed tetrahedron inversion. 최소 관측 사면체 부피비−0.113150으로 원본 수치 무효 기록과 일치한다. J와 최종 점수항은 평가하지 못했다.',
'insertion_0298':'transport 22.345초에 early_fixture_contact_transport로 physical_stop. 물체–fixture 왼쪽 벽 접촉2개가 기록되고 robot_fixture_contacts=0이다. 로봇–환경 충돌이라고 바꾸지 않는다. 의도한 insert 전의 물체–fixture 조기 접촉 중단이다.'}
records=[]
for name,task,sid,start in choices:
 root=collections[task];row=json.loads((root/'rows'/f'{sid}.json').read_text());orig=row['result'];sample=row['sample'];episode=(OUT/'support/reruns'/sid) if task=='lift' else root/'episodes'/task/sid
 s=json.loads((episode/'summary.json').read_text());assert s.get('J')==orig.get('J') and s['status']==orig['status'];assert math.isclose(s['simulated_seconds'],orig['simulated_seconds'],abs_tol=1e-9)
 assert all((episode/f).exists() for f in ['scene.xml','trajectory.npz','summary.json','configuration.json'])
 assert json.loads((episode/'configuration.json').read_text())==json.loads((root/'inputs'/f'{sid}.json').read_text())
 vals=dict(zip(sample['columns'],sample['values']));components={}
 if s['J'] is not None:
  if task=='push':
   error=s['position_error_m'];q=(1+math.exp(-2.5))/(1+math.exp(min(700,(1000*error-5)/2)));components=dict(Q_pos=q,fall_multiplier=int(not s['fallen']));assert math.isclose(q*components['fall_multiplier'],s['J'],rel_tol=1e-12)
  if task=='insertion':
   components=dict(Q_depth=s['Q_depth'],Q_shape=s['Q_shape'],fully_out_multiplier=int(not s['fully_out']));assert math.isclose(math.prod(components.values()),s['J'],abs_tol=1e-12)
 classification='numerical_invalid' if s['status']=='numerical_invalid' else 'physical_stop' if s['status']=='physical_stop' else 'valid_score'
 command=f'{PY} -B {VIEW} {episode}'+(f' --start-time {start:g}' if start is not None else '')
 records.append(dict(case=name,task=task,episode_id=sid,seed=sample['seed'],row_index=sample['row_index'],base_index=sample['base_index'],matrix=sample['matrix'],inputs=vals,J=s.get('J'),components=components,classification=classification,status=s['status'],error=s.get('error'),failure_reason=s.get('failure_reason'),termination_phase=s['termination_phase'],end_or_stop_time_s=s['simulated_seconds'],episode_path=str(episode),original_collection=str(root),original_row_path=str(root/'rows'/f'{sid}.json'),rerun_for_visualization_only=task=='lift',start_time_s=start,reason=reasons[sid],viewer_command=command))
# All nulls in the FINAL Lift dataset are numerical, even when preceded by a physical failure.
null_types={}
for task,root in collections.items():
 types={};count=0
 for line in (root/'results.csv').read_text().splitlines():pass
 with (root/'results.csv').open(newline='') as f:ledger=list(csv.DictReader(f))
 for r in ledger:
  if r['state']!='finished' or r['J']!='':continue
  row=json.loads((root/'rows'/f"{r['sample_id']}.json").read_text());res=row['result'];key=res['status']+' / '+str(res.get('failure_reason'));types[key]=types.get(key,0)+1;count+=1
 null_types[task]=dict(count=count,types=types)
assert all(k.startswith('numerical_invalid') for k in null_types['lift']['types'])
(OUT/'support/selected_cases.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
(OUT/'support/null_type_inventory.json').write_text(json.dumps(null_types,ensure_ascii=False,indent=2)+'\n')
commands=['#!/usr/bin/env bash','# Stored replay only. Close a viewer to advance to the next case.','set -e']
for r in records:commands+=['# '+r['case']+' | '+r['episode_id'],r['viewer_command']]
(OUT/'support/replay_all_cases.sh').write_text('\n'.join(commands)+'\n')
(OUT/'support/presentation_viewer.diff').write_text(''.join(difflib.unified_diff((ROOT/'minimal_scene/replay_episode.py').read_text().splitlines(True),VIEW.read_text().splitlines(True),fromfile='original/replay_episode.py',tofile='presentation_viewer.py')))
meta=json.loads((OUT/'support/pca_analysis.json').read_text())
report=['# 최종 발표용 Viewer 사례 및 PCA 시각화\n','작성일: 2026-12-21. 원본 실험·모델·점수·행동 선택 로직은 변경하지 않았다.\n',
'## 1. 완료 범위와 실제로 없는 사례\n',
'선형 PCA PNG3개와 RBF Kernel PCA PNG3개를 각각300 DPI로 생성했다. 낮은 유효 J 사례4개와 null 사례3개를 선정했다. **최종 Lift에는 physical_stop null이 없으므로 요청8개 중1개는 미존재이며, 실제 재생 명령은7개다.** 유효0점의 물리적 실패 또는 수치 무효에 앞선 물리적 실패를 물리적 중단 null로 재분류하지 않았다. 과거 파일럿·구버전 데이터는 사례와 PCA에 사용하지 않았다.\n',
'Lift 수치 무효1개만 누락된 재생 궤적을 복원하기 위해 사용자 승인 범위에서 별도 재실행했다. 나머지6개는 기존 궤적 재생이다. 재실행을1024개 데이터에 추가하거나 기존 행을 교체하지 않았다.\n',
'## 2. 데이터셋과 실제 설정\n',
'| Task | 최종 데이터 절대 경로 | 완료/PCA 입력 | 유효 J/null | 버전 |\n|---|---|---:|---:|---|\n']
for t in ['lift','push','insertion']:
 d=meta[t];version={'lift':'F0.3–6N, 압축 margin0; seed2026112203','push':'수평 EE,70mm 전진에 고정+8mm; v0.05–2m/s; seed2026112204','insertion':'슬롯0.98W; seed20261105'}[t]
 report.append(f'| {t.title()} | `{d["source"]}` | {d["rows"]} | {d["valid"]}/{d["null"]} | {version} |\n')
report+=['\nPCA 입력은 각Task의 물성3개와 행동3개다. 질량kg, 목표유효강성N/mm, 테이블 마찰은 공통이다. Lift 행동은 양측 정상력합N·파지높이/H·상승가속도m/s², Push는 명령속도m/s·접촉높이/H·측방offset/W, Insertion은 양측 정상력합N·파지높이/H·J6기울기deg다. 초기조건/solver/접촉/점수는 각 collection의 동결 코드와 저장 config를 따른다. 물성의 목표 강성과 보정 결과는 구분한다.\n',
'## 3. 낮은 J 사례4개\n']
for r in records[:4]:
 i=r['inputs'];a={k:v for k,v in i.items() if k not in ['mass_kg','keff_N_mm','mu_table']}
 report +=[f'\n### {r["case"]}: {r["episode_id"]}\n',f'- Task: {r["task"]}; 원본 상태: `{r["status"]}`. 원본 유효 점수이며 null→0 표본이 아니다.\n',f'- 물성: m={i["mass_kg"]*1000:.6f}g ({i["mass_kg"]:.12g}kg), k={i["keff_N_mm"]:.9f}N/mm, μ={i["mu_table"]:.9f}.\n',f'- 행동: `{json.dumps(a,ensure_ascii=False)}`. 단위는 위 입력 정의를 따른다.\n',f'- J={r["J"]:.12g}; 구성요소: `{json.dumps(r["components"],ensure_ascii=False)}`. 평가시각 {r["end_or_stop_time_s"]:.6f}s.\n',f'- 선정 이유/확인된 원인: {r["reason"]}\n',f'- 원본: `{r["episode_path"]}`.\n',f'\n```bash\n{r["viewer_command"]}\n```\n']
report+=['\nPush 최솟값 표본은3.423654e−40으로 수학적으로 양수다. 정확한0점은 없다. 사례B는 별도의 목표미달 양상을 설명할 수 있는 J0.024666을 택했다. Insertion 사례B는 양수 표본 중 최저 J0.302398이다. 이는 성공 여부의 새 임계값이 아니다.\n',
'## 4. 수치 무효·물리적 중단\n',
'**Lift 물리적 중단 null: 없음.** 최종 null14건은 모두 메시 반전의 numerical_invalid다. 그중 일부에 앞선 grip_force_target_not_settled/height_tracking_travel_limit/bilateral_contact_lost_rise 원인이 남더라도 최종 null 분류는 수치 무효다. 빈 유형을 만들거나 구형 실험에서 가져오지 않았다.\n']
for r in records[4:]:
 i=r['inputs'];a={k:v for k,v in i.items() if k not in ['mass_kg','keff_N_mm','mu_table']}
 report +=[f'\n### {r["case"]}: {r["episode_id"]}\n',f'- 물성: m={i["mass_kg"]*1000:.6f}g, k={i["keff_N_mm"]:.9f}N/mm, μ={i["mu_table"]:.9f}.\n',f'- 행동: `{json.dumps(a,ensure_ascii=False)}`. seed={r["seed"]}.\n',f'- 원본 분류: `{r["classification"]}`, J=null. 최종 점수항은 미평가이며0으로 표시하지 않는다.\n',f'- 종료 단계/시각: `{r["termination_phase"]}`, {r["end_or_stop_time_s"]:.6f}s.\n',f'- 원인: {r["reason"]}\n',f'- Viewer는 종료 약4초 전인 {r["start_time_s"]:.3f}s부터 시작한다.\n',f'\n```bash\n{r["viewer_command"]}\n```\n']
report+=['\n### Lift 재실행의 버전·보존\n',
'원본 입력 `'+str(collections['lift']/'inputs/lift_0002.json')+'`과 저장 calibration을 그대로 사용했고, 원본 collection/source_frozen의 research_tasks.py 및 의존파일 해시를 확인했다. MuJoCo3.13.0/NumPy2.5.3, 원래0.5ms timestep과 단일 BLAS 스레드를 유지했다. 물리 실행은 임의 난수를 쓰지 않으며 설계 seed2026112203과 행ID를 그대로 추적했다.\n',
'원본과 복원본의 설정JSON, status=numerical_invalid, error=Observed tetrahedron inversion, J=null, 종료시각15.970000000008026s 및 hold 단계가 일치했다. 복원본은 `'+str(OUT/'support/reruns/lift_0002')+'`에만 저장했다. 원본 데이터·수집 상태·학습 데이터는 변경하지 않았다. 재실행 CLI의 종료코드1은 해당 수치 무효의 예상 기록이며 수집 시스템 실패를 감춘 것이 아니다.\n',
'## 5. 발표용 Viewer\n',
'`'+str(VIEW)+'`는 기존 minimal_scene/replay_episode.py를 재사용한 별도 표시 어댑터다. 원래 scene.xml의 상세 PiPER 시각 형상, passive Viewer, 카메라, 저장 qpos/qvel/flex 복원, native 렌더링과 .005초 루프를 유지한다. 로봇을 단순 충돌형상으로 치환하지 않았다. 접촉점·힘벡터는 끄고 화면에는 Task/시간/J/직접점수항만 표시한다. 물성·행동·진단값은 MD에 보존한다.\n',
'null은 `null (invalid)` 또는 `null (physical abort)`이며 미평가 구성항은N/A다. 작은 양수는 과학표기로 표시해0으로 보이지 않게 했다. Space=일시정지, R=처음부터, 좌우화살표=프레임이동. 창을 닫으면 종료한다. start-time을 제거하면 전체동작을 재생한다. 전체를차례로보려면 아래를 실행한다.\n',
'```bash\nbash '+str(OUT/'support/replay_all_cases.sh')+'\n```\n',
'## 6. 선형 PCA 방법과 결과\n',
'기존 visualize_scores.py의 pca_projection 함수를 그대로 재사용했다. 승인범위 min-max로[0,1] 정규화 후 표본평균을 제거하고 SVD를 적용했다. 단위분산 표준화는 하지 않았다. 가장 큰 절대 loading이 양수가 되도록 부호를 정했다. 완료된 null128/252/14개도 입력이 유효하므로 PCA에 포함했다. J는 입력에 포함하지 않고 색상에만 사용했다. 원본null은 회색×, 유효 J는Viridis0–1이며 파생null0을 사용하지 않았다.\n',
'| Task | PC1 (%) | PC2 (%) | 합계 (%) |\n|---|---:|---:|---:|\n']
for t,d in meta.items():
 v=d['linear']['explained_variance_ratio'];report.append(f'| {t.title()} | {v[0]*100:.5f} | {v[1]*100:.5f} | {sum(v[:2])*100:.5f} |\n')
report+=['\n세 Task 모두 PC1+PC2가 약34%의 입력 분산을 보존한다. 원래6차원 정보의 상당부분이 투영에서 사라지므로2D에서 색상이 겹친다고 원공간의 관계가 없다고 결론내리지 않는다. 점수의 인과효과·민감도순위·Task성공영역을 PCA만으로 증명하지 않는다. Insertion은 실제 양수28개/유효896개라는 희소분포를 그대로 표시했다.\n',
'## 7. RBF Kernel PCA 방법과 결과\n',
'기존 offline_audit.py의 RBF1×median-heuristic 방식을 재현했다. 각Task의 같은 정규화6입력에 대해 전체쌍의 제곱유클리드거리 중앙값을 구하고 gamma=1/median을 적용했다. exp(−gamma·distance²)커널을 이중중심화하고 상위2고유벡터에 고유값 제곱근을 곱했다. Task별1회 계산한 동일2차원좌표를6개패널에 공유한다. 각변수의원래단위값을Cividis로칠하고 독립colorbar와같은좌표범위를사용했다.\n',
'| Task | 거리² 중앙값 | gamma |\n|---|---:|---:|\n']
for t,d in meta.items():report.append(f'| {t.title()} | {d["kpca"]["median_pairwise_squared_distance"]:.12f} | {d["kpca"]["gamma"]:.12f} |\n')
report+=['\n이 그림은 입력공간의 비선형 배치와 어떤 입력변수의 변화가 각 방향에 반영되는지 보여준다. 색상은J가아닌각입력변수다. 같은Task6패널에서점위치는동일하며점수의우수성·MLP성능개선·행동선택개선을뜻하지않는다. Kernel 고유값비율은원래입력의선형설명분산과다르므로축에선형PCA비율을표기하지않았다. 분석결과를모델학습·C0/C1/C2선택기에연결하지않았다.\n',
'## 8. 생성 파일 절대 경로\n']
for t in ['lift','push','insertion']:
 for kind in ['linear_pca','rbf_kernel_pca']:report.append('- `'+str(OUT/f'{t}_{kind}.png')+'` (300 DPI).\n')
report+=['\n보고서: `'+str(OUT/'FINAL_VISUALIZATION_REPORT.md')+'`. 재현코드·좌표NPZ·상세설정·입력해시·사례JSON·재생기·최소복원실험은 support/에있다. 최상위에는요청한6개PNG와보고서만배치했다.\n',
'## 9. 검증\n',
'1024개고유ID/Task,1024완료행/Task,설계와원본ledger J대응,승인범위,원본파일SHA256불변을확인했다. PNG해상도/DPI와사례별qpos에서복원한flex좌표를검사하고표시기재생을확인했다. 자세한수치는 support/verification.json과 viewer_smoke.log를따른다. 신규물리실행은누락된Lift수치무효복원1회뿐이며,MLP학습/추론·Sobol재계산·선택기최적화·원본수집재개는없었다.\n']
(OUT/'FINAL_VISUALIZATION_REPORT.md').write_text(''.join(report),encoding='utf-8')
print('Prepared 7 replay commands; Lift physical-stop null absent.')
