"""Paired scenario analysis; reads original outcomes, writes only derived outputs."""
from collections import Counter
import csv
import json
import math
import shutil
import time
import numpy as np
import evaluate as e

OUT=e.OUT


def metric(rows):
    if not rows:return dict(n=0,MAE=None,RMSE=None,R2=None,bias=None)
    y=np.array([r['analysis_J'] for r in rows]);p=np.array([r['point_prediction'] for r in rows])
    err=p-y;var=float(np.sum((y-y.mean())**2))
    return dict(n=len(y),MAE=float(np.abs(err).mean()),RMSE=float(np.sqrt(np.mean(err**2))),
        R2=float(1-np.sum(err**2)/var) if var>0 else None,bias=float(err.mean()))


def group_stats(rows):
    finished=[r for r in rows if r['state']=='finished']
    valid=[r for r in finished if r['analysis_J'] is not None]
    y=np.array([r['analysis_J'] for r in valid])
    null=[r for r in finished if r['original_J'] is None]
    return dict(planned=len(rows),finished=len(finished),defined=len(valid),
        task_executed=sum(r['task_executed'] for r in finished),
        mean_J=float(y.mean()) if len(y) else None,std_J=float(y.std(ddof=1)) if len(y)>1 else None,
        J0=int(np.sum(y==0)),J1=int(np.sum(y==1)),partial=int(np.sum((y>0)&(y<1))),
        original_valid_J0=sum(r['original_J']==0 for r in finished if r['original_J'] is not None),
        original_null=len(null),null_rate=len(null)/len(finished) if finished else None,
        null_to_zero=sum(r['null_to_zero'] for r in finished),
        null_reasons=dict(Counter(f'{r["status"]}: {r["failure_reason"] or r["error"] or r["error_kind"]}' for r in null)),
        prediction_all_derived=metric(valid),
        prediction_original_valid=metric([r for r in valid if r['original_J'] is not None]),
        prediction_null_to_zero=metric([r for r in valid if r['null_to_zero']]),
        prediction_continuous=metric([r for r in valid if 0<r['analysis_J']<1 and r['original_J'] is not None]))


def fmt(v,digits=6):return '—' if v is None else f'{v:.{digits}f}'


def bootstrap_mean_ci(values,strata,seed):
    rng=np.random.default_rng(seed)
    means=np.zeros(20000)
    # Preserve fixed random/stress composition, also for pooled report.
    for label in np.unique(strata):
        group=values[strata==label]
        idx=rng.integers(0,len(group),size=(20000,len(group)))
        means+=group[idx].sum(axis=1)/len(values)
    return np.percentile(means,[2.5,97.5]).tolist()


def main():
    e.verify_protected()
    if (OUT/'summary.json').exists():
        previous=json.loads((OUT/'summary.json').read_text())
        if previous['finished']==588:raise FileExistsError('Complete final analysis already exists')
        target=OUT/'analysis_history'/str(time.time_ns());target.mkdir(parents=True)
        for name in ('summary.json','evaluation_results.json','evaluation_results.csv','paired_differences.csv','REPORT.md','final_verification.json'):
            if (OUT/name).exists():shutil.move(OUT/name,target/name)
    designs=e.designs();results=[]
    audit_error=None
    try:sealed=e.validate_finished(designs)
    except Exception as exc:sealed=None;audit_error=repr(exc)
    for row in designs:
        file=OUT/'rows'/(row['sample_id']+'.json')
        rec=json.loads(file.read_text()) if file.exists() else {}
        finished=rec.get('state')=='finished';res=rec.get('result',{})
        raw=res.get('J') if finished else None
        score=None;imputed=False;policy_error=None
        if finished:
            try:score,imputed=e.derived_score(row['task'],res)
            except ValueError as exc:policy_error=str(exc)
        episode=OUT/'episodes'/row['task']/row['sample_id']
        summary_path=episode/'summary.json'
        summary=json.loads(summary_path.read_text()) if summary_path.exists() else {}
        if finished and res.get('task_executed'):
            assert res['J']==summary['J']
            assert res['status']==summary['status']
        results.append(dict(task=row['task'],scenario_id=row['scenario_id'],condition=row['condition'],
            sample_id=row['sample_id'],stratum=row['property_stratum'],pilot=row['pilot'],
            state=rec.get('state','pending'),task_executed=bool(res.get('task_executed')),
            original_J=raw,analysis_J=score,original_null=finished and raw is None,null_to_zero=imputed,
            status=res.get('status'),failure_reason=res.get('failure_reason'),error=res.get('error'),
            error_kind=res.get('error_kind'),termination_phase=res.get('termination_phase'),
            policy_error=policy_error,input_verified=res.get('input_verified'),
            point_prediction=row['point_prediction'],selection_expected_prediction=row['selection_expected_prediction'],
            **dict(zip(row['columns'][:3],row['values'][:3])),
            action_columns=';'.join(row['columns'][3:]),action_1=row['values'][3],action_2=row['values'][4],action_3=row['values'][5],
            estimates=json.dumps(row['estimates'],sort_keys=True),c2_property=row['c2_property'],
            selector_seed=row['selector_seed'],model_hash=row['model_hash'],
            R_hold=summary.get('R_hold'),Q_shape=summary.get('Q_shape'),
            max_compression_fraction=summary.get('max_compression_fraction'),
            wall_seconds=res.get('wall_seconds'),calibration_wall_seconds=res.get('calibration_wall_seconds')))
    groups={};paired={};pair_rows=[]
    for ti,task in enumerate(('lift','push')):
        groups[task]={};paired[task]={}
        for si,stratum in enumerate(('all','uniform','boundary')):
            subset=[r for r in results if r['task']==task and (stratum=='all' or r['stratum']==stratum)]
            groups[task][stratum]={c:group_stats([r for r in subset if r['condition']==c]) for c in ('C0','C1','C2')}
            lookup={(r['scenario_id'],r['condition']):r for r in subset}
            ids=sorted({r['scenario_id'] for r in subset})
            paired[task][stratum]={}
            for pi,(a,b) in enumerate((('C1','C0'),('C2','C0'),('C1','C2'))):
                d=[];matched=[];labels=[]
                for sid in ids:
                    ya,yb=lookup[sid,a]['analysis_J'],lookup[sid,b]['analysis_J']
                    if ya is None or yb is None:continue
                    delta=ya-yb;d.append(delta);matched.append(sid);labels.append(lookup[sid,a]['stratum'])
                    if stratum=='all':pair_rows.append(dict(task=task,scenario_id=sid,stratum=lookup[sid,a]['stratum'],
                        comparison=a+'-'+b,difference=delta,first_original_null=lookup[sid,a]['original_null'],
                        second_original_null=lookup[sid,b]['original_null']))
                arr=np.array(d);ci=None
                if len(arr):
                    ci=bootstrap_mean_ci(arr,np.array(labels),20261124+100*ti+10*si+pi)
                paired[task][stratum][a+'-'+b]=dict(n=len(d),mean=float(arr.mean()) if len(arr) else None,
                    median=float(np.median(arr)) if len(arr) else None,CI95=ci,
                    positive=int(np.sum(arr>0)),negative=int(np.sum(arr<0)),zero=int(np.sum(arr==0)),
                    scenario_ids=matched,bootstrap_replicates=20000,
                    bootstrap_seed=20261124+100*ti+10*si+pi,unit='matched scenario; condition differences resampled together within comparison')
    initial=e.initial_audit(designs)
    for task in ('lift','push'):
        model=e.ActionSelector(task).frozen
        selected=[r for r in designs if r['task']==task]
        pred=model.model.predict(model.normalize(np.array([r['values'] for r in selected])))
        np.testing.assert_allclose(pred,[r['point_prediction'] for r in selected],rtol=0,atol=1e-13)
    states=dict(Counter(r['state'] for r in results))
    stop=json.loads((OUT/'abnormal_stop.json').read_text()) if (OUT/'abnormal_stop.json').exists() else None
    pilot=json.loads((OUT/'pilot_verification.json').read_text()) if (OUT/'pilot_verification.json').exists() else None
    session_error=json.loads((OUT/'session_error.json').read_text()) if (OUT/'session_error.json').exists() else None
    report=dict(planned=588,states=states,finished=states.get('finished',0),conditions=groups,paired=paired,
        initial_state=initial,completion_seals_verified=sealed,integrity_error=audit_error,
        pilot=pilot,abnormal_stop=stop,session_error=session_error,protected_files_unchanged=True,
        point_predictions_reloaded_verified=True,oracle_not_sensor=True,models_not_trained=True,
        virtual_calibrations=len(list((OUT/'calibrations').glob('*/calibration.json'))),
        inference_caveat='84 random plus14 fixed stress scenarios; selected actions do not establish global6D accuracy; actual sensor/probing errors absent')
    e.write_new('summary.json',report)
    e.write_new('evaluation_results.json',results)
    for name,rows in [('evaluation_results.csv',results),('paired_differences.csv',pair_rows)]:
        if not rows:continue
        with (OUT/name).open('x',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    lines=['# Lift·Push Oracle C0/C1/C2 독립 MuJoCo 평가','',
        f'실제 종료 {states.get("finished",0)}/588회. 상태: `{states}`. 98개 공통 물성×2Task×3조건이며 588개의 독립 물성 표본이 아니다.',
        '84개 신규 무작위 물성과14개 고정 경계 스트레스 물성이다. C1/C2는 참물성을 오차 없는 가상 추정값으로 제공한 Oracle 평가로, 실제 probing·센서 성능이 아니다.', '',
        '## 실행·파일럿 및 무결성','',
        f'모델/선택기: `{e.MODELS}`. 시나리오 seed={e.SEED}, 선택 seed={e.SELECTOR_SEED}. 같은 모델·행동 영역·8시작점/50회 Adam lr0.03을 유지했다. C0 물성 없음, C1 3개, Lift C2 질량, Push C2 마찰만 전달했다. Push C2는 ST 점추정 선택이며 확실한 통계적1위가 아니다.',
        'Lift F .3–6N/높이 .55–1H/가속도 .05–.20m/s², 압축 margin0 및 기존 R_hold/Q_shape를 유지했다. Push 기존 범위·물리·점수 유지. MuJoCo core/solver/timestep/접촉/제어/초기 배치 변경 없음.',
        f'파일럿: `{pilot}`. 완료된 파일럿은 전체 예산에 포함하며 완료 행은 재실행하지 않는다.',
        f'종료 seal 검증 행={sealed}; 초기 상태 일치 triple={len(initial["verified_triples"])}; 초기 상태 미검증 triple={len(initial["unverified_triples"])}. 미실행/초기화 전 실패는 비교할 상태가 없으며 일치 확인으로 계산하지 않는다.',
        f'기존 평가의 같은 Task·조건에서 원본 null3회 연속이면 신규 배정을 중단하고 이미 실행 중인 행만 배출하는 규칙을 유지했다. 중단 기록: `{stop}`. 세션 오류: `{session_error}`. 무결성 오류: `{audit_error}`.',
        f'가상 강성 보정 cache={report["virtual_calibrations"]}개. 이는 별도 Task 점수 표본이 아닌 기존 실행기의 필수 보정 overhead다. 모델/학습/기존 수집·분석 입력 해시는 불변이었다.', '',
        '## 조건별 실제 점수','',
        '평균·표준편차(ddof=1)·0/1/부분 점수 개수는 승인된 오류만0으로 처리한 파생 J 기준이다. 원본 null은 별도 집계했고 미실행은0으로 처리하지 않았다. 유효 J=0과 오류0은 CSV에서 구분한다. 임의 성공 임계값이나 성공률을 만들지 않았다.', '',
        '|Task/영역|조건|종료/계획|분석 n|평균 J|표준편차|0 / 1 / 부분|원본 null / 대체0|오류율|',
        '|---|---|---:|---:|---:|---:|---|---|---:|']
    for task in ('lift','push'):
        for stratum in ('all','uniform','boundary'):
            for condition,v in groups[task][stratum].items():
                lines.append(f'|{task}/{stratum}|{condition}|{v["finished"]}/{v["planned"]}|{v["defined"]}|{fmt(v["mean_J"])}|{fmt(v["std_J"])}|{v["J0"]}/{v["J1"]}/{v["partial"]}|{v["original_null"]}/{v["null_to_zero"]}|{fmt(v["null_rate"],4)}|')
    lines+=['','## 원본 null 및 파생 점수','',
        '승인된0대체: 양 Task의 Observed tetrahedron inversion numerical_invalid, Push robot_environment_contact/release_not_observed physical_stop. 그 외 미승인 null은 원본 상태를 보존하고 분석값을 비워 중단한다. 메시 반전을 정상적인 물체 변형으로 해석하지 않는다. 오류율 분모는 종료 행 수이며 pending/interrupted와 구분한다. 상세 오류는 CSV/JSON/episode summary·receipt에 보존했다.','']
    for task in ('lift','push'):
        for condition,v in groups[task]['all'].items():lines.append(f'- {task}/{condition}: `{v["null_reasons"]}`')
    lines+=['','## 대응 점수 차이와 불확실성','',
        '동일 시나리오의 분석 점수 차이에 대해 시나리오 단위 bootstrap20,000회 percentile95% CI를 계산했다. 무작위/경계는 따로 재표집했다. 전체 평균은84+14 혼합 설계의 평균이며 경계14개의 CI는 고정 스트레스 집합 내부의 기술적 재표집 변동으로, 균등 모집단 일반화 근거가 아니다. 다중 비교 보정이나 비열등성/동등성 주장은 하지 않는다. 중단된 경우 결과는 부분 집합으로 편향될 수 있다.','',
        '|Task/영역|대응 차이|쌍 n|평균 차이|95% CI|양/음/0|','|---|---|---:|---:|---|---|']
    for task in ('lift','push'):
        for stratum,comparisons in paired[task].items():
            for comparison,v in comparisons.items():
                ci='—' if v['CI95'] is None else '['+', '.join(fmt(x) for x in v['CI95'])+']'
                lines.append(f'|{task}/{stratum}|{comparison}|{v["n"]}|{fmt(v["mean"])}|{ci}|{v["positive"]}/{v["negative"]}/{v["zero"]}|')
    lines+=['','## MLP 예측오차','',
        '오차는 실제 물성과 선택 행동에서 계산한 MLP 점예측−J다. C0/C2의 주변화 기대 점수는 별도 열 selection_expected_prediction에만 기록하며 특정 시나리오의 점예측과 혼동하지 않는다. 전체6차원 정확도나 최적화의 전역 최적성을 보장하지 않는다.','',
        '|Task/조건|부분집합|n|MAE|RMSE|R²|bias|','|---|---|---:|---:|---:|---:|---:|']
    for task in ('lift','push'):
        for condition,v in groups[task]['all'].items():
            for key,label in [('prediction_all_derived','전체 파생'),('prediction_original_valid','원래 유효'),('prediction_null_to_zero','오류0'),('prediction_continuous','유효 연속')]:
                m=v[key]
                lines.append(f'|{task}/{condition}|{label}|{m["n"]}|{fmt(m["MAE"])}|{fmt(m["RMSE"])}|{fmt(m["R2"])}|{fmt(m["bias"])}|')
    lines+=['','대표 과대예측(유효 점수와 오류0을 명시적으로 구분):','',
        '|Task/표본|점예측|실제/파생 J|원본 null|상태·원인|','|---|---:|---:|---|---|']
    for task in ('lift','push'):
        cases=sorted([r for r in results if r['task']==task and r['analysis_J'] is not None],key=lambda r:r['point_prediction']-r['analysis_J'],reverse=True)[:3]
        for r in cases:lines.append(f'|{task}/{r["sample_id"]}|{fmt(r["point_prediction"])}|{fmt(r["analysis_J"])}|{r["original_null"]}|{r["status"]}: {r["failure_reason"] or r["error"] or ""}|')
    lines+=['','## 실물 PiPER 적용 전 남은 사항','',
        '- 실제 센서 물성 추정 오차·상관 및 probing 시간은 본 Oracle 평가에 포함되지 않았다.',
        '- 실제 힘 환산·힘 제어 추종·좌표/형상/마찰 보정과 PiPER 실행 가능성은 별도 하드웨어 검증이 필요하다. 이번 작업에서 실물을 제어하지 않았다.',
        '- MLP의 선택 행동 부근 과대예측, 경계 행동 및 실제 조건별 차이는 본 결과의 표본·CI 범위에서만 판단한다. 재학습·최적화 변경·점수 변경은 하지 않았다.',
        '- 안전 중단이 있으면 나머지를 자동 재개하지 않는다. 원본 오류·중단·trajectory·receipt를 보존하며, 연구설계나 안전 기준 변경은 추가 승인 대상이다.','',
        '재현: `evaluate.py prepare`, `evaluate.py pilot`, 통과 후 `evaluate.py run`, 마지막 `evaluate.py summarize`. 정상 중단/부분 수집의 명시적 `resume`은 완료 receipt를 재사용하되 안전 STOP·미해결 interrupted 행·실패한 파일럿은 우회하지 않는다. `all`은 이 승인된 순서를 수행한다. 실행 환경은 기존 Python venv, -B, BLAS/OMP1thread,6worker다.',
        '파일: design/samples.jsonl 입력·행동 동결, selection_records.jsonl 선택 trace, evaluation_results.csv/json 원본·파생 결과, paired_differences.csv 대응값, summary.json 전체 통계, pilot_verification.json 파일럿, protected_inputs.json 보호 해시, source_frozen/evaluation_source_frozen 동결 소스.']
    with (OUT/'REPORT.md').open('x') as f:f.write('\n'.join(lines)+'\n')
    e.verify_protected()
    e.write_new('final_verification.json',dict(finished=states.get('finished',0),planned=588,
        seals_verified=sealed,integrity_error=audit_error,initial_equal_triples=len(initial['verified_triples']),
        protected_inputs_unchanged=True,point_predictions_reloaded=True,analysis_simulations=0))
    print('TASK CONDITION FINISHED MEAN_J STD NULL',flush=True)
    for task in ('lift','push'):
        for c,v in groups[task]['all'].items():print(task,c,v['finished'],fmt(v['mean_J']),fmt(v['std_J']),v['original_null'],flush=True)
    print('REPORT',OUT/'REPORT.md',flush=True)


if __name__=='__main__':main()
