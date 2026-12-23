from pathlib import Path
import json
WORK=Path(__file__).resolve().parent
ROOT=WORK.parents[1]
def load(name):return json.loads((WORK/name).read_text())
def table(headers,rows):
 return '\n|'+'|'.join(headers)+'|\n|'+'|'.join(['---']*len(headers))+'|\n'+''.join('|'+'|'.join(map(str,row))+'|\n' for row in rows)
def ci(values):return '['+', '.join(f'{v:.5f}' for v in values)+']'
def main():
 audit=load('score_audit.json');summary=load('new_data_summary.json');verification=load('verification.json')
 text=['# Lift 점수 확인 및 Lift·Push 수집 재개 결과\n\n**Lift·Push 각각 1,024행 수집 및 직접 Sobol 분석 완료.** Lift는 기존 712행을 재실행하지 않고 312행만 추가했다. Push는 계획된 1,024행을 처음 실행했다. 물리·solver·접촉·제어·점수식·행동 범위·seed는 변경하지 않았다. MLP 재학습, 선택 알고리즘 수정, Insertion 실행은 하지 않았다.\n']
 text.append('''
## 1. R_hold와 Q_shape의 실제 측정 구간

- **R_hold:** 상승(`rise`), 상승 정착(`rise_settle`) 또는 실패 관측 중, 물체 바닥이 상판보다 50 mm 이상인 것을 코드가 처음 확인한 시각 t0부터 t0+4초까지의 높이 충족 시간 합을 4초로 나눈다. 바닥은 최저 flex vertex 높이에서 collision radius를 뺀 값이다. 매 0.5 ms step에서 누적한다. 한 번도 목표 높이에 도달하지 않으면 0이다.
- 마지막 시점의 높이나 단순 `hold` phase 길이가 아니다. 연속 충족 streak도 아니다. 실패 관측 중에도 같은 창의 높이 충족 시간은 합산되며, 이 합산 조건 자체에 양측 파지 접촉을 요구하지 않는다. 따라서 최종 실패와 양의 R_hold가 함께 나올 수 있다. 점수에는 clip(R_hold,0,1)을 사용한다.
- **Q_shape:** episode 초기부터 settle·접근·파지·상승·유지·실패 관측을 거쳐 종료할 때까지의 최대 압축률을 누적한다. R_hold의 4초 창에만 제한하지 않는다. 별도 가상 강성 보정 trial은 포함하지 않는다.

압축률은 실제 flex vertex를 현재 그리퍼 닫힘 축에 투영한 전체 폭의 초기 명목 폭 W 대비 감소율이다. 매 step에서 최대값을 갱신한다. Lift의 δ=max(0,ε_max)와 기존 sigmoid 계수를 유지했다. 전체 투영 폭은 회전과 전체 형상에도 영향을 받을 수 있으며, 국소 tetrahedron 반전 검출과 같은 측정은 아니다. 수치 무효 행을 정상 변형으로 해석하지 않았다.

## 2. 최종 실패인데 부분 점수가 나온 대표 사례
''')
 text.append(table(['표본','J','R_hold','Q_shape','높이 평가창 [s]','유효 유지 [s]'],[[r['sample_id'],f"{r['J']:.6f}",f"{r['R_hold']:.6f}",f"{r['Q_shape']:.6f}",f"{r['height_window_start_s']:.4f}–{r['height_window_end_s']:.4f}",f"{r['exact_good_time_s']:.4f}"] for r in audit['cases']]))
 text.append('''
세 사례 모두 초기 파지력 안정화와 실제 50 mm 상승을 달성한 뒤 `height_tracking_travel_limit`로 유지에 실패했다. 그 전후 약 1.61–1.99초간 높이 조건을 충족한 이력이 남아 J≈0.40–0.49가 된다. 세 사례의 최대 압축률은 rise 중 이미 관측됐다.

누적 metrics의 hold_valid_time/4와 summary의 R_hold는 정확히 일치했다. 약 10 ms 간격 trajectory 좌표에서 독립적으로 근사한 유지 시간도 0.03초 이내로 일치했다. 실제 적분은 0.5 ms이므로 frame 근사와 완전히 같지는 않다. J=clip(R_hold)×Q_shape도 일치했다.

lift_0278은 최종 바닥이 상판보다 약 10.46 m 아래였다. 기록된 XY 위치는 테이블 밖으로 이동한 뒤 낙하하는 경로였다. 최종 낙하에도 이전 약 2초의 높이 충족 이력이 남아 J≈0.486이다. 점검한 사례에서 명백한 산술 모순은 발견하지 않았다. 다만 이 J는 최종 완전 성공률이나 끝까지 파지를 유지했다는 판정이 아니다. 이 의미상의 한계는 남기고 점수식은 수정하지 않았다.

## 3. 이전 중단·Push 미시작과 안전한 재개

이전 Lift는 index 0–711의 712행 완료, 312행 미실행이었다. 기존 메시 반전 9건은 hold 2건, 실패 관측 2건, grasp_settle 5건이었다. 마지막 5건은 동일 Saltelli 기저 블록 88의 관련 행들로, k≈0.33288 N/mm, F≈5.29–5.67 N, h≈0.97245H를 공유했다.

중단 원인은 수집기 crash나 receipt 유실이 아니라 당시 작업 실행부에 추가한 “최근 8개 완료 중 수치 오류 3개” 규칙이었다. 이 규칙이 관련 행의 오류 집중에 반응했고, 순차 driver가 비정상 Lift 종료 뒤 다음 Task를 막아 Push가 미시작 상태였다.

이번 승인에 따라 예상된 메시 반전은 정상적으로 기록·봉인된 오류 행으로 취급하고, 원래 null을 유지하면서 파생 점수만 0으로 처리했다. 기존 3/8 규칙은 재개 driver에서 사용하지 않았다. 미승인 null·입력 불일치·worker/무결성 장애는 중단 대상이며, 서로 다른 기저 3개 이상에 걸쳐 24회 연속 numerical로 유효 물리 점수를 전혀 확보하지 못하는 광범위 실패도 감시했다. 이번 재개에서 이 중단은 발동하지 않았다.

기존 712개 완료 자산·receipt·source·design을 검증하고, STOP/runtime/progress/results/manifest와 기존 분석을 state_before에 보존했다. 재개를 막던 STOP 실제 파일은 archive로 옮겼다. 기존 ID·seed·입력 순서를 유지했고 worker에서 Lift index<712 실행을 명시적으로 거부했다. Lift seed=2026112203, Push seed=2026112204다.

## 4. 최종 수집 및 원래 점수 분포
''')
 text.append(table(['Task','완료','유효','원래 J=0','원래 J=1','부분 점수','원래 null','파생 J=0'],[[t,d['finished'],d['valid'],d['raw_J0'],d['raw_J1'],d['raw_partial'],d['raw_null'],d['derived_J0']] for t,d in summary.items()]))
 text.append('''
Lift null 14건은 모두 메시 반전이다. Push null 209건은 메시 반전 91건, robot_environment_contact 82건, release_not_observed 36건이다. 원래 종료 상태·오류·null을 유지했고, 승인된 유형만 분석용 파생 0으로 처리했다. Lift 유효 1,010건 중 Q_shape<1은 699건이다.

기존 712행의 ledger·receipt·summary·완료 marker 2,848개 해시는 모두 불변이며, 기존 trajectory의 크기·mtime도 불변이다. 최종 유효 점수 Lift 1,010건·Push 815건을 기존 점수 helper로 재계산해 일치함을 확인했다. 양 Task의 source fingerprint도 재개 전과 일치했다. 상세 검증은 verification.json에 있다.

## 5. 직접 Sobol S1·ST 및 95% CI

D=6, N=128, 각 블록 A/AB_0…AB_5/B의 8행을 유지했다. 완전 블록 단위 bootstrap 20,000회, seed=20261116, percentile 95% CI를 사용했다. 기존 중심화 Saltelli S1 및 Jansen ST 함수를 재사용했고 2차 지수는 계산하지 않았다. 음의 S1이나 1을 넘는 ST/CI를 자르지 않았다.
''')
 labels={'mass_kg':'질량','keff_N_mm':'유효 강성','mu_table':'테이블 마찰','grip_force_N':'파지력','height_ratio':'높이','acceleration_m_s2':'상승 가속도','speed_m_s':'Push 속도','lateral_offset_ratio':'측방 Offset'}
 for task in ['lift','push']:
  new=load(task+'_sobol.json');old=json.loads((ROOT/f'analysis/a1_a4_20261117T103914Z/{task}_sobol.json').read_text());text.append('\n### '+task.title()+'\n')
  text.append(table(['입력','신규 S1 [95% CI]','신규 ST [95% CI]','기존 S1','기존 ST'],[[labels[r['variable']],f"{r['S1']:.5f} {ci(r['S1_CI95'])}",f"{r['ST']:.5f} {ci(r['ST_CI95'])}",f"{old['estimates'][i]['S1']:.5f}",f"{old['estimates'][i]['ST']:.5f}"] for i,r in enumerate(new['estimates'])]))
 text.append('''
Lift의 강성 ST 점추정은 기존 약 0.05389에서 0.11920으로 증가했고, 질량은 0.87763→0.51240, 파지력은 0.46568→0.58555다. 범위·압축 점수·seed 및 오류 벌점 포함 여부가 함께 달라졌으므로 이 변화를 margin 제거 하나의 인과효과로 분리하지 않았다. 기존·신규 데이터는 합치지 않았다.

## 6. 물성 ST 순위와 C2
''')
 c2rows=[]
 for task in ['lift','push']:
  r=load(task+'_sobol.json');rank=r['property_ST_rank'];c2rows.append([task,' > '.join(labels[k] for k in rank),labels[rank[0]],ci(r['top_minus_second_CI95'])])
 text.append(table(['Task','물성 ST 점추정 순위','새 데이터 C2 선정','1위−2위 ST 차이 95% CI'],c2rows))
 text.append('''
Lift C2는 질량으로 유지된다. Push는 기존 질량에서 **테이블 마찰로 점추정 1위가 바뀌었다.** 그러나 Push의 마찰−질량 차이 CI가 0을 포함하므로 통계적으로 확실한 우위라고 주장하지 않는다. Bootstrap 물성 1위 빈도는 Push 마찰 89.875%, 질량 10.125%이며, 이는 재표집 빈도이지 참 순위의 확률은 아니다.

행동변수 3개의 민감도도 계산했지만 C2 측정 대상에서는 제외했다. 기존 MLP·selector의 C2 설정에 이번 결과를 자동 반영하지 않았다. 분석은 승인된 null→0 오류 벌점까지 포함하므로, 특히 Push 지수를 원래 유효 점수만의 물리적 민감도와 혼동하지 않는다. 메시 반전의 정확한 물리 원인과 실물 PiPER 성능은 여전히 미확인이다.

산출물: score_audit.json, state_before/, preflight.json, session_manifest.json, Task별 derived_scores.csv/.json, sobol.json 및 sobol_bootstrap.npz, c2_selection.json, verification.json. lift_main/push_main 링크는 원래 collection을 가리킨다. 기존 분석물은 덮어쓰지 않았다.
''')
 (WORK/'REPORT.md').write_text(''.join(text));print('Readable report updated')
if __name__=='__main__':main()
