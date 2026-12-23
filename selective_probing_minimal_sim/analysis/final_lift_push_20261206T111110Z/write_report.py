"""Generate one integrated final report after the sealed pipeline finishes."""
import json
from pathlib import Path
import subprocess
import sys
import time

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
ART=OUT/'analysis'
PUSH=ROOT/'data_collection/push_saltelli_final_20261206T111110Z'
TRAIN=OUT/'push_mlp'
DEPLOY=ROOT/'deployment/lift_push_selector_final_20261206T111110Z'
BASE_LIFT=ROOT/'validation/lift_hurdle_push_20261206T081004Z/lift'
REPORT=OUT/'FINAL_LIFT_PUSH_SIMULATION_AND_SELECTOR_REPORT.md'
LABELS={'mass_kg':'질량','keff_N_mm':'유효 강성','mu_table':'테이블 유효 마찰',
        'grip_force_N':'정상력 합','height_ratio':'접촉 높이','acceleration_m_s2':'상승 가속도',
        'speed_m_s':'Push 명령 속도','lateral_offset_ratio':'측방 Offset'}


def read(path):
    return json.loads(path.read_text())


def fmt(x, places=5):
    return 'N/A' if x is None else f'{x:.{places}f}'


def code(lines):
    return ['```bash',*lines,'```','']


def link(path):
    return f'[{path.name}](<{path.resolve()}>)'


def figures(paths):
    return [f'- {link(p)}' for p in sorted(paths)]+['']


def collection_stats():
    manifest=read(PUSH/'collection_manifest.json')
    rows=[read(p) for p in sorted((PUSH/'rows').glob('*.json'))]
    finished=[row for row in rows if row['state']=='finished']
    results=[row['result'] for row in finished]
    valid=sum(r['J'] is not None for r in results)
    reasons={}
    for r in results:
        if r.get('J') is None:
            key=r.get('failure_reason') or r.get('error') or r['status']
            reasons[key]=reasons.get(key,0)+1
    seconds=time.time()-manifest.get('first_started_at_unix',time.time())
    runtime=read(PUSH/'runtime.json')
    if runtime.get('ended_at_unix') and manifest.get('first_started_at_unix'):
        seconds=runtime['ended_at_unix']-manifest['first_started_at_unix']
    return dict(planned=manifest['planned_total'],finished=len(finished),valid=valid,null=len(results)-valid,
                reasons=reasons,numerical=sum(r.get('status')=='numerical_invalid' for r in results),
                physical=sum(r.get('status') in ('physical_stop','completed_physical_failure','geometry_blocked') for r in results),
                incomplete=manifest['planned_total']-len(finished),wall_hours=seconds/3600)


def selector_cli(task,c,c2):
    values={'mass_kg':.105,'keff_N_mm':.65,'mu_table':.55}
    estimates={} if c=='C0' else values if c=='C1' else {c2:values[c2]}
    return (f"python -B run_selector.py --task {task} --condition {c} "
            f"--estimates '{json.dumps(estimates,separators=(',',':'))}' --seed 20261124")


def ranges():
    lines=['## 2. 최종 물성 및 행동 범위','',
           '| 변수 | Lift | Push |','|---|---|---|',
           '| 질량 | 0.010–0.200 kg | 0.010–0.200 kg |',
           '| 목표 유효 강성 | 0.30–1.00 N/mm | 0.30–1.00 N/mm |',
           '| 테이블 유효 마찰 | 0.10–1.00 | 0.10–1.00 |',
           '| 행동 1 | 양측 정상력 합 0.30–6.00 N | 명령 속도 0.05–2.00 m/s |',
           '| 행동 2 | 파지 높이 0.55–1.00 H | 접촉 높이 0.55–0.90 H |',
           '| 행동 3 | 상승 가속도 0.05–0.20 m/s² | 측방 Offset −0.15–+0.15 W |','',
           '입력은 기존 독립 균등분포다. 기존 Push의 0.01–0.05 m/s에 해당하는 정규화 설계 좌표를 신규 속도에 재매핑했다. 나머지 입력·초기 정렬·제어·물리·점수식은 기존 설정을 유지했다. Push 속도는 목표 EE 위치 명령의 속도다.','']
    return lines


def model_section():
    lift=read(BASE_LIFT/'final_training.json')
    train=read(TRAIN/'final_training.json')
    cm=read(TRAIN/'comparison_metrics.json')
    l=lift['training_metrics']; p=train['training_metrics']['overall']
    label={'M0':'M0 MSE','A':'Model A Soft-label BCE','B':'Model B Hurdle'}
    lines=['## 5. 최종 MLP','',
           f"**Lift 최종 Model B**는 기존 Gate·Quality 6→32→16→1을 재사용했다. 두 네트워크의 은닉 활성화는 tanh, 출력 sigmoid, 전체 1,538개 파라미터다. Gate는 J>0의 이진 BCE, Quality는 양수 J의 Soft-label BCE를 사용했다. LR {lift['lr']}, Gate {lift['epochs']['gate']} epoch, Quality {lift['epochs']['quality']} epoch였다. 전체 학습 R² {fmt(l['R2'])}, MAE {fmt(l['MAE'])}, RMSE {fmt(l['RMSE'])}. {link(BASE_LIFT/'lift_hurdle_final.npz')}",'',
           'Push는 기존 M0/A/B 구현과 개발 102블록 816행·보류 26블록 208행 분할을 재사용했다. 기존 고정 초기화 seed 20262124, Adam, 배치 64, 가중치 L2 0.0001, 검증 간격 10, patience 150, 최대 2,000 epoch를 유지했다. LR .001·.003과 3-fold의 총 18개 비교로 각 모델의 설정을 고정했다. 높은 J 기준은 0.90 이상이다.','',
           '| 모델 | 보류 R² | MAE | RMSE | 높음 MAE | 보류 Top-1 Regret | 보류 순위 정확도 | 개발 OOF Regret | C0/C1/C2 (ms) |',
           '|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for name in ('M0','A','B'):
        x=cm['models'][name]
        h=x['scores']['heldout']; score=h['overall']; r=h['ranking']
        times=' / '.join(fmt(x['selector_timing'][k]['selector_elapsed_s']*1000,2) for k in ('C0','C1','C2'))
        lines.append(f"| {name} | {fmt(score['R2'])} | {fmt(score['MAE'])} | {fmt(score['RMSE'])} | "
                     f"{fmt(h['subgroups']['high_J_ge_0p90']['MAE'])} | {fmt(r['mean_top1_regret'])} | "
                     f"{fmt(r['pairwise_accuracy']*100,2)}% | {fmt(x['scores']['development_oof']['ranking']['mean_top1_regret'])} | {times} |")
    win=train['model']
    sample=cm['models'][win]['scores']['heldout']['ranking']
    lines += ['',f"보류 순위는 동일한 물성을 가진 {sample['groups']}개의 블록 내 그룹에서 실제 행동 후보만 비교했다. "
               '모델 선택은 보류 Top-1 Regret 최소를 1차 기준으로 정했고, 동률이면 순위 정확도, RMSE, 계산 시간을 순서대로 고려했다.',
              f"**Push 최종 {label[win]}**. 아키텍처 `{'→'.join(map(str,train['architecture']))}` × {train['networks']}, "
              f"{train['parameters']:,}개 파라미터, LR {train['lr']}, epoch {train['epochs']}. "
              f"전체 1,024행 재학습 R² {fmt(p['R2'])}, MAE {fmt(p['MAE'])}, RMSE {fmt(p['RMSE'])}였다. "
              '두 최종 모델의 전체 학습 점수는 각각 학습 적합도다. Push 보류 점수는 816행 비교 모델의 결과다.',
              f"비교와 최종 학습 총 {fmt(train['total_elapsed_s'],2)} s, 최종 refit {fmt(train['elapsed_s'],2)} s. "
              f"{link(TRAIN/'push_final.npz')} · {link(TRAIN/'comparison_metrics.json')} · {link(TRAIN/'final_training.json')}",'']
    return lines+figures(TRAIN.glob('0*.png'))


def selector_sections():
    bench=read(DEPLOY.with_suffix('.relocation_verification.json'))
    tests=bench['cases']
    choices={row['task']:row['c2_property'] for row in tests}
    lines=['## 6. C0/C1/C2 행동 선택 프로그램','',
           '정규화된 행동의 예측 J를 물성 조합별로 계산하고 동일 가중치 평균을 Multi-start Adam으로 최대화한다. '
           '종래와 같이 미측정 물성마다 끝점 포함 10개 등간격 점을 놓고, 시작점 8개, seed 20261124, 학습률 .03, 갱신 50회, [0,1] 투영 및 최고 방문값을 사용한다. '
           'Hurdle은 각 물성 조합에서 Gate×Quality를 계산한 뒤 평균한다. C0는 물성 0개 입력·1,000조합, C1은 물성 3개·1조합, C2는 해당 C2 물성 하나·100조합이다. 입력 단위는 kg, N/mm, 무차원이며 학습 범위 밖의 입력을 거부한다.','',
           '| 태스크 | 조건 | 모델 | 최적 행동 (정의 순서) | 기대 J | 조합 | ms |',
           '|---|---|---|---|---:|---:|---:|']
    for row in tests:
        actions=' · '.join(f"{fmt(v,4)} {row['action_units'][k]}" for k,v in row['action_physical'].items())
        lines.append(f"| {row['task']} | {row['condition']} | {row['model_name']} | {actions} | "
                     f"{fmt(row['predicted_expected_score'])} | {row['property_combinations']} | {fmt(row['selector_elapsed_s']*1000,2)} |")
    lines += ['',*code([f'cd {DEPLOY}',
                        'export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1',
                         *[selector_cli(t,c,choices[t]) for t in ('lift','push') for c in ('C0','C1','C2')]]),
              '행동 계산 예시는 고정된 대표 입력을 쓴 오프라인 계산이다. 프로그램이 계산한 기대 J는 시뮬레이터 관측값과 구분한다.','']
    return lines


def viewers():
    out=read(OUT/'viewer_cases.json')
    lines=['## 7. 복원된 기존 Viewer','']
    commands=[f'cd {ROOT}']
    for task in ('lift','push'):
        for label,case in out[task]['cases'].items():
            if case:
                sid=case['sample_id']
                lines.append(f"- {task} {label} · `{sid}`, J={fmt(case['J'])}, `{case['status']}`.")
                commands.append(f"/home/rllab/selective_probing_sim/.venv/bin/python -B minimal_scene/replay_episode.py {case['path']}")
            else:
                exists=out[task]['category_counts_in_search'][label]>0
                lines.append(f"- {task} {label} · "+('기록은 있으나 재생할 완료 궤적이 없다.' if exists else '해당 결과가 없다.'))
    return lines+['']+code(commands)


def deployment():
    tar=DEPLOY.with_suffix('.tar.gz')
    files='\n'.join(str(x.relative_to(DEPLOY)) for x in sorted(DEPLOY.rglob('*'))
                    if x.is_file() and '__pycache__' not in x.parts)
    return ['## 8. 노트북 이전 패키지','',
            f'이전용 압축 파일 {link(tar)}. 설치·API·6개 실행 예시는 {link(DEPLOY/"README.md")}에 있다. 압축 파일과 SHA-256 파일을 함께 전달하고, 대상 노트북에서 압축을 풀어 의존성을 설치한다. 데이터·궤적·MuJoCo 및 ROS/CAN 코드는 패키지에 포함하지 않았다. 파일 전송은 하지 않았다.','',
            '```text',files,'```','']


def sensitivity_and_pca():
    sobol=read(ART/'sobol_summary.json')
    lines=['## 3. 직접 Sobol','',
           '실측 Saltelli J로 6개 변수의 Sᵢ와 STᵢ를 계산했다. 설계는 D=6, N=128, 블록당 A·AB₀…AB₅·B의 8행이다. 승인된 수치·물리 실패의 null→0은 파생 점수에만 적용했다. 95% 구간은 기존 코드의 완전 블록 bootstrap 20,000회다.','']
    for task in ('lift','push'):
        s=sobol[task]
        lines += [f'### {task.title()}','',
                  '| 변수 | Sᵢ | 95% 구간 | STᵢ | 95% 구간 |','|---|---:|---|---:|---|']
        for e in s['estimates']:
            s1_ci='–'.join(fmt(v) for v in e['S1_CI95'])
            st_ci='–'.join(fmt(v) for v in e['ST_CI95'])
            lines.append(f"| {LABELS[e['variable']]} | {fmt(e['S1'])} | {s1_ci} | {fmt(e['ST'])} | {st_ci} |")
        c2=LABELS[s['selected_C2_property']]
        margin=s['top_minus_second_ST']
        ci=s['top_minus_second_CI95']
        lines += ['',f"**{task.title()} C2는 {c2}.** 세 물성 안에서 ST 점추정 1위를 사용했다. "
                     f"2위와의 ST 차는 {fmt(margin)}, 95% 구간은 [{fmt(ci[0])}, {fmt(ci[1])}]다. "
                     +('구간이 0을 포함하므로 1·2위 순위에는 불확실성이 있다.' if ci[0]<=0<=ci[1] else ''),'']
    prev=read(ROOT/'analysis/lift_push_resume_20261123T061755Z/push_sobol.json')
    lines += ['| Push 입력 | 구 속도 Sᵢ → 신 속도 Sᵢ | 구 속도 STᵢ → 신 속도 STᵢ |','|---|---:|---:|']
    pe={e['variable']:e for e in prev['estimates']}
    for e in sobol['push']['estimates']:
        old=pe[e['variable']]
        lines.append(f"| {LABELS[e['variable']]} | {fmt(old['S1'])} → {fmt(e['S1'])} | "
                     f"{fmt(old['ST'])} → {fmt(e['ST'])} |")
    lines += ['', f"구 속도 조건의 Push C2는 {LABELS[prev['property_ST_rank'][0]]}였다. "
                   f"{link(ART/'sobol_summary.json')} · {link(ART/'sobol_indices.csv')} · {link(ART/'push_previous_sobol_comparison.csv')}",'']
    lines+=figures(ART.glob('*sobol*.png'))
    lines+=['## 4. 선형 PCA','',
            '각 태스크의 입력 6개를 연구 범위로 [0,1]에 정규화한 뒤 평균 중심화해 선형 PCA를 적용했다. J는 입력에서 제외했고 그림에서 유효 양수 점수에 색을 사용했다. 유효 J=0과 원본 null은 다른 기호로 표시했다.','']
    for task in ('lift','push'):
        s=read(ART/f'{task}_pca_summary.json')
        variance=s['explained_variance_ratio']
        cumulative=s['cumulative_explained_variance_ratio']
        load=s['PC1_PC2_PC3_loadings']
        lines += [f'### {task.title()}','',f"PC1·PC2의 누적 설명분산 {cumulative[1]*100:.2f}%, PC1–3 누적 {cumulative[2]*100:.2f}%.",'',
                  '| PC | 설명분산 | 누적 설명분산 |','|---|---:|---:|']
        lines += [f'| PC{i+1} | {v*100:.2f}% | {c*100:.2f}% |' for i,(v,c) in enumerate(zip(variance,cumulative))]
        lines += ['','| 입력 | PC1 loading | PC2 loading | PC3 loading |','|---|---:|---:|---:|']
        for col,x in enumerate(s['input_columns']):
            lines.append(f"| {LABELS[x]} | {' | '.join(fmt(load[i][col],4) for i in range(3))} |")
        largest=[LABELS[s['input_columns'][max(range(6),key=lambda col:abs(load[i][col]))]] for i in range(3)]
        lines+=['',f"PC1부터 PC3까지 절댓값이 가장 큰 loading은 각각 {', '.join(largest)}다. "
                    'PCA는 입력 설계의 분산 구조를 묘사한다. 점수 민감도와 C2는 Sobol 결과를 따른다.','',
                ' · '.join(link(ART/f'{task}_pca_{suffix}') for suffix in ('2d.png','3d.png','variance_loadings.png','explained_variance.csv','loadings.csv','coordinates.csv')),'']
    return lines


def push_tracking():
    s=read(OUT/'push_tracking_summary.json')
    high=s['1.50_to_2.00']
    low=s['0.05_to_0.15']
    parts=[f"본수집 {s['episodes']:,}회 중 Push 단계의 실제 속도 관측은 {s['with_push_steps']:,}회에 기록했다."]
    for label,result in [('0.05–0.15',low),('1.50–2.00',high)]:
        if result['n']:
            parts.append(f"명령 {label} m/s 구간 {result['n']}회에서 실제 최대 손목 속력 중앙값 "
                         f"{result['max_wrist_speed_m_s']['median']:.3f} m/s, 최대 위치 추종 오차 중앙값 "
                         f"{1000*result['max_wrist_tracking_error_m']['median']:.2f} mm였다.")
    parts.append(f"{link(OUT/'push_score_and_tracking.csv')} · {link(OUT/'push_tracking_summary.json')}")
    return ' '.join(parts)


def main():
    stats=collection_stats()
    assert stats['planned']==1024 and stats['finished']==1024 and stats['incomplete']==0, stats
    subprocess.run([sys.executable,'-B',str(ART/'plot_sobol.py')],check=True)
    subprocess.run([sys.executable,'-B',str(ART/'plot_pca_details.py')],check=True)
    old=read(ART/'sobol_summary.json')['lift']['score_counts']
    pmeta=read(ART/'sobol_summary.json')['push']['score_counts']
    assert pmeta['rows']==stats['finished'] and pmeta['raw_null']==stats['null']
    lines=['# Lift / Push 최종 시뮬레이션 및 행동 선택 시스템','',
           '## 1. 전체 연구 진행 결과','',
           '| 태스크·데이터 | Saltelli 행 | 유효 원본 J | 원본 null | 미완료 |',
           '|---|---:|---:|---:|---:|',
           f"| Lift 기존 데이터 | {old['rows']} | {old['raw_valid']} | {old['raw_null']} | 0 |",
           f"| 신규 Push | {stats['finished']} | {stats['valid']} | {stats['null']} | {stats['incomplete']} |",'',
           f"신규 Push 수집 시작부터 종료까지 {stats['wall_hours']:.2f}시간. 수치 실패 {stats['numerical']}회, 물리 실패 상태 "
           f"{stats['physical']}회. Lift 신규 실행 0회이며 기존 대응 평가의 288회와 중단 6회는 보존했다. "
           '기존 무효 원자료를 수정하지 않았으며 미완료는 학습·Sobol에 넣지 않았다.','',
           f"Push 원본 null 비율은 {100*stats['null']/stats['finished']:.1f}%다. 신규 Sobol과 MLP는 "
           '승인된 실패에 0을 부여한 파생 응답을 사용하므로 실패 위험과 유효 완료 시의 점수 차이를 함께 반영한다.','',
           f"신규 Push seed 2026112204와 기존 정규화 표본을 사용했다. 1,024개 고유 행의 완료 봉인, 보정 및 실행 설정은 {link(PUSH/'collection_manifest.json')}에서 추적한다. "
           f'실행 결과와 원본 예외는 {link(PUSH/"results.csv")} 및 {link(ART/"push_scores.csv")}에 있다.','',
           '| Task | 완료 결과 |','|---|---|',
           '| T1 | 기존 Lift 최종 Model B 재사용 |','| T2 | 신규 Push Saltelli 1,024회 완료 |',
           '| T3 | 기존 Lift·신규 Push 직접 Sobol 및 C2 확보 |','| T4 | Lift·Push 선형 PCA |',
           '| T5 | Push M0/A/B 비교 및 최종 전체 데이터 학습 |','| T6 | 공통 선택기 6가지 오프라인 실행 |',
           '| T7 | MuJoCo가 없는 Ubuntu 이전용 패키지 |','| T8 | 보고서·대표 Viewer 명령·기존 연구 문서 |','',
           *ranges(),*sensitivity_and_pca(),*model_section(),*selector_sections(),*viewers(),*deployment(),
           '## 9. 남은 문제점 및 후속 연구','',
           '- '+push_tracking()+' 2.00 m/s 명령의 고정 조건 파일럿에서 최대 실제 손목 속력은 약 0.656 m/s였다. 명령 속도와 관측 속도를 구분한다.',
           '- 신규 Push 최종 모델의 오프라인 평가를 완료했다. 최종 모델이 제안한 행동에 대한 추가 MuJoCo 대응 평가와 C0/C1/C2 물리 비교는 이번 범위에 없었다.',
           '- 실물 PiPER에서 측정 물성의 보정·단위, 추정값의 유효 범위, 시뮬레이션의 정상력 및 목표 속도와 실제 명령·동작의 대응, 동작 안전 한계를 확인해야 한다. 이 패키지는 행동변수를 계산한다.',
           '- 반복 검증용 자료, 운영 이전 이전본, 원본 scores·trajectory를 보존했다.','']
    with REPORT.open('x') as stream:
        stream.write('\n'.join(lines))
    print('\n'.join(lines))
    print(f'PACKAGE_ABSOLUTE_PATH={DEPLOY.with_suffix(".tar.gz").resolve()}')
    print(f'REPORT_ABSOLUTE_PATH={REPORT.resolve()}')


if __name__=='__main__':
    main()
