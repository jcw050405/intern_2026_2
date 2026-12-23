from pathlib import Path
import json,csv,collections
import numpy as np
root=Path(__file__).resolve().parents[2];out=Path(__file__).resolve().parent
samples=[json.loads(s) for s in (out/'design/samples.jsonl').read_text().splitlines()]
results=[]
for sample in samples:
 sid=sample['sample_id'];record=json.loads((out/'rows'/(sid+'.json')).read_text());r=record.get('result',{});ep=out/'episodes'/sample['task']/sid
 summary=json.loads((ep/'summary.json').read_text()) if (ep/'summary.json').exists() else {}
 files={f:(ep/f).exists() for f in ['scene.xml','summary.json','trajectory.npz']};frames=0
 if files['trajectory.npz']:
  with np.load(ep/'trajectory.npz',allow_pickle=False) as a:frames=len(a['time_s'])
 results.append(dict(task=sample['task'],sample_id=sid,**dict(zip(sample['columns'],sample['values'])),
   mass_g=sample['values'][0]*1000,calibrated_keff_N_mm=r.get('calibrated_keff_N_mm'),state=record['state'],status=r.get('status'),J=r.get('J'),
   score_valid=record.get('valid_score_row'),failure_reason=r.get('failure_reason'),error_kind=r.get('error_kind'),error=r.get('error'),wall_seconds=r.get('wall_seconds'),
   task_summary_wall_seconds=summary.get('wall_seconds'),simulated_seconds=r.get('simulated_seconds'),worker_pid=r.get('worker_pid'),
   episode_path=str(ep.relative_to(root)) if ep.exists() else None,replay_available=all(files.values()) and frames>0,frames=frames))
fields=list(dict.fromkeys(k for r in results for k in r))
with (out/'results_with_inputs.csv').open('w',newline='') as f:
 writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(results)
(out/'results_with_inputs.json').write_text(json.dumps(results,indent=2))
summary=dict(seed=2026110910,planned=10,finished=sum(r['state']=='finished' for r in results),valid_scores=sum(bool(r['score_valid']) for r in results),
 statuses=dict(collections.Counter(r['status'] for r in results)),workers=len({r['worker_pid'] for r in results if r['worker_pid']}),
 total_wall_seconds=json.loads((out/'timing.json').read_text())['wall_seconds'],all_replay_available=all(r['replay_available'] for r in results),
 production_preserved=json.loads((out/'production_preservation.json').read_text()),previous20_preserved=json.loads((out/'previous20_preservation.json').read_text()))
summary['previous15_preserved']=json.loads((out/'previous15_preservation.json').read_text())
(out/'final_summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
for r in results:
 sample=next(x for x in samples if x['sample_id']==r['sample_id'])
 print(r['sample_id'],*[f'{x:.6f}' for x in [r['mass_g'],*sample['values'][1:]]],r['status'],r['J'],r['failure_reason'],r['replay_available'])
