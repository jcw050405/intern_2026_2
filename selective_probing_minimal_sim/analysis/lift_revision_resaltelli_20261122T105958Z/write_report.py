from pathlib import Path
import csv,json,math
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1]
def load(p):return json.loads(Path(p).read_text())
def mdtable(headers,rows):return '\n|'+'|'.join(headers)+'|\n|'+'|'.join(['---']*len(headers))+'|\n'+''.join('|'+'|'.join(map(str,row))+'|\n' for row in rows)
def dist(scores):
 valid=[j for j in scores if j is not None]
 return dict(finished=len(scores),valid=len(valid),zero=sum(j==0 for j in valid),one=sum(j==1 for j in valid),partial=sum(0<j<1 for j in valid),null=len(scores)-len(valid))
def main():
 audit=load(WORK/'push_audit.json');gate=load(WORK/'pilot_gate.json') if (WORK/'pilot_gate.json').exists() else None
 text=['# Lift 수정·Push 원인 분석·신규 Saltelli\n\n최신 사용자 승인으로 Lift에만 F=[3,6] N과 압축 페널티 margin=0을 적용했다. Insertion 및 Push Task 정의·물리·점수는 변경하지 않았다. 기존 데이터/모델/분석 결과는 그대로 보존했다.\n','\n## 코드·설정 변경\n',mdtable(['항목','변경 전','변경 후'],[['Lift grip_force_N','0.3–3 N','3–6 N'],['Lift height_ratio','0.55–1.00','동일'],['Lift acceleration','0.05–0.20 m/s²','동일'],['Lift δ','max(0,ε_max−0.10)','max(0,ε_max)'],['Lift 기본 config 파지력','1.2 N','4.5 N (새 범위의 중간값)'],['Insertion Q_shape','10% margin 있는 기존 shape_score','동일']]),'\n`research_spec.py`에 Lift 전용 `lift_shape_score`를 분리했다. 원래 shared shape_score 및 insertion_score/push_score/force_measure/grip_target_reached AST는 동일하다. `research_tasks.py`는 Lift 전용 helper import 및 정상/실패 관측의 Q_shape 두 곳만 변경했다. 접촉 margin, solver, timestep, force servo, R_hold·성공/실패 판정·행동 구조는 유지한다. 변경 diff와 before snapshot을 저장했다. 기존 MLP/selector는 구버전 모델·범위를 그대로 유지하며 변경된 Lift 실험에 호출하지 않았다.\n', '''
Q_shape는 기존 sigmoid `(1+exp(−.08/.03))/(1+exp(min(700,(δ−.08)/.03)))`, 상한 1 clip을 유지한다. δ만 Lift에서 수정했다. 압축률은 `max_t max(0,(W−ptp(flexvert_xpos @ gripper_closing_axis))/W)`로 실제 변형된 vertex 좌표를 사용한다. 명령 gap이나 force 자체를 압축률로 대체하지 않는다. 다만 nominal 초기 W를 기준으로 한 전체 투영 폭이므로 물체 회전·축 방향에 영향을 받을 수 있는 관측량이며 국소 재료 strain과 동일하지 않다. 이 측정 정의는 승인 없이 변경하지 않았다. 미세한 양의 ε에서도 Q<1이다. 이는 접촉·충돌 margin 제거가 아니다.
''']
 pilot=load(WORK/'pilot/outcomes.json') if (WORK/'pilot/outcomes.json').exists() else []
 text.append('\n## Lift 파일럿 — 본실험과 별도\n')
 text.append(mdtable(['ID','m [g]','k [N/mm]','명령 F [N]','관측 양측 힘 합 [N]','안정화','ε_max','Q_shape','R_hold','J','상태'],[[r['sample_id'],r['mass_kg']*1000,r['keff_N_mm'],r['grip_force_N'],r.get('grasp_force_sum_N'),r.get('force_settled'),r.get('max_compression_fraction'),r.get('Q_shape'),r.get('R_hold'),r['J'],r['status']] for r in pilot]))
 text.append('\n파일럿 gate: `'+str(gate)+'`. 수치 오류 누적2건 시 배정 중단 후 진행 중 worker를 drain하는 작업 전용 guard를 기존 coordinator에 연결했다. 파일럿에서는 수치 오류가 한 건이라도 있으면 본실험 gate를 통과시키지 않는다. 물리적 실패에서 안전하게 관측한 유효 J=0과 수치 invalid/null은 구분한다.\n')
 text.append('''
## Push 원인 분석 및 본실험 보류

**Push 신규 본실험은 보류한다.** 사용자 조건은 문제가 MLP/최적화에 국한될 때 신규 수집하고, 심각한 실행 오류가 확인되면 보류하는 것이다. 원본 Saltelli의 88건과 독립 평가의 18건에서 실제 tetrahedron inversion으로 numerical_invalid/J=null이 반복됐다. 단순한 예측 오차나 보고용 null→0과 구별되는 시뮬레이터 실행 무효다. 예: push_S027_C0는 push 단계에서 최소 부피비 −0.0555804, `Observed tetrahedron inversion`으로 종료됐다. 기존 오류행은 재실행하지 않았다.

|분류|확인 사실|판단|
|---|---|---|
|MLP·행동 순위|유효92개에서 C1−C0 순위 일치19개, 예측 C1 우세지만 실제 열세72개. C1−C2 순위 일치17개, 예측 우세·실제 열세74개|행동 순위 문제 확인됨|
|오차 집중|이전 대응 분석에서 점별 과대예측>.10인 유효12건이 전부 C1; 10건 낮은 강성,9건 높은 속도|영역별 과대예측 확인; 변수 단독 인과는 미확인|
|최적화 구현|기존 B 코드가 Adam ascent, 즉시 clip, 동일8starts/50updates, 방문 최댓값 반환. 저장된 기존 gradient/best-of-eight 검증 통과|방향 반전·범위 위반·가중치 업데이트 증거 없음; 전역 최적성/모델오차 활용 기제는 미확인|
|MuJoCo 실행|기존 본실험 88회(87 push,1 release), 독립 평가18회(전부 push) 메시 반전|반복 수치 오류 확인; 물리·제어의 구체적 원인은 현재 자료만으로 분리 불가|
|점수 산술|본실험 유효814건+독립 평가 유효276건을 당시 동결 push_score와 관측 e/fallen으로 재계산, 원래 J와 1e−12 이내 일치|유효 점수 helper 산술 오류 증거 없음. Task 물리·제어의 정당성을 모두 증명한 것은 아님|
|null 처리|독립 평가 세 조건 모두 동일한6개 시나리오에서 null(총18). 원본 상태 보존, 파생0만 부여|공통 null은 C1−C0 평균차의 방향을 만들지 않음. 유효92개 차이는−.0205745,98개 파생 차이는−.0193148. Sobol에는 오류 벌점 패턴이 영향을 줌|

C0/C2의 selection_expected_prediction은 미측정 물성 평균이며 위 순위 비교는 실제 θ와 선택 u에서의 point_prediction만 사용했다. 주변화 격자 근사 오차와 일반 점별 MLP 오차를 혼동하지 않는다. 기존 본실험의 나머지 Push null은 robot_environment_contact89 및 release_not_observed33이다. 이들이 모두 버그라는 결론은 내리지 않으며 실제 원인 해결을 위한 물리·제어·점수 수정은 승인 범위를 넘어 시행하지 않았다.
''')
 actual=[];path=WORK/'lift_main'
 if path.exists():
  for f in sorted((path/'rows').glob('*.json')):
   r=load(f)
   if r['state']=='finished':actual.append(r['result']['J'])
 summary=dist(actual);old=load(ROOT/'analysis/task_score_visualization_20261121T061936Z/score_distribution.json')['lift']
 text.append('\n## 신규 본실험 실제 상태\n')
 text.append(mdtable(['Task/버전','완료/계획','J=0','J=1','부분','null'],[['Lift 이전 본실험','1024/1024',old['J_zero'],old['J_one'],old['J_partial'],old['J_null']],['Lift 신규',f"{summary['finished']}/1024",summary['zero'],summary['one'],summary['partial'],summary['null']],['Push 신규','0/1024 (심각한 수치 오류로 보류)','—','—','—','—']]))
 text.append('\n파일럿은 본실험 1024개에 합산하지 않는다. 실행하지 않은 신규 Lift design의 지정 seed=2026112201(기존20261103과 다름), D=6/N=128/A,AB_0..AB_5,B/2차 제외. 구·신 점수/범위 및 seed 차이를 유지하며 데이터셋을 합치지 않는다. 최초 일반 prepare가 3Task/3072행/과거 seed를 강제하므로 작업 전용 preparation만 만들고 기존 parallel worker/coordinator/잠금/receipt/무손실 trajectory/디스크10GiB reserve/fingerprint 검증을 재사용했다. 신규 Insertion 행 생성이나 실행은 없다.\n')
 if (path/'outcomes.json').exists():
  outcomes=load(path/'outcomes.json');qs=[r['Q_shape'] for r in outcomes if r['J'] is not None and r['Q_shape'] is not None]
  text.append(f'\n신규 Lift 유효 점수 중 Q_shape<1: {sum(q<1 for q in qs)}/{len(qs)}, Q 범위 {min(qs) if qs else None}~{max(qs) if qs else None}. 원래 null 상태·오류는 outcomes.csv/.json에 보존했다.\n')
  text.append('오류 상태: '+str(dict(__import__('collections').Counter(r['status'] for r in outcomes)))+'\n')
 text.append('\n## 직접 Sobol·기존 대비 비교\n')
 for task in ['lift','push']:
  previous=load(ROOT/f'analysis/a1_a4_20261117T103914Z/{task}_sobol.json');new=load(WORK/f'{task}_sobol.json') if (WORK/f'{task}_sobol.json').exists() else None
  text.append(f'\n### {task.title()}\n')
  text.append(mdtable(['입력','이전 S1 [95% CI]','이전 ST [95% CI]','신규 S1 [95% CI]','신규 ST [95% CI]'],[[v['variable'],f"{v['S1']:.6f} {v['S1_CI95']}",f"{v['ST']:.6f} {v['ST_CI95']}",f"{new['estimates'][i]['S1']:.6f} {new['estimates'][i]['S1_CI95']}" if new else '미산출',f"{new['estimates'][i]['ST']:.6f} {new['estimates'][i]['ST_CI95']}" if new else '미산출'] for i,v in enumerate(previous['estimates'])]))
  if new:text.append('\n신규 물성 ST 순위: '+str(new['property_ST_rank'])+'; bootstrap 물성 top1 빈도: '+str(new['property_top1_bootstrap_fraction'])+'\n')
  else:text.append('\n새 완전한 1024행이 없어 신규 Sobol/C2를 산출하지 않았다. 기존 C2=질량을 새 결과로 재확인한 것으로 표현하지 않는다.\n')
 text.append('''
기존 Lift는 실제 J, 기존 Push는 유효 J 유지+원래 null210개를0으로 한 오류 벌점 파생 점수의 Sobol이다. 신규 완전 데이터에서는 원래 null 여부를 보존하고 파생0만 적용한다. 완전 블록128개를 복원추출20000회, seed20261116, percentile95%CI를 사용한다. 추정식은 기존 centered Saltelli S1/Jansen ST와 동일하며 음의 S1/1초과 ST를 자르지 않는다. 기존 Push bootstrap 산출물로 신규 분석 함수의 S1/ST 및20000회 bootstrap 전체 배열이 정확히 일치함을 확인했다. 완료하지 못한 블록을 버리거나 부분 데이터로 Sobol을 강행하지 않는다.

## 남은 사항

Push는 메시 반전/접촉·해제 중단의 물리·제어 원인 분리가 필요하며, 수정이 필요한 경우 별도 연구설계 승인이 필요하다. 점별 MLP 순위 문제도 별도로 확인됐지만 재학습·선택 알고리즘 변경은 하지 않았다. Lift의 변경된 범위와 점수에는 기존 MLP가 대응하지 않으며 기존 모델을 수정하거나 새 범위로 가장하지 않았다. 실제 실물 힘 보정 및 PiPER 실행은 수행하지 않았다.

기존 데이터와 모델·분석 결과는 변경하지 않았다. `before/`, `code_changes.diff`, `change_verification.json`, `push_audit.json`, `pilot/`, `pilot_gate.json`, 생성된 경우 `lift_main/` 및 `lift_sobol*`가 실행 근거다. collector가 최종 종료했는지 runtime.json/collection.log에서 구분해야 하며 진행 중 수를 완료 수로 보고하지 않는다.
''')
 final=''.join(text)
 final=final.replace('## 코드·설정 변경','\n## 최종 실행 상태\n\n**Lift 수정·파일럿·Push 원인 분석은 수행했고, Lift/Push 본실험 및 신규 Sobol은 안전 조건 때문에 보류했다.** 계획만 작성하고 종료한 것이 아니라 코드 수정과 실제 Lift 파일럿 6회를 실행했다.\n\n|데이터|실제 완료|원래 J=0|원래 J=1|0<J<1|원래 null|\n|---|---|---|---|---|---|\n|Lift 파일럿|6|1|0|4|1|\n|Lift 신규 Saltelli|0/1024|—|—|—|—|\n|Push 신규 Saltelli|0/1024|—|—|—|—|\n\nLift 본실험 보류 원인: lift_pilot_04(190 g,k=0.3 N/mm,μ=0.5,F=3 N,h=0.7H,a=0.1 m/s²). 실제 힘 2.86659 N으로 안정화한 뒤 상승 중 양측 접촉을 잃고, `failure_observation` 단계 17.33 s에 메시 반전(최소 부피비 −0.0743657)으로 J=null이 됐다. 기존 독립 평가 Lift에서도 같은 실패 관측 단계의 메시 반전 6건이 있었으므로, 압축 페널티만의 새로운 현상으로 단정하지 않는다. Q_shape는 제어 피드백이 아니라 점수 계산에 사용된다. 메시/접촉/실패 관측의 정확한 수치 원인은 현재 자료로 확정하지 못했으며 물리 설정이나 실패 판정을 변경하지 않았다.\n\n추가 파일럿 문제: 105 g,k=0.3,F=6 N에서는 기존3초 안정화 시간 내 목표 힘이 정착하지 못했고 실제5.39680 N, 기존 판정에 따라 관측한 유효 J=0이다. 이 행을 수치 null과 혼동하지 않았다. 나머지 안정화5건은 기존±5% 조건에 들어갔다.\n\n압축 페널티 효과는 유효5건 모두 Q_shape<1(0.81549~0.98554)로 확인됐다. 동일한 저장 관측에 구 점수식만 적용하면 부분 점수1건, 신 점수식에서는4건이다. 이는 파일럿의 점수식 비교이며, 구 범위의 실험을 다시 수행한 결과나 전체 Saltelli 분포의 증가를 뜻하지 않는다. 힘 범위 확대와 점수 변경을 각각의 독립 인과효과로 분리하지 않았다. 6개 물성 조합에 필요한 기존 방식의 가상 강성 보정6그룹도 별도로 기록되어 있으며 Task 점수 episode6회와 구분한다.\n\n파일럿 seed=2026112200. 신규 본실험 seed2026112201은 실행 코드에 지정했으나 본실험 설계/실행을 시작하지 않았으므로 새1024행 데이터를 수집했다고 표현하지 않는다. 완전한 신규 Saltelli 점수가 없어 강성 ST 증가나 C2 변경을 확인할 수 없다. 기존 C2=질량은 구 버전의 기존 결론으로만 보존한다.\n\n읽기 전용 검토에서 "비수치 null도 pilot gate를 통과할 수 있는" 잠재적 문제가 지적되어 작업 전용 gate에 모든 ledger의 valid_score_row=True 조건을 추가했다. 원래 실행 버전은 collect_revision_executed_pilot.py로 보존했고, 기존 pilot_gate.json을 덮어쓰지 않고 더 엄격한 재검사만 pilot_gate_review.json에 저장했다. 현재 데이터는 원래 gate에서도 수치 오류 때문에 보류됐으며 추가 실행은 없었다. 유효 관측 J=0은 gate가 허용한다.\n\n최종 검증: Lift 수정2개+gate4개+기존 research_spec15개 검사 통과, 실제6개 episode seal/asset 해시 및 원본 summary/ledger/receipt 대응 일치, 기존 A/B 산출물48개 해시 일치, 현재 소스가 파일럿 frozen fingerprint와 일치. verification.json과 pilot_effects.csv에 근거를 저장했다. 현재 collector/worker 실행은 종료됐고 보류된 본실험을 자동 재개하지 않는다.\n'+'\n## 코드·설정 변경',1)
 (WORK/'REPORT.md').write_text(final);print('Report updated:',summary)
if __name__=='__main__':main()
