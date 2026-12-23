"""Assemble the single integrated report from the sealed experiment outputs."""
import json
from pathlib import Path
import argparse
import os
import subprocess
import sys
import time

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
LIFT=OUT/'lift'
PUSH=OUT/'push'
REPORT=OUT/'LIFT_HURDLE_FINAL_AND_PUSH_PILOT_REPORT.md'
CONDS=('C0','C1','C2')


def read(path):
    return json.loads(path.read_text())


def fmt(value, places=5):
    return 'N/A' if value is None else f'{value:.{places}f}'


def code(text):
    return ['```bash',*text.splitlines(),'```','']


def pct(value):
    return 'N/A' if value is None else f'{100*value:.1f}%'


def push_section(p):
    runs=p['runs']
    table=[
        '## 4. Push 파일럿 6회','',
        '이전 스트레스 시험에 사용한 `push_0480`의 정확한 입력과 보정 파일을 재사용했다. 표의 속력과 방향 속도는 명령 Push 구간에서 매 물리 스텝을 관측했다. 해제 구간의 속도는 별도로 기록했다. 질량 156.9174 g, 목표 강성 0.629346 N/mm, 테이블 마찰 0.602404, 높이 0.767905 H, 오프셋 −0.018197 W는 표시용으로 반올림했다.','',
        '| 명령 (m/s) | 최대 EE 속력 (m/s) | +X 평균 (m/s) | 최종 오차 (mm) | Q_pos | J | 상태 |',
        '|---:|---:|---:|---:|---:|---:|---|',
    ]
    for r in runs:
        table.append('| ' + ' | '.join([fmt(r['command_speed_m_s'],2),fmt(r['actual_max_speed_m_s'],4),
            fmt(r['push_direction_mean_speed_m_s'],4),fmt(r['final_target_position_error_mm'],3),
            fmt(r['Q_pos']),fmt(r['final_J']),r['episode_status']]) + ' |')
    table += ['','| 명령 (m/s) | 물체 이동 XYZ (mm) | 낙하 / 계수 | 재접촉 | 최대 적용 침투 (mm) | 관측 최소 flex 체적비 |',
              '|---:|---|---|---:|---:|---:|']
    for r in runs:
        xyz=r['evaluated_object_displacement_mm']
        table.append('| ' + ' | '.join([fmt(r['command_speed_m_s'],2),
            '('+', '.join(fmt(x,3) for x in xyz)+')' if xyz is not None else 'N/A',
            f"{r['fall_flag']} / {r['fall_multiplier']}" if r['fall_flag'] is not None else 'N/A',
            str(r['pre_evaluation_recontacts']) if r['pre_evaluation_recontacts'] is not None else 'N/A',
            fmt(r['max_applied_penetration_mm'],3),fmt(r['minimum_observed_flex_volume_ratio'],3)]) + ' |')
    numerical=sum(r['episode_status']=='numerical_invalid' for r in runs)
    physical=sum(r['episode_status'] in ('physical_stop','completed_physical_failure','geometry_blocked') for r in runs)
    valid=sum(r['score_valid'] is True for r in runs)
    table += ['',f'시험 {len(runs)}회에서 유효 J {valid}회, 수치 실패 {numerical}회, 물리 실패 상태 {physical}회를 기록했다.',
        'EE 위치·속도와 목표 위치의 기준은 기존 제어기가 명령하는 link6 원점이다. 각 스텝에서 목표·실제 위치, +X 속도·전체 속력, 물체 질량가중 이동 속도, 목표 추종 오차 및 시뮬레이션 팔 액추에이터 토크를 보존했다. Q_pos는 최종 목표 XY 오차의 위치 점수이며, 낙하 계수와 해제 평가를 거쳐 최종 J가 기록된다. [케이스별 결과](push/p1_results.json) · [수치 및 동일 초기상태 검증](push/verification.json)','']
    for r in runs:
        if r['episode_status']!='completed':
            table.append(f"- {r['case']} 종료 단계 `{r['termination_phase']}`, 원인 {r['physical_stop_reason'] or r['exception'] or '기록 확인'}.")
    if runs:
        tail=runs[-1]
        table += [
            '', f"상한 명령 {fmt(tail['command_speed_m_s'],2)} m/s에서 실제 +X 평균은 "
            f"{fmt(tail['push_direction_mean_speed_m_s'],4)} m/s였다. "
            f"명령 중 최대 위치 추종 오차는 {fmt(tail['push_max_tracking_error_mm'],2)} mm, "
            f"해제 이후 최대 속력은 {fmt(tail['release_actual_max_speed_m_s'],4)} m/s였다. "
            f"명령 단계 종료 시 물체는 +X로 {fmt(tail['push_phase_object_displacement_mm'][0],2)} mm 이동했다. "
            '이 결과로는 명령 주행 속도와 실제 접촉 속도를 같은 변수로 해석하기 어렵다.',
            '파일럿은 동일 대표 조건 1개에 대한 결과다. 본수집 전에는 연구 변수를 명령 속도로 해석하는 범위와 안정성·추종 유효성 기준을 명시할 것을 권고한다. 현재 결과만으로 전체 Saltelli 수집을 승인할 근거는 부족하다. 확정 범위 [0.05, 2.00] m/s를 유지하고 신규 1,024회 실행은 별도 사용자 승인에 따른다.','',
        ]
    for path in sorted((PUSH/'figures').glob('*.png')):
        table.append(f'- [{path.stem}]({path.relative_to(OUT)})')
    return table+['']


def training_section(t, a):
    return [
        '# Lift Hurdle 최종 학습·MuJoCo 대응 평가 및 Push 속도 파일럿','',
        '## 1. Lift Model B 최종 학습','',
        'Gate와 Quality는 각각 6→32→16→1, 은닉 tanh·tanh, 출력 sigmoid의 독립 MLP다. 각각 769개, 합계 1,538개의 학습 파라미터를 갖는다. Gate는 파생 J>0의 이진 BCE, Quality는 양수 J의 연속 Soft-label BCE로 학습한다. 두 출력의 곱을 최종 예측으로 사용한다.','',
        f"최종 학습은 기존 1,024행을 사용했고 Gate {t['branches']['gate']['train_rows']:,}행, Quality "
        f"{t['branches']['quality']['train_rows']:,}행이었다. 기존 원본 null {t['training_metrics']['raw_null']}행을 파생 학습 점수 0으로 유지했다. "
        f"LR {t['lr']}, Gate {t['epochs']['gate']} epoch, Quality {t['epochs']['quality']} epoch, 고정 seed {t['seed']}, "
        f"셔플 seed {t['shuffle_seed']}, 배치 64, Adam (.9, .999, ε 1e−8), 가중치 L2 0.0001을 이전 선정 그대로 적용했다. "
        '가중치는 기존 fan-in/fan-out 방식의 정규분포, bias는 0으로 초기화했다. 교차검증 및 추가 설정 탐색은 없었다.','',
        f"학습 총 {fmt(t['elapsed_s'],2)} s. 전체 학습행에 대한 R² {fmt(t['training_metrics']['R2'])}, "
        f"MAE {fmt(t['training_metrics']['MAE'])}, RMSE {fmt(t['training_metrics']['RMSE'])}였다. 모두 학습에 포함된 행의 적합도다. "
        '[Gate·Quality 체크포인트](lift/lift_hurdle_final.npz) · [학습 설정·해시](lift/final_training.json) · [정규화](lift/normalization.json)','',
        '## 2. Model B 행동 선택기','',
        '입력 순서는 질량 kg, 목표 강성 N/mm, 테이블 마찰, 파지 정상력 합 N, 높이 H 비율, 상승 가속도다. 물리→[0,1] min-max 정규화를 유지했다. 기존 endpoint 포함 등간격 10점과 등가중 평균, 시작점 8개, seed 20261124, 50회 Adam 갱신, lr 0.03 및 [0,1] 행동 투영, 방문한 점 중 최고 기대 J 반환을 재사용했다. C0는 1,000조합, C1은 전달된 세 물성 1조합, C2는 질량만 전달해 100조합을 사용했다.','',
        '각 물성 조합에서 Gate와 Quality 곱을 먼저 계산해 평균하고, 입력 미분은 이전에 검증한 곱의 미분법을 사용한다. 운영용 모델과 선택기는 보존했다. 아래 예시는 전체 체크포인트를 읽어 물리 입력 하나의 점수를 추론하고 C2 행동을 선택한다.','',
        *code(f'cd {ROOT}\nPY=/home/rllab/selective_probing_sim/.venv/bin/python\nL={LIFT.relative_to(ROOT)}\n"$PY" -B "$L/final_model.py" predict --inputs \'[[0.105,0.65,0.55,4.2,0.7,0.1]]\'\nOPENBLAS_NUM_THREADS=1 "$PY" -B "$L/final_model.py" select --condition C2 --estimates \'{{"mass_kg":0.105}}\''),
    ]


def lift_section(a):
    status=a['run']
    lines=['### 조건별 선택 연산 시간','',
        '| 조건 | 기존 MLP 중앙값 (ms) | Model B 중앙값 (ms) | 측정한 대응 호출 수 |',
        '|---|---:|---:|---:|']
    for c in CONDS:
        x=a['selector_timing'][c]
        med=[x[k]['median'] for k in ('old','new')]
        lines.append(f"| {c} | {fmt(None if med[0] is None else med[0]*1000,2)} | "
                     f"{fmt(None if med[1] is None else med[1]*1000,2)} | {x['unique_paired_measurements']} |")
    lines += ['','기존 모델의 보관된 행동을 같은 설정에서 재현하면서 두 선택기의 호출 시간을 계측했다. C0는 물성 입력이 없는 동일 선택 한 번을 98개 시나리오에 공유했고 C1·C2는 각각 98호출이다. 모델 로딩과 물리 실행은 이 시간에 포함하지 않는다.','',
        '## 3. Lift MuJoCo 대응 비교','',
        f"계획 {status['planned']}회, 종료 {status['finished']}회, 상태 `{status['phase']}`. 기존 98개 시나리오와 3가지 Oracle 조건에서 Model B 행동을 사용했다. "
        '실제 물성·시나리오 seed 2026112401·초기 상태·물리와 평가 규칙을 기존 동결 소스로 고정했다. 기존 CSV의 평균 J는 C0 0.796535, C1 0.884081, C2 0.867523이었다. 기존 모델의 물리 회차는 재실행하지 않았다.','',
        '기존 평가에서 승인된 메시 반전 null은 분석용 0으로 처리하고, 원본 null 및 다른 실패 상태는 원자료와 결과표에서 보존한다. 평균의 분모는 분석값이 있는 회차, 차이와 개선 비율의 분모는 비교 가능한 대응쌍이다. 표준편차는 표본 표준편차다.','',
        '| 조건 | 기존 평균 J | 기존 SD | Model B 평균 J | B SD | 대응 평균 B−기존 | 개선 | 악화 | 동률 | 대응쌍 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for c in CONDS:
        x=a['conditions'][c]
        old,new,pair=x['old'],x['new'],x['paired_old_to_new']
        lines.append(f"| {c} | {fmt(old['mean_J'])} | {fmt(old['sample_sd_J'])} | {fmt(new['mean_J'])} | "
            f"{fmt(new['sample_sd_J'])} | {fmt(pair['mean'])} | {pct(pair['proportions']['improved'])} | "
            f"{pct(pair['proportions']['worsened'])} | {pct(pair['proportions']['tied'])} | {pair['n']} |")
    lines += ['',f"세 조건이 모두 비교 가능한 동일 시나리오 {a['complete_triples']['n']}개에서 조건 간 차이를 계산했다. "
        '회복 비율은 (C2−C0)/(C1−C0)이며 분모가 아주 작거나 0 이하이면 N/A다.','',
        '| 모델 | C2−C0 | C1−C2 | C1−C0 | 회복 비율 |',
        '|---|---:|---:|---:|---:|']
    triples=a['complete_triples']
    for name,key in [('기존 MLP','old'),('Model B','new')]:
        x=triples[key]
        d=[fmt(x['comparisons'][k]['mean']) for k in ('C2-C0','C1-C2','C1-C0')]
        gain=x['comparisons']['C1-C0']['mean']
        recovery=x['retention_ratio'] if gain is not None and gain>1e-12 else None
        lines.append(f"| {name} | {' | '.join(d)} | {pct(recovery)} |")
    lines += ['','선택한 행동과 그 시나리오의 실제 물성에서 점수 모델을 다시 평가한 point 예측을 실제 J와 비교했다. '
        '선택기 내부의 물성 평균 예측과 실제 J의 차이도 원시 결과에 기록한다.','',
        '| 모델 | 조건 | point 예측 MAE | RMSE | 편향 (예측−실제) | 물리 실패 상태 | 수치 실패 | 실측 J=0 |',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for model,label in [('old','기존'),('new','B')]:
        for c in CONDS:
            e=a['point_prediction'][c][model]['all_defined']
            group=a['conditions'][c][model]
            lines.append(f"| {label} | {c} | {fmt(e['MAE'])} | {fmt(e['RMSE'])} | {fmt(e['bias'])} | "
                         f"{group['physical_failures']} | {group['numerical_failures']} | {group['observed_J0']} |")
    lines += ['','수치·물리 실패의 세부 원인 및 시나리오별 변화량은 아래 결과에 있다. 이번 데이터는 기존 시나리오의 대응 재평가이며 신규 미사용 시나리오 검증이 아니다. '
        '[조건별 요약](lift/lift_summary.json) · [시나리오×조건 대응 CSV](lift/lift_paired_rows.csv) · [시나리오별 조건 비교 CSV](lift/lift_scenario_comparisons.csv)','']
    interrupted=[p.stem for p in sorted((LIFT/'rows').glob('*.json')) if read(p)['state']=='interrupted']
    if interrupted:
        lines += [f"**중단된 회차 {len(interrupted)}개.** 첫 실행 세션이 도중에 종료돼 아래 회차의 물리 평가가 끝나지 않았다. "
                  '완료 봉인과 최종 궤적이 없는 중간 기록을 보존했다. 실험 입력이 미실행인 나머지 회차를 별도 프로세스에서 이어갔다. '
                  '중단된 회차는 점수나 물리·수치 실패로 집계하지 않았다. 재시도는 별도 사용자 승인 대기다.',
                  '', ', '.join(f'`{sid}`' for sid in interrupted), '']
    if status['stop'] or status['guard_halt'] or status['pair_integrity_errors']:
        lines += [f"**중단·예외 기록** 상태 `{status['phase']}`, 최초 가드 사유 및 대응 불일치는 요약 JSON에 보존했다. "
                  f"미완료 {status['planned']-status['finished']}회는 점수 집계에서 제외했다.",'']
    delta=[a['conditions'][c]['paired_old_to_new']['mean'] for c in CONDS]
    if status['complete'] and all(d is not None for d in delta):
        if min(delta) >= 0 and delta[2]>0:
            lines += ['**Lift 채택 권고.** Model B를 운영용 채택 검토에 올리는 것을 권고한다. 대응 평가에서 세 조건의 평균이 유지되거나 개선되고 연구 조건 C2가 개선됐다. 채택 및 배포에는 별도 결정과 승인 기록이 필요하다.','']
        elif delta[2] > 0:
            lines += ['**Lift 채택 권고.** C2에서 이점이 관찰됐고 일부 조건에서는 평균 점수가 악화됐다. 전체 운영 선택기 교체보다 조건별 성능을 확인한 뒤 최종 결정을 내리는 것을 권고한다.','']
        else:
            lines += ['**Lift 채택 권고.** 현재 운영 모델을 유지하는 것을 권고한다. 기존 시나리오의 대응 평가에서 핵심 조건 C2의 평균 개선이 확인되지 않았다. 오프라인 예측과 대응 물리 성능을 각각 고려해야 한다.','']
    else:
        lines += ['**Lift 채택 판단 보류.** 승인된 대응 평가가 완결되지 않아 현재 운영 모델을 유지한다.','']
    for path in sorted((LIFT/'figures').glob('*.png')):
        lines.append(f'- [{path.stem}]({path.relative_to(OUT)})')
    return lines+['']


def viewer_section(a,p):
    lines=['## 5. 복원된 기존 Viewer 실행','',
           '다음 명령은 기존 시각화 메시·카메라·타임라인을 사용하는 표준 `minimal_scene/replay_episode.py`를 호출한다. 좌상단은 J 구성항, 창 닫기는 다음 궤적이다.','',
           *code(f'cd {ROOT}\nPY=/home/rllab/selective_probing_sim/.venv/bin/python\nreplay() {{ "$PY" -B minimal_scene/replay_episode.py "$@"; }}')]
    names={'improved':'Model B 개선','worse':'Model B 악화','C2_above_C0':'Model B C2가 C0보다 높음','observed_J0':'관측 J=0'}
    for key,title in names.items():
        case=a['viewer_examples'].get(key)
        if case is None:
            lines+= [f'- {title}에 해당하는 재생 가능 사례는 확인되지 않았다.','']
            continue
        paths=[]
        scores=[]
        for name,entry in case['episodes'].items():
            path=Path(entry['path'])
            if path.is_absolute():
                path=path.relative_to(ROOT)
            assert (ROOT/path/'trajectory.npz').is_file()
            paths.append(f'"{path}"')
            scores.append(f"{name} J={fmt(entry['raw_J'])}")
        lines += [f"**{title} · {case['scenario_id']}**. {', '.join(scores)}.",'',
                  *code('replay '+(' \\\n  '.join(paths)))]
    push_paths=[]
    for r in p['runs']:
        path=PUSH/r['case']
        if (path/'trajectory.npz').is_file():
            push_paths.append(str(path.relative_to(ROOT)))
    launchers=sorted(PUSH.glob('replay*.py'))
    assert len(launchers)==1, launchers
    launcher=launchers[0].relative_to(ROOT)
    lines+=['Push는 기존 점수 소스 해시 목록의 오타를 실행 중에만 보완한다. 아래 래퍼가 실제 점수 소스를 확인한 뒤 '
             '`minimal_scene/replay_episode.py`를 실행한다. 원본 Viewer 코드, 그래픽 경로, 속도, 외형과 파일럿 기록은 그대로다.','',
             *code(f'replay_push() {{ "$PY" -B "{launcher}" "$@"; }}'),
             '**Push 개별 재생**','',*code(chr(10).join(f'replay_push "{path}"' for path in push_paths)),
             '**Push 순차 재생**','',*code('replay_push ' + ' '.join(f'"{path}"' for path in push_paths))]
    return lines


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wait',action='store_true',help='postprocess when the authorized running evaluation finishes')
    args=parser.parse_args()
    if args.wait:
        runtime=LIFT/'runtime.json'
        while True:
            current=read(runtime)
            if 'ended_at_unix' in current:
                break
            try:
                os.kill(current['pid'],0)
            except ProcessLookupError as exc:
                raise RuntimeError('Evaluation exited without recording a terminal status') from exc
            time.sleep(20)
        subprocess.run([sys.executable,'-B',str(LIFT/'summarize_lift.py')],check=True)
    t=read(LIFT/'final_training.json')
    a=read(LIFT/'lift_summary.json')
    p=read(PUSH/'p1_results.json')
    report=[*training_section(t,a),*lift_section(a),*push_section(p),*viewer_section(a,p),
        '## 6. 생성 및 수정 파일','',
        '- `lift/`에 최종 체크포인트·정규화·학습 곡선·최종 학습 및 선택기 코드, 기존 실행에서 복사한 동결 소스·보정, 294행 설계, 대응 실행의 episodes·로그·봉인과 분석 CSV·JSON·그림을 저장했다.',
        '- `push/`에 파일럿 입력·계측·러너, 스텝별 압축 CSV, 각 회차 trajectory·결과·분석 CSV/JSON, 그림을 저장했다.',
        '- 원본 데이터, 기존 및 비교용 체크포인트, 기존 평가, Sobol 결과, Viewer 코드와 운영 선택기는 보존했다. 연구 결정·기술 현황 문서는 이번 결과 상태만 갱신했다.','',
        '## 7. 다음 작업','',
        '- Lift Model B 운영용 최종 채택 및 배포 범위 결정.',
        '- Push 동작 유효성 기준과 신규 Saltelli 1,024회 수집 승인 여부 결정.','']
    with REPORT.open('x') as f:
        f.write('\n'.join(report))
    for headline in ('## 3.','## 4.','## 5.'):
        i=next(i for i,line in enumerate(report) if line.startswith(headline))
        j=next((j for j,line in enumerate(report[i+1:],i+1) if line.startswith('## ')),len(report))
        print('\n'.join(report[i:j]))
    print(REPORT.resolve())


if __name__=='__main__':
    main()
