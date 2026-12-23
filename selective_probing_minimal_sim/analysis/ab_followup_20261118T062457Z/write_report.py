"""Render the single post-analysis report from saved results; no inference/runs."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

OUT=Path(__file__).resolve().parent


def read(name):return json.loads((OUT/name).read_text())


def main():
    if '상태: 분석 실행 전.' not in (OUT/'REPORT.md').read_text():
        raise FileExistsError('Final report already exists')
    d=read('results.json');rep=read('representatives.json');config=read('analysis_config.json')
    regions=list(csv.DictReader((OUT/'regions.csv').open()))
    pairs=list(csv.DictReader((OUT/'paired_scenarios.csv').open()))
    push_observed=[r for r in pairs if r['task']=='push' and r['C1_original_null']=='False' and r['C2_original_null']=='False']
    observed_gap=float(np.mean([float(r['D12']) for r in push_observed]))
    interpretation=dict(push_original_valid_C1_C2_pairs=len(push_observed),
        push_original_valid_mean_actual_C1_minus_C2=observed_gap,
        push_original_valid_mean_point_prediction_C1_minus_C2=d['push']['action_score_relationships']['mean_point_prediction_C1_minus_C2'],
        lift_joint_observed_score_ceiling_scenarios=61,lift_joint_observed_score_floor_scenarios=27,
        nulls_are_derived_scores_not_observed_physical_failures=True,
        small_action_large_score_0_1_examples_found=False)
    with (OUT/'interpretation.json').open('x') as f:json.dump(interpretation,f,indent=2)
    lines=['# A/B 독립 평가 후속 분석 — 영역별 성능·null 통일','',
        f'평가 원본: `{config["source"]}/` (실제 완료 파일·종료시각으로 확인).',
        'A: `analysis/a1_a4_20261117T103914Z/`, B: `analysis/b1_b5_20261117T112513Z/`.',
        '**최신 사용자 승인 적용:** Lift·Push 모두 원래 유효 J 유지, 원래 null만 새 파생 J=0.',
        '원래 null·오류·기존 분석 점수를 보존했다. Task별 98개 대응 시나리오, 총588행이다.',
        '원래 null은 Lift6개(조건별2개), Push18개(조건별6개)이며 기존 파일·모델은 변경하지 않았다.',
        '', '## 1. null=0 적용 전후 평균 J','',
        '| Task | 조건 | 이전 평균(n) | 통일 후 평균(n) | 변화 |',
        '|---|---|---:|---:|---:|']
    for task in ('lift','push'):
        for c in ('C0','C1','C2'):
            r=d[task]['condition_means_before_after'][c]
            lines.append(f'| {task} | {c} | {r["previous_mean"]:.6f} ({r["previous_n"]}) | {r["unified_mean"]:.6f} (98) | {r["mean_change"]:+.6f} |')
    lines+=['','Lift의 조건 순위는 유지되며, 이전에 제외했던 공통2개 시나리오의 0 추가로 평균만 약 .0145 낮아졌다.',
        'Push는 이미 null=0이었으므로 변화가 없다. 원래 관측된 J=0과 null에서 만든 0은 구분해야 한다.',
        '', '## 2. 대응 점수 차이 분포·불확실성','',
        'Δ10=C1−C0, Δ20=C2−C0, Δ12=C1−C2. 부호는 정확한 >0/<0/==0이며 임의 반올림으로 0을 만들지 않았다.',
        '| Task | 차이 | 평균 | 중앙값 | 양/음/0 | 평균 절대차 | 평균의 bootstrap 95% CI |',
        '|---|---|---:|---:|---|---:|---|']
    for task in ('lift','push'):
        for contrast in ('D10','D20','D12'):
            r=d[task]['paired_contrasts'][contrast];lo,hi=r['bootstrap_CI95']
            lines.append(f'| {task} | Δ{contrast[1:]} | {r["mean"]:+.6f} | {r["median"]:+.6f} | {r["positive"]}/{r["negative"]}/{r["zero"]} | {r["mean_absolute_difference"]:.6f} | [{lo:+.6f}, {hi:+.6f}] |')
    lines+=['', 'Bootstrap은 **같은 시나리오의 세 조건을 함께** 98개 복원추출한 10,000회 percentile CI, seed20261118이다.',
        '세 차이에 동일한 복원추출 인덱스를 사용했다. 점별 CI이며 동시 신뢰구간·추가 통계검정은 아니다.',
        '84개 균등표본+14개 고정 경계 시나리오가 섞인 경험적 분포의 탐색적 CI다. 순수 균등 prior 전체나 실물 모집단의 정확한 신뢰구간으로 해석하지 않는다.',
        'Lift Δ20에서 개선 관측이 0회라 CI 상한도 0이다. 이것이 미관측 영역에서의 개선 불가능성을 증명하지는 않는다.',
        '', 'Lift의 Δ20=0 95개 중 **93개는 양쪽 원래 유효 J가 같고, 2개는 양쪽 null→0**이다.',
        'Push의 각 차이=0 6개는 **모두 양쪽 원래 null→0**이며 실제 관측된 동등 점수가 아니다.',
        '이전/통일 후 대응 평균차도 results.json에 저장했다. Lift의 대응 n은96→98, Push는98 유지다.',
        '', '## 3. 물성별 낮음·중간·높음 영역','',
        '승인 범위의 폭을 3등분했다. 낮음/중간은 상한 미포함, 높음은 최종 상한 포함이다.',
        '- 질량[g]: [10,73.3333), [73.3333,136.6667), [136.6667,200]',
        '- k_eff[N/mm]: [.3,.5333333), [.5333333,.7666667), [.7666667,1]',
        '- μ_table: [.1,.4), [.4,.7), [.7,1]',
        '', '| Task | 물성 | 영역 | n | C0 | C1 | C2 | Δ10 | Δ20 | Δ12 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    names={'mass_kg':'질량','keff_N_mm':'강성','mu_table':'마찰'}
    bands={'low':'낮음','middle':'중간','high':'높음'}
    for r in regions:
        means=' | '.join(f'{float(r[k]):.6f}' for k in ('C0_mean','C1_mean','C2_mean'))
        diffs=' | '.join(f'{float(r[k]):+.6f}' for k in ('D10_mean','D20_mean','D12_mean'))
        lines.append(f'| {r["task"]} | {names[r["property"]]} | {bands[r["band"]]} | {r["n"]} | {means} | {diffs} |')
    lines+=['', '**관측:** Lift C2−C0는 9개 모든 주변 구간에서 0 이하이고, C1의 일부 양수 구간도 최대 약 .00131이다.',
        'Push C1−C0는 9개 모든 주변 구간에서 음수다. Push C2−C0는 낮은 질량 +.003084, 중간 질량 +.002293, 높은 질량 −.003976이다.',
        '이는 표본 내 주변 평균이다. 구간당23–41개이고 다른 물성 구성과 경계 표본이 함께 달라져, 물성의 인과 효과나 일반적인 유리 영역으로 단정하지 않는다.',
        'Lift에서는 전체 비영 차이 자체가3–7개뿐이다. 구간별 비영 수·null 수는 regions.csv에 보존했다. 27개 조합 구간과 영역별 추가 검정은 하지 않았다.',
        '', '## 4. 평균 차이가 작은 이유 — 관측과 추론 구분','',
        '**확인된 사실**',
        '- Lift는 세 조건 모두 J=1인 시나리오61개, 모두 파생J=0인 시나리오29개다. 후자의2개는 전부 null이고, 27개만 관측된 0이다. 관측값만으로도88개가 공동 상한/하한에 놓인다.',
        '- Lift C1/C2의 선택 행동이 정확히 같은 시나리오51개(원래 null 포함)가 있다. 행동이 달라도 J 상한1에 도달하는 사례가 있어 점수 구분이 작다.',
        '- Lift Δ10은 91개가0이고, 나머지 소수 차이의 양 기여 +.000834와 음 기여 −.000864도 상쇄된다. Δ20은 양수가 없으므로 상쇄가 아니라 대부분 동일하고3개만 낮아진 경우다.',
        '- Push C2−C0는 양52/음40이고 평균 절대차도 .003898로 작다. +.002229와 −.001669의 기여가 상쇄되어 평균 +.000560이 된다. 큰 이득/손실의 상쇄만으로 설명할 수는 없다.',
        '- Push C1−C2는 양18/음74로 음의 방향이 우세하다. 전체 평균 −.019875의 CI도 음수 범위다. 이는 이 경험적 평가 분포의 결과이며 지역별·실물 일반화 결론은 아니다.',
        f'- Push 원래 유효92쌍에서 점별 MLP 예측 C1−C2 평균은 +.044266인데 실제 차이는 {observed_gap:+.6f}다. 74쌍에서 예측은 C1을 높게, 실제는 C1을 낮게 평가했다(예측차>.001·실제차<−.01인 것은57쌍). 현재 모델의 지역적 행동 순위 오류가 직접 관측됐다.',
        '', '**추론 가능한 원인과 한계**',
        '- Lift의 점수 상한/하한 및 동일 행동 선택이 작은 조건 차이에 기여한다. 일부 유지 비율 차이는 MLP 출력이 거의1로 포화된 구간에서 잘 구분되지 않는다.',
        '- Push는 정보 부족만으로 C1 저하를 설명할 수 없다. 현재 MLP가 선택 행동 주변의 실제 순위를 잘못 예측하는 것이 개선 대상으로 보인다. 학습 표본 부족·모델 구조·최적화의 탐색 편향 중 어느 것이 근본 원인인지는 이 결과만으로 분리할 수 없다.',
        '- 행동 3개가 함께 달라져 속도·높이·offset 또는 파지력·높이·가속도 하나를 원인으로 지목할 수 없다. 수치 무효를 물리적 실패와 동일시하지 않는다.',
        '', '## 5. 대표 시나리오와 선택 행동','',
        'Lift 행동=(F[N], h/H, a[m/s²]), Push 행동=(v[m/s], h/H, offset/W).',
        '점별 예측은 f(실제θ,u), 기대값은 선택 시 물성 조합 평균이다. C0/C2에서 두 값은 다를 수 있다.',
        '아래 사례의 모든 조건은 원래 null이 아니고 status=completed, failure_reason 없음이다. 점수가1보다 작아도 별도 실패 이벤트가 없는 경우가 있다.']
    selected=[('lift','S046'),('lift','S011'),('lift','S070'),('push','S042'),('push','S095'),('push','S018')]
    for task,sid in selected:
        case=next(r for r in rep[task] if r['scenario_id']==sid)
        prop=case['properties'];delta=case['differences']['D12']
        lines+=['',f'**{task} {sid}** — m={prop["mass_kg"]*1000:.4f}g, k={prop["keff_N_mm"]:.6f}N/mm, μ={prop["mu_table"]:.6f}; Δ12={delta:+.6f}; 정규화 행동 거리={case["C1_C2_action_distance"]:.6f}.','',
            '| 조건 | 실제 단위 행동 3개 | 점별 예측 | 선택 기대값 | 관측 J=파생 J |','|---|---|---:|---:|---:|']
        for c in ('C0','C1','C2'):
            r=case['conditions'][c]
            assert r['status']=='completed' and not r['original_null'] and r['failure_reason'] is None
            actions=', '.join(f'{v:.6f}' for v in r['action'].values())
            lines.append(f'| {c} | ({actions}) | {r["point_prediction"]:.9f} | {r["selection_expected_prediction"]:.9f} | {r["J"]:.6f} |')
        if (task,sid)==('lift','S046'):
            lines+=['', '행동 거리 .00720으로 작지만 J 차이는 .05825다. Q_shape는 모두1이며 차이는 R_hold(C0 .963125/C1 1/C2 .94175)에 있다. 이는 Lift에서 관측된 작은 행동 차이 사례 중 최대 점수 차이다. 특정 행동 축이 원인이라고는 확정하지 않는다.']
        elif (task,sid)==('lift','S070'):
            lines+=['', '행동 거리 .28929인데 J는 모두1이다. 원래 R_hold와 Q_shape 모두 상한에 도달한 사례다.']
        elif (task,sid)==('push','S042'):
            lines+=['', 'C1의 MLP 예측은 높지만 실제 J는 C2보다 .09545 낮다. 기록된 위치오차는 C1 3.0039mm/C2 1.9824mm다. 조건별 행동 변화의 인과 기여는 분리하지 않았다.']
        elif (task,sid)==('push','S018'):
            lines+=['', '행동 거리 .81472로 크지만 관측 J 차이는 .00329뿐이다. 위치오차는 C1 .4520mm/C2 .3790mm다.']
    lines+=['', '**사례 분류:** 큰 행동 차이(≥.20)·유사 관측 점수차(≤.01)는 Lift2개, Push13개다.',
        '작은 행동 차이(≤.05)·큰 점수차(≥.10)에 해당하는 사례는 **두 Task 모두0개**다. Lift S046의 .05825는 이 기준의 큰 점수차 사례가 아니다.',
        '이 절단값은 사례 설명용이며 연구 성공·허용오차·비열등성 기준을 새로 정한 것이 아니다.',
        '', '## 6. 향후 개선·추가 실험 판단','',
        '- **지금 대규모 추가 수집이나 전체 재학습을 곧바로 시작할 근거는 부족하다.** 주변 구간 분석에서 큰 C2 개선 영역은 관측되지 않았다.',
        '- **MLP 개선 검토의 우선순위는 Push의 지역적 행동 순위/보정 오류다.** 기존 학습 데이터의 선택 행동 근방 분포와 국소 오차를 먼저 점검하는 것이 타당하다. 이번에는 모델을 재학습·변경하지 않았다.',
        '- Lift는 상한/하한 밖의 소수 유지 비율 사례가 핵심이다. 작은 행동 변화에 따른 R_hold 차이의 원인을 밝히려면 추후 승인된 소수 대조 실험이 필요할 수 있으나, 현재 결과만으로 필요성을 확정하거나 재실행하지 않았다.',
        '- 지역별 이득의 재현성·인과 효과나 실물 성능을 주장하려면 새 독립 평가 또는 실제 probing 오차를 포함한 검증이 필요하다. 현재 자료를 학습·튜닝에 사용하면 같은 자료를 다시 독립 최종 평가로 주장할 수 없다.',
        '', '**산출물·보존:** results.json/mean_changes.csv, paired_scenarios.csv, regions.csv, representatives.json, derived_scores.json/CSV, bootstrap.npz 및 분석 설정·입력 해시.',
        '단위 검사4개와 읽기 전용 독립 검토를 통과했다. 기존 A/B·평가 최상위75개 파일과 사용한 원시 summary30개 내용 해시가 불변이었다.',
        '새 MuJoCo·모델 추론/학습·Sobol·Insertion·27영역 분석·추가 통계검정은 수행하지 않았다.']
    (OUT/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print('Rendered one report; all statistics reuse the saved paired analysis.')


if __name__=='__main__':main()
