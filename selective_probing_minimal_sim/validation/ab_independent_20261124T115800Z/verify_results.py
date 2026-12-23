"""Final read-only data reconciliation, plus explicit raw/derived mean distinction."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import evaluate as e

P=e.OUT


def main():
    e.verify_protected()
    s=json.loads((P/'summary.json').read_text())
    rows=json.loads((P/'evaluation_results.json').read_text())
    assert s['states']=={'finished':588} and len(rows)==588
    assert s['completion_seals_verified']==588 and s['integrity_error'] is None
    assert len(s['initial_state']['verified_triples'])==196 and not s['initial_state']['unverified_triples']
    protected=json.loads((P/'protected_inputs.json').read_text())
    pilot=json.loads((P/'pilot_seal_snapshot.json').read_text())
    for name,expected in pilot.items():
        assert hashlib.sha256((P/name).read_bytes()).hexdigest()==expected,name
    guard=json.loads((P/'evaluation_guard.json').read_text())
    assert len(guard['_accounted_sample_ids'])==len(set(guard['_accounted_sample_ids']))==588
    assert '_halt' not in guard and not (P/'STOP_REQUESTED.json').exists()
    assert all(r['task_executed'] and r['input_verified'] is True for r in rows)
    nulls=[r for r in rows if r['original_null']]
    assert len(nulls)==14 and all('Observed tetrahedron inversion' in r['error'] for r in nulls)
    assert all(r['null_to_zero'] and r['analysis_J']==0 for r in nulls)
    assert all(r['original_J']==r['analysis_J'] for r in rows if not r['original_null'])
    means=[];decomposition={};pooled={}
    for task in ('lift','push'):
        task_rows=[r for r in rows if r['task']==task]
        pooled[task]={}
        for label,part in [('derived',task_rows),('original_valid',[r for r in task_rows if not r['original_null']])]:
            y=np.array([r['analysis_J'] for r in part]);pred=np.array([r['point_prediction'] for r in part]);err=pred-y
            denom=float(np.sum((y-y.mean())**2))
            pooled[task][label]=dict(n=len(y),MAE=float(np.abs(err).mean()),RMSE=float(np.sqrt(np.mean(err**2))),
                R2=float(1-np.sum(err**2)/denom),bias=float(err.mean()))
        for stratum,n in [('all',98),('uniform',84),('boundary',14)]:
            subset=[r for r in task_rows if stratum=='all' or r['stratum']==stratum]
            lookup={(r['scenario_id'],r['condition']):r for r in subset}
            ids=sorted({r['scenario_id'] for r in subset})
            assert len(ids)==n
            for c in ('C0','C1','C2'):
                group=[r for r in subset if r['condition']==c]
                ys=[r['analysis_J'] for r in group]
                original=[r['original_J'] for r in group if not r['original_null']]
                mean=math.fsum(ys)/n
                std=math.sqrt(math.fsum((y-mean)**2 for y in ys)/(n-1))
                g=s['conditions'][task][stratum][c]
                np.testing.assert_allclose([mean,std],[g['mean_J'],g['std_J']],rtol=0,atol=1e-12)
                means.append(dict(task=task,stratum=stratum,condition=c,original_valid_n=len(original),
                    original_valid_mean=math.fsum(original)/len(original),derived_n=n,derived_mean=mean,
                    null_count=n-len(original),null_rate=(n-len(original))/n))
            for a,b in [('C1','C0'),('C2','C0'),('C1','C2')]:
                diffs=[lookup[sid,a]['analysis_J']-lookup[sid,b]['analysis_J'] for sid in ids]
                actual=math.fsum(diffs)/n
                result=s['paired'][task][stratum][a+'-'+b]
                assert result['n']==n and abs(result['mean']-actual)<1e-12
                assert len(result['CI95'])==2 and np.isfinite(result['CI95']).all()
                if stratum=='all':
                    categories={}
                    for sid in ids:
                        ra,rb=lookup[sid,a],lookup[sid,b]
                        category=('null' if ra['original_null'] else 'valid')+'-'+('null' if rb['original_null'] else 'valid')
                        categories.setdefault(category,[]).append(ra['analysis_J']-rb['analysis_J'])
                    decomposition[task+'_'+a+'-'+b]={k:dict(n=len(v),mean_difference=math.fsum(v)/len(v),
                        contribution_to_98_scenario_mean=math.fsum(v)/98) for k,v in categories.items()}
    e.write_new('raw_and_derived_means.json',dict(groups=means,paired_null_decomposition=decomposition,pooled_point_prediction_metrics=pooled))
    verification=dict(finished=588,task_executed_and_input_verified=588,initial_equal_triples=196,
        pilot_18_unchanged_record_hashes=len(pilot),protected_files_unchanged=len(protected),
        guard_accounted_unique_rows=588,all_group_means_std_and_paired_means_recomputed=True,
        original_valid_scores_unchanged=True,raw_null_by_task=dict(Counter(r['task'] for r in nulls)),
        null_type='all14 Observed tetrahedron inversion',additional_simulations=0,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    e.write_new('postrun_verification.json',verification)
    lines=['','## 원본 유효 평균과 파생 평균의 구분 및 최종 확인','',
        '아래 유효 평균은 null을 제외한 참고값이다. 조건마다 유효 표본 집합이 달라질 수 있으므로 대응 성능의 주 비교는98개 전체 시나리오의 승인 오류0 파생 점수로 수행했다.','',
        '|Task/조건|원본 유효 n|원본 유효 J 평균|파생 n|파생 J 평균|null|','|---|---:|---:|---:|---:|---:|']
    for g in means:
        if g['stratum']=='all':lines.append(f'|{g["task"]}/{g["condition"]}|{g["original_valid_n"]}|{g["original_valid_mean"]:.6f}|98|{g["derived_mean"]:.6f}|{g["null_count"]}|')
    lines+=['','원본 null14개는 모두 Observed tetrahedron inversion이다(Lift3·Push11). 앞선 오류 요약의 `numerical_invalid: bilateral_contact_lost_rise` 1건도 실제 null 원인은 메시 반전이며, bilateral_contact_lost_rise는 함께 남은 물리 실패 문맥이다. CSV의 error와 failure_reason을 각각 보존했다.','',
        '|Task/조건|둘 다 원래 유효인 쌍 n|그 쌍의 평균 차이|유효/null이 다른 쌍 n|그 쌍의 전체98평균 기여|','|---|---:|---:|---:|---:|']
    for key,categories in decomposition.items():
        common=categories.get('valid-valid',dict(n=0,mean_difference=0))
        discordant=[v for k,v in categories.items() if k in ('valid-null','null-valid')]
        lines.append(f'|{key}|{common["n"]}|{common["mean_difference"]:+.6f}|{sum(v["n"] for v in discordant)}|{sum(v["contribution_to_98_scenario_mean"] for v in discordant):+.6f}|')
    lines+=['','결과 해석: Lift의 전체98개와 무작위84개에서 C1−C0, C2−C0의 관측 평균 차이 및 bootstrap95% CI는 양수다. C1−C2도 두 집계에서 양수 CI이나 경계14개에서는 CI가0을 포함한다. Push C1−C0는 작지만 전체/무작위에서 양수 CI이고, C2−C0는0을 포함하므로 우위나 동등성을 확정하지 않는다. 경계14개 Push 비교는 모두 CI가0을 포함한다. 이는 현재 모델·Task 점수·Oracle 조건에서의 결과이며 실물 효과 또는 모든 모델/물성 분포로 일반화하지 않는다.',
        '무작위 시나리오당 조건별1회 실행이다. CI는 물성 시나리오 간 변동을 나타내며, 같은 물성에서의 반복 실행 변동이나 센서 추정 오차를 측정하지 않는다. k_eff Oracle 입력은 기존 모델의 설계 목표 좌표이며 별도의 실물 강성 측정을 뜻하지 않는다.',
        f'최종 추가 확인: 파일럿18회의 ledger/receipt/summary/completion marker72개 해시 불변, 보호 대상{len(protected)}개 파일 불변, guard588개 고유 행 기록, 평균·표준편차·대응 평균 독립 재계산 일치. 원래 유효 J는 전부 유지했고 추가 시뮬레이션0회다. `raw_and_derived_means.json`, `postrun_verification.json` 참조.']
    with (P/'REPORT.md').open('a') as f:f.write('\n'.join(lines)+'\n')
    print(json.dumps(verification,ensure_ascii=False,indent=2))
    print('POOLED POINT METRICS',json.dumps(pooled))
    print('PAIRED NULL DECOMPOSITION',json.dumps(decomposition))


if __name__=='__main__':main()
