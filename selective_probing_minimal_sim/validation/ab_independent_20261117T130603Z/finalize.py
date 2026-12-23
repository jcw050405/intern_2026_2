"""Reconcile completed independent results and export final report; no episodes."""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
import evaluate as e

OUT=e.OUT


def main():
    e.verify_evaluation_source()
    s=json.loads((OUT/'summary.json').read_text())
    rows=json.loads((OUT/'evaluation_results.json').read_text())
    designs=[json.loads(line) for line in (OUT/'design/samples.jsonl').read_text().splitlines()]
    assert len(rows)==len(designs)==588
    assert s['evaluation_status']['state_counts']==dict(pending=0,running=0,interrupted=0,finished=588)
    assert s['evaluation_status']['identical_initial_state_triples_verified']==196
    assert s['evaluation_status']['initial_state_unverified_triples']==[]
    assert json.loads((OUT/'protected_AB.json').read_text())==e.snapshots()
    e.collector.verify_frozen(OUT)
    original=e.ROOT/'data_collection/saltelli_main_20261115T052708Z'
    assert json.loads((original/'runtime.json').read_text())['state']=='stopped_by_request'
    exported=[]
    for row,design in zip(rows,designs):
        sid=row['sample_id'];task=row['task']
        assert sid==design['sample_id']
        ledger=json.loads((OUT/'rows'/f'{sid}.json').read_text())
        receipt=json.loads((OUT/'worker_results'/f'{sid}.json').read_text())
        episode=OUT/'episodes'/task/sid
        summary=json.loads((episode/'summary.json').read_text())
        marker=json.loads((episode/'episode_complete.json').read_text())
        assert ledger['state']=='finished' and ledger['result']['task_executed'] is True
        assert ledger['result']['input_verified'] is True
        assert receipt['sample']==ledger['sample']==design
        assert row['original_J']==ledger['result']['J']==receipt['result']['J']==summary['J']
        assert row['status']==summary['status']==marker['status']
        assert hashlib.sha256((episode/'summary.json').read_bytes()).hexdigest()==marker['files']['summary.json']['sha256']
        assert (episode/'trajectory.npz').stat().st_size==marker['files']['trajectory.npz']['size_bytes']
        assert (row['J'],row['push_null_to_zero'])==e.analysis_score(task,summary['J'],True)
        assert row['point_prediction']==design['point_prediction']
        action_names=design['columns'][3:]
        exported.append(dict(task=task,scenario_id=row['scenario_id'],condition=row['condition'],
            sample_id=sid,stratum=row['stratum'],**row['properties'],
            action_columns=';'.join(action_names),
            **{f'action_{i+1}':row['action'][name] for i,name in enumerate(action_names)},
            original_J=row['original_J'],analysis_J=row['J'],push_null_to_zero=row['push_null_to_zero'],
            point_prediction=row['point_prediction'],selection_expected_prediction=row['selection_expected_prediction'],
            status=row['status'],failure_reason=row['failure_reason'],error_kind=row['error_kind'],error=row['error'],
            max_applied_penetration_m=summary.get('max_applied_penetration_m'),
            min_observed_volume_ratio=summary.get('min_observed_volume_ratio')))
    for task in ('lift','push'):
        selected=[r for r in rows if r['task']==task and r['J'] is not None]
        n=len(selected)
        y=[r['J'] for r in selected];pred=[r['point_prediction'] for r in selected]
        mae=math.fsum(abs(p-a) for a,p in zip(y,pred))/n
        mse=math.fsum((p-a)**2 for a,p in zip(y,pred))/n
        mean=math.fsum(y)/n
        r2=1-n*mse/math.fsum((a-mean)**2 for a in y)
        np.testing.assert_allclose([mae,math.sqrt(mse),r2],
            [s[task]['prediction_metrics'][k] for k in ('MAE','RMSE','R2')],rtol=0,atol=1e-12)
        lookup={(r['scenario_id'],r['condition']):r for r in rows if r['task']==task}
        for condition in ('C0','C1','C2'):
            group=[r for r in selected if r['condition']==condition]
            assert len(group)==s[task]['conditions'][condition]['defined_scores']
            assert math.isclose(math.fsum(r['J'] for r in group)/len(group),s[task]['conditions'][condition]['mean_J'],abs_tol=1e-12)
        for c in ('C1','C2'):
            diffs=[lookup[sid,c]['J']-lookup[sid,'C0']['J'] for sid in {r['scenario_id'] for r in selected}
                   if lookup[sid,c]['J'] is not None and lookup[sid,'C0']['J'] is not None]
            result=s[task]['paired_differences'][c+'-C0']
            assert len(diffs)==result['n']
            assert math.isclose(math.fsum(diffs)/len(diffs),result['mean_difference'],abs_tol=1e-12)
        model=e.ActionSelector(task).frozen
        task_rows=[r for r in designs if r['task']==task]
        normalized=model.normalize(np.array([r['values'] for r in task_rows]))
        np.testing.assert_allclose(model.model.predict(normalized),[r['point_prediction'] for r in task_rows],rtol=0,atol=1e-13)
    with (OUT/'evaluation_results.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(exported[0]));writer.writeheader();writer.writerows(exported)
    e.write_new('final_verification.json',dict(completed_task_episodes=588,reconciled_summary_receipt_ledger_design_rows=588,
        task_input_verified=588,initial_state_equal_triples=196,
        statistics_independently_recomputed=True,point_predictions_reloaded_and_checked=True,
        A_B_artifacts_unchanged=True,old_collection_still_stopped=True,
        raw_trajectories='existing completion hashes retained; file sizes checked; no full rehash/replay',
        source_wrapper_and_core_hashes_match=True,new_episodes_during_finalization=0))
    lines=['# A/B 통합 독립 평가 결과','',
        '588/588 Task episode 완료. 98개 공통 물성 시나리오 × Lift/Push × C0/C1/C2.',
        '84개 독립 균등표본 + 14개 경계 표본의 혼합이며 전체 6차원 정확도를 대표하지 않는다.',
        'C1/C2는 참물성의 오차 없는 가상 추정값을 사용했다. 실제 센서 성능이 아니다.',
        '기존 가상 강성 보정 93개 cache를 재사용 방식대로 생성·공유했으며, 이는 588개 Task score 외의 필수 보정 overhead다.',
        '', '## 1. MLP 점별 예측 정확도','',
        '| Task | n | MAE | RMSE | R² |','|---|---:|---:|---:|---:|']
    for task in ('lift','push'):
        m=s[task]['prediction_metrics']
        lines.append(f'| {task} | {m["n"]} | {m["MAE"]:.6f} | {m["RMSE"]:.6f} | {m["R2"]:.6f} |')
    lines += ['', '점별 예측은 실제 θ와 선택 u를 MLP에 넣은 값이다. C0/C2의 물성 평균 목적함수와 구분했다.',
              'Lift null6은 제외했으며 0으로 대체하지 않았다. Push null18은 원래 상태를 남기고 분석 J에서만 0으로 처리했다.']
    for label,key in [('Push J=0(전부 원래 null→0)','zero_score_metrics'),('Push 연속 점수(원래 유효)','continuous_positive_score_metrics')]:
        m=s['push'][key]
        lines.append(f'{label}: n={m["n"]}, MAE={m["MAE"]:.6f}, RMSE={m["RMSE"]:.6f}, R²={m["R2"]}.')
    lines += ['', '## 2. 실제 평균 J와 원래 null 개수','',
              '| Task | C0 평균 J (null) | C1 평균 J (null) | C2 평균 J (null) |',
              '|---|---:|---:|---:|']
    for task in ('lift','push'):
        vals=[f'{s[task]["conditions"][c]["mean_J"]:.6f} ({s[task]["conditions"][c]["raw_null"]})' for c in ('C0','C1','C2')]
        lines.append('| '+task+' | '+' | '.join(vals)+' |')
    lines += ['', 'Lift는 각 조건 96개 유효 J의 평균이다. Push는 각 조건 98개(원래 null6개에 분석용0 포함)의 평균이다.',
              '', '## 3. 동일 시나리오 짝 차이','',
              '| Task | n | C1−C0 | C2−C0 |','|---|---:|---:|---:|']
    for task in ('lift','push'):
        d=s[task]['paired_differences']
        lines.append(f'| {task} | {d["C1-C0"]["n"]} | {d["C1-C0"]["mean_difference"]:+.8f} | {d["C2-C0"]["mean_difference"]:+.8f} |')
    lines += ['', '이 평균차만으로 C2 우위·비열등성·동등성의 통계적 결론을 내리지 않는다.',
              '', '## 4. 과대예측 대표 사례','',
              '| 사례 | 점별 예측 | 실제 J | 기록된 원인 |','|---|---:|---:|---|',
              '| lift_S003_C1 | .805127 | .318000 | height_tracking_travel_limit, R_hold=.318, 최종 바닥39.00mm |',
              '| lift_S049_C0 | .540042 | .000000 | bilateral_contact_lost_rise, R_hold=0 |',
              '| push_S051_C1 | .847530 | .566651 | 정상 평가, 해제 후 XY목표오차4.8105mm |',
              '', '위 세 사례는 null을 대체한 예가 아니라 관측된 유효 J다. Push 수치 무효 18개는 별도 오류 기록에 남겼다.',
              '', '## 5. 추가 개선이 필요한 사항','',
              '- 선택된 행동 인근의 MLP 과대예측과, 정보가 더 많은 C1이 Push에서 낮은 실제 평균을 낸 원인을 검토해야 한다. 이번에는 재학습하지 않았다.',
              '- 수치 무효(메시 반전)와 Lift 유지 실패를 검토해야 한다. 물리·제어·점수 코드 수정이나 재실행은 하지 않았다.',
              '- 선택 행동에 편중되고 경계 표본이 섞인 평가다. 전체 6차원 오차 또는 실제 PiPER 성능으로 일반화하지 않는다.',
              '- 실제 probing 오차·힘 환산·좌표/형상·행동 추종 가능성은 별도로 검증해야 한다.',
              '', '원시 episode/summary/trajectory/receipt는 원래 null을 유지한다. A/B 기존 파일 불변, 소스 해시 일치, 196개 초기상태 triple 일치 확인.',
              '입력/행동은 design/samples.jsonl, 행별 결과는 evaluation_results.json 및 CSV, 집계는 summary.json, 최종 검증은 final_verification.json 참조.']
    with (OUT/'REPORT.md').open('x') as f:f.write('\n'.join(lines)+'\n')
    manifest={p.name:dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
              for p in sorted(OUT.iterdir()) if p.is_file() and p.name not in ('collector.lock','workers.lock','evaluation_guard.lock')}
    e.write_new('analysis_artifact_manifest.json',manifest)
    print('Finalized 588 independent task episodes; reconciled all scores and metrics; no new simulations.')


if __name__=='__main__':main()
