from pathlib import Path
import ast,json,csv,collections,hashlib,difflib
import numpy as np
WORK=Path(__file__).resolve().parent;ROOT=WORK.parents[1]
changes=[]
for before in (WORK/'before').rglob('*'):
 if not before.is_file():continue
 rel=before.relative_to(WORK/'before');current=ROOT/rel
 changes.extend(difflib.unified_diff(before.read_text().splitlines(keepends=True),current.read_text().splitlines(keepends=True),fromfile=str(rel)+' (before)',tofile=str(rel)+' (after)'))
(WORK/'code_changes.diff').write_text(''.join(changes))
before=ast.parse((WORK/'before/minimal_scene/research_spec.py').read_text());after=ast.parse((ROOT/'minimal_scene/research_spec.py').read_text())
get=lambda tree,name:next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
checks={name:ast.dump(get(before,name))==ast.dump(get(after,name)) for name in ['shape_score','insertion_score','push_score','force_measure','grip_target_reached']}
assert all(checks.values())
oldcfg=json.loads((WORK/'before/minimal_scene/config/research_b3_b5.json').read_text());newcfg=json.loads((ROOT/'minimal_scene/config/research_b3_b5.json').read_text())
oldcfg['actions']['lift']['grip_force_N']=4.5;assert oldcfg==newcfg
checks['config_only_lift_default_changed']=True
# All authorized runtime edits are Lift imports and two Q summary calls.
old=(WORK/'before/minimal_scene/research_tasks.py').read_text();new=(ROOT/'minimal_scene/research_tasks.py').read_text()
reverted=new.replace('shape_score,lift_shape_score,lift_score','shape_score,lift_score').replace('Q_shape=lift_shape_score(max_compression)','Q_shape=shape_score(max_compression)')
assert reverted==old;checks['runtime_only_lift_helper_import_and_two_Q_fields']=True
(WORK/'change_verification.json').write_text(json.dumps(checks,indent=2)+'\n')
results={}
for label,path in [('old_saltelli',ROOT/'data_collection/saltelli_main_20261115T052708Z'),('independent',ROOT/'validation/ab_independent_20261117T130603Z')]:
 counts=collections.Counter();num=[];null=[]
 for f in (path/'episodes/push').glob('*/summary.json'):
  s=json.loads(f.read_text());counts[s['status']]+=1
  if s['J'] is None:null.append(dict(sample=f.parent.name,status=s['status'],error=s.get('error'),phase=s.get('termination_phase'),failure=s.get('failure_reason')))
  if s['status']=='numerical_invalid':num.append(dict(sample=f.parent.name,error=s.get('error'),phase=s.get('termination_phase'),min_volume_ratio=s.get('min_observed_volume_ratio')))
 results[label]=dict(status_counts=dict(counts),numerical_count=len(num),numerical_errors=dict(collections.Counter(r['error'] for r in num)),numerical_phases=dict(collections.Counter(r['phase'] for r in num)),null_count=len(null),null_records=null,numerical_records=num)
rows=list(csv.DictReader((ROOT/'analysis/c012_cause_analysis_20261121T081254Z/actions_scores.csv').open()))
rs={c:{r['scenario_id']:r for r in rows if r['task']=='push' and r['condition']==c} for c in ['C0','C1','C2']}
nullsets={c:{s for s,r in d.items() if r['original_null']=='True'} for c,d in rs.items()}
assert nullsets['C0']==nullsets['C1']==nullsets['C2']
rank={}
for a,b in [('C1','C0'),('C2','C0'),('C1','C2')]:
 valid=[s for s in rs[a] if rs[a][s]['original_null']=='False' and rs[b][s]['original_null']=='False']
 dp=np.array([float(rs[a][s]['point_prediction'])-float(rs[b][s]['point_prediction']) for s in valid]);dj=np.array([float(rs[a][s]['J_derived'])-float(rs[b][s]['J_derived']) for s in valid])
 rank[a+'-'+b]=dict(n_valid=len(valid),rank_agree=int(sum(np.sign(dp)==np.sign(dj))),pred_advantage_actual_loss=int(sum((dp>0)&(dj<0))),actual_mean_difference_valid=float(dj.mean()))
results.update(rank_pairs=rank,common_null_scenarios=sorted(nullsets['C0']),push_main_held=True,reason='Repeated observed tetrahedron inversions in both original collection and independent evaluation; not confined to MLP/optimizer; user explicitly requires hold for serious execution errors',no_Push_task_changes=True,no_new_Push_episodes=True)
(WORK/'push_audit.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps({k:v for k,v in results.items() if k not in ['old_saltelli','independent']},indent=2))
