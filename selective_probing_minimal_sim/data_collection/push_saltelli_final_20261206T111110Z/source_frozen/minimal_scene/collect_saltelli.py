"""Sequential, resumable Saltelli collection. No training or Sobol analysis.

First A row/task is a retained pilot. Any invalid/unscored pilot blocks main.
Main stops at the first invalid/unscored row; no deletion/replacement/imputation.
"""
import argparse,csv,fcntl,hashlib,json,math,os,shutil,subprocess,sys,traceback
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from saltelli_design import TASKS
from research_spec import mass_verification,validate_insertion_path_search,validate_fixed_stiffness_probe
from execution_failures import CalibrationFailure

ROOT=Path(__file__).resolve().parent
TIMESTEPS={'lift':.0005,'push':.0005,'insertion':.00025}

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.flush();os.fsync(stream.fileno())
    os.replace(tmp,path)

def fingerprints():
    files=[*ROOT.glob('*.py'),ROOT/'config/research_b3_b5.json',ROOT.parent/'robot_models/mujoco_menagerie/agilex_piper/piper.xml']
    return {str(p.relative_to(ROOT.parent)):digest(p) for p in sorted(files)}

class Collection:
    def __init__(self,path,rows):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=True);self.rows=rows
        self.results={p.stem:json.loads(p.read_text()) for p in (self.path/'rows').glob('*.json')}
        progress=self.path/'progress.json';self.main_started=json.loads(progress.read_text()).get('main_started',False) if progress.exists() else False
        ids={row['sample_id'] for row in rows}
        if len(ids)!=len(rows) or not set(self.results)<=ids:raise ValueError('Duplicate/foreign sample IDs')
    def checkpoint(self,phase):
        counts={};blocking=[]
        for task in TASKS:
            planned=[row for row in self.rows if row['task']==task]
            finished=[self.results[row['sample_id']] for row in planned if row['sample_id'] in self.results and self.results[row['sample_id']]['state']=='finished']
            valid=[r['result']['J'] for r in finished if r['valid_score_row']]
            counts[task]=dict(planned=len(planned),finished_rows=len(finished),task_runs=sum(bool(r['result'].get('task_executed')) for r in finished),
                valid=len(valid),numerical_invalid=sum(r['result']['status']=='numerical_invalid' for r in finished),
                calibration_failures=sum(not r['result'].get('task_executed') for r in finished),mean_J=float(np.mean(valid)) if valid else None)
            blocking.extend(r['sample']['sample_id'] for r in finished if not r['valid_score_row'])
        complete=len(self.results)==len(self.rows) and all(r.get('valid_score_row',False) for r in self.results.values())
        progress=dict(phase=phase,main_started=self.main_started,counts=counts,blocking_rows=blocking,sobol_ready=complete,mlp_dataset_complete=complete,
                      ordering='Task order,then frozen row_index; blank J is missing, NEVER zero')
        atomic_json(self.path/'progress.json',progress)
        fields=['task','sample_id','row_index','base_index','matrix','swap_index','swap_variable','seed',*[f'x{i}' for i in range(6)],'state','status','stage','J','valid_score_row','calibrated_keff_N_mm','young_pa','episode_path','error']
        tmp=self.path/'results.csv.tmp'
        with tmp.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fields);writer.writeheader()
            for row in self.rows:
                stored=self.results.get(row['sample_id'],{});result=stored.get('result',{})
                writer.writerow({**{k:row.get(k) for k in fields if k in row},**{f'x{i}':x for i,x in enumerate(row['values'])},
                    'state':stored.get('state','pending'),**{k:result.get(k) for k in ['status','stage','J','calibrated_keff_N_mm','young_pa','episode_path','error']},'valid_score_row':stored.get('valid_score_row',False)})
            stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,self.path/'results.csv');return progress
    def evaluate(self,row,stage,executor):
        sid=row['sample_id'];old=self.results.get(sid)
        if old and old['state']=='finished':return old
        running=dict(sample=row,state='running',phase=stage,valid_score_row=False)
        atomic_json(self.path/'rows'/(sid+'.json'),running);self.results[sid]=running
        try:result=executor(row)
        except Exception as exc:result=dict(status='execution_error',J=None,error=repr(exc),traceback=traceback.format_exc(),task_executed=False)
        valid=bool(result.get('numerically_valid') is True and result.get('evaluation_complete') is True and result.get('score_valid') is True
                   and result.get('input_verified') is True and result.get('J') is not None and math.isfinite(result['J']) and 0<=result['J']<=1+1e-12)
        result['episode_J']=result.get('J')
        if not valid:result['J']=None  # Missing/invalid stays missing; never impute0.
        finished=dict(sample=row,state='finished',phase=stage,result=result,valid_score_row=valid)
        atomic_json(self.path/'rows'/(sid+'.json'),finished);self.results[sid]=finished;self.checkpoint(stage)
        print(json.dumps(dict(sample_id=sid,phase=stage,status=result['status'],J=result.get('J')),allow_nan=False),flush=True)
        return finished
    def run(self,executor):
        if any(r['state']=='finished' and not r.get('valid_score_row',False) for r in self.results.values()):return self.checkpoint('halted_existing_failure')
        pilots=[next(r for r in self.rows if r['task']==task) for task in TASKS]
        for row in pilots:self.evaluate(row,'pilot',executor)
        if any(not self.results[r['sample_id']]['valid_score_row'] for r in pilots):return self.checkpoint('halted_pilot')
        self.main_started=True;self.checkpoint('main')
        for row in self.rows:
            result=self.evaluate(row,'main',executor)
            if not result['valid_score_row']:return self.checkpoint('halted_main')
        return self.checkpoint('complete')

class EpisodeExecutor:
    def __init__(self,path):
        self.path=Path(path);self.base=json.loads((self.path/'base_config.json').read_text())
    def __call__(self,row):
        from material_calibration import calibrate
        from research_spec import object_profile
        import mujoco
        sid=row['sample_id'];task=row['task'];values=dict(zip(row['columns'],row['values']))
        mass,stiffness=values['mass_kg'],values['keff_N_mm']
        action={k:values[k] for k in row['columns'][3:]}
        scale,_=validate_insertion_path_search(task,action,row.get('insertion_path_search'))
        probe=validate_fixed_stiffness_probe(task,values,action,row.get('fixed_stiffness_probe'),scale)
        cache_spec=dict(object=self.base['object'],dimensions=object_profile(self.base['object'])['dimensions_xyz_m'],mass_kg=mass,keff_N_mm=stiffness,
                        calibration_source=digest(ROOT/'material_calibration.py'),mujoco=mujoco.__version__)
        if probe:cache_spec['fixed_stiffness_probe']=True
        key=hashlib.sha256(json.dumps(cache_spec,sort_keys=True).encode()).hexdigest();cache=self.path/'calibrations'/key;calfile=cache/'calibration.json'
        config=json.loads(json.dumps(self.base));config['properties'].update(mass_kg=mass,keff_N_mm=stiffness,mu_table=values['mu_table'])
        config.pop('fixed_stiffness_probe',None)
        if probe:config['fixed_stiffness_probe']=json.loads(json.dumps(row['fixed_stiffness_probe']))
        config['actions'][task]={k:values[k] for k in row['columns'][3:]};config['execution']['timestep_s']=TIMESTEPS[task];config['calibration']=str(calfile.resolve())
        # Overrides belong to a specific validation row, never an inherited base config.
        config.pop('insertion_path_search',None)
        if 'insertion_path_search' in row:
            config['insertion_path_search']=json.loads(json.dumps(row['insertion_path_search']))
        validate_insertion_path_search(task,config['actions'][task],config.get('insertion_path_search'))
        cfg=self.path/'inputs'/(sid+'.json');cfg.parent.mkdir(exist_ok=True)
        if cfg.exists():
            if json.loads(cfg.read_text())!=config:raise ValueError('Frozen input changed')
        else:
            with cfg.open('x') as stream:json.dump(config,stream,indent=2)
        common=dict(stage='calibration',config_path=str(cfg.resolve()),calibration_path=str(calfile.resolve()),calibration_key=key,task_executed=False)
        calibration_error=None
        if not cache.exists():
            cache.parent.mkdir(exist_ok=True)
            try:
                kwargs={'mass_kg':mass}
                if probe:kwargs['exploratory']=True
                calibrate(self.base['object'],stiffness,cache,**kwargs)
            except Exception as exc:
                if not isinstance(exc,(CalibrationFailure,FloatingPointError,mujoco.FatalError,np.linalg.LinAlgError)):raise
                calibration_error=exc
        if not calfile.exists():return dict(common,status='interrupted_calibration',J=None,error=repr(calibration_error) if calibration_error else 'Incomplete calibration directory retained; not overwritten')
        cal=json.loads(calfile.read_text())
        if cal['status']!='virtual_calibrated':
            numerical=cal.get('error_kind')=='numerical' or isinstance(calibration_error,(FloatingPointError,mujoco.FatalError,np.linalg.LinAlgError)) or any(json.loads(p.read_text()).get('status')=='numerical_invalid' for p in cache.glob('*/failure.json'))
            return dict(common,status='numerical_invalid' if numerical else 'calibration_failed',J=None,numerically_valid=False if numerical else None,
                        error=cal.get('error',cal['status']),traceback=cal.get('traceback'),
                        error_kind=cal.get('error_kind','numerical' if numerical else 'calibration'),
                        calibrated_keff_N_mm=cal.get('keff_N_mm'),young_pa=cal.get('young_pa'))
        common.update(calibrated_keff_N_mm=cal['keff_N_mm'],young_pa=cal['young_pa'])
        episode=self.path/'episodes'/task/sid;summaryfile=episode/'summary.json'
        if not episode.exists():
            episode.parent.mkdir(parents=True,exist_ok=True);logs=self.path/'logs';logs.mkdir(exist_ok=True)
            runner='push_step_diagnostics.py' if task=='push' else 'research_tasks.py'
            command=[sys.executable,'-B',str(ROOT/runner),'--task',task,'--config',str(cfg.resolve()),'--output',str(episode.resolve())]
            with (logs/(sid+'.log')).open('x') as stream:code=subprocess.run(command,cwd=ROOT.parent,stdout=stream,stderr=subprocess.STDOUT).returncode
        else:code=None
        common.update(stage='episode',episode_path=str(episode.resolve()),task_executed=True,returncode=code)
        if not summaryfile.exists():return dict(common,status='interrupted_episode',J=None,error='Incomplete episode retained; no automatic duplicate run')
        summary=json.loads(summaryfile.read_text())
        result={**common,**{k:summary.get(k) for k in ['status','J','numerically_valid','score_valid','evaluation_complete','error','error_kind','traceback','failure_reason','simulated_seconds','termination_phase']}}
        if result['status']=='started':result.update(status='interrupted_episode',J=None,error='Interrupted episode is not a completed Task')
        if summary.get('pre_model_failure'):
            if summary['status'] not in ['execution_error','numerical_invalid'] or summary.get('J') is not None:
                raise ValueError('Malformed pre-model failure')
            saved=json.loads((episode/'configuration.json').read_text())
            provenance=json.loads((episode/'provenance.json').read_text())
            result.update(input_verified=saved==config and provenance['configuration_sha256']==digest(cfg),
                          compiled_inputs_verified=None,input_verification_scope='frozen configuration only; no compiled model')
            return result
        model=mujoco.MjModel.from_xml_path(str(episode/'scene.xml'))
        gid=lambda name:mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,name)
        table=gid('research_table');pads=[gid(f'link{i}_collision_{j}') for i in [7,8] for j in [0,1]]
        scene=json.loads((episode/'scene_config.json').read_text());action=json.loads((episode/'action.json').read_text());provenance=json.loads((episode/'provenance.json').read_text())
        applied_young=float(ET.parse(episode/'scene.xml').getroot().find('.//flexcomp/elasticity').get('young'))
        xml_mass=float(ET.parse(episode/'scene.xml').getroot().find('.//flexcomp').get('mass'))
        mass_check=mass_verification(mass,xml_mass,float(model.body_mass[model.flex_vertbodyid].sum()))
        verified=(min(table,*pads)>=0 and mass_check['passed'] and np.isclose(model.geom_friction[table,0],values['mu_table'],rtol=1e-8,atol=1e-12)
                  and all(model.geom_friction[p,0]==.5 for p in pads) and model.opt.timestep==TIMESTEPS[task]
                  and scene['young_pa']==cal['young_pa'] and np.isclose(applied_young,cal['young_pa'],rtol=1e-8,atol=1e-12)
                  and action['action']==config['actions'][task] and provenance['configuration_sha256']==digest(cfg)
                  and json.loads((episode/'configuration.json').read_text())==config)
        result.update(input_verified=bool(verified),mass_verification=mass_check,actual_mass_kg=float(model.body_mass[model.flex_vertbodyid].sum()),actual_mu_table=float(model.geom_friction[table,0]),
                      actual_mu_grip=[float(model.geom_friction[p,0]) for p in pads],actual_young_xml_pa=applied_young,dt=model.opt.timestep,calibration_spec=cache_spec)
        return result

def prepare(path,seed=20261103):
    path=Path(path).resolve();manifestfile=path/'collection_manifest.json'
    if manifestfile.exists():
        manifest=json.loads(manifestfile.read_text())
        if manifest['source_fingerprints']!=fingerprints():raise RuntimeError('Source/config changed; refuse mixed-version resume')
        if digest(path/'design/samples.jsonl')!=manifest['samples_sha256']:raise RuntimeError('Frozen samples changed')
        if digest(path/'base_config.json')!=manifest['base_config_sha256']:raise RuntimeError('Frozen base configuration changed')
        if any(digest(path/'design'/name)!=value for name,value in manifest['design_fingerprints'].items()):raise RuntimeError('Frozen design files changed')
    else:
        command=[sys.executable,'-B',str(ROOT/'saltelli_design.py'),'--output',str(path/'design'),'--seed',str(seed),'--packages',str(path/'sampler_packages')]
        subprocess.run(command,check=True)
        shutil.copy2(ROOT/'config/research_b3_b5.json',path/'base_config.json')
        frozen=path/'source_frozen';frozen.mkdir()
        for source in ROOT.glob('*.py'):shutil.copy2(source,frozen/source.name)
        manifest=dict(N=128,D=6,calc_second_order=False,planned_per_task=1024,planned_total=3072,seed=seed,
            source_fingerprints=fingerprints(),samples_sha256=digest(path/'design/samples.jsonl'),base_config_sha256=digest(path/'base_config.json'),
            design_fingerprints={p.name:digest(p) for p in (path/'design').iterdir() if p.is_file()},
            pilot_policy='First A row/task retained as its original design row; successful pilot never rerun in main',
            task_timestep_s=TIMESTEPS,object='squishy45mm cube; variable mass,not fixed specimen mass',
            simulation_seed='Existing deterministic controller has no simulation RNG; recorded seeds generate the input design only',
            validity='Numerical/timing/input validity required for J; no physically failing score row removed; complete structured design required for Sobol',
            information_barrier='No C0/C1/C2 grid,action selection,MLP or evaluation executed')
        atomic_json(manifestfile,manifest)
    rows=[json.loads(line) for line in (path/'design/samples.jsonl').read_text().splitlines()]
    if len(rows)!=3072 or any(sum(r['task']==t for r in rows)!=1024 for t in TASKS):raise RuntimeError('Structured design count mismatch')
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seed',type=int,default=20261103)
    args=p.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    with (out/'collector.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        rows=prepare(out,args.seed);collection=Collection(out,rows)
        try:progress=collection.run(EpisodeExecutor(out))
        except KeyboardInterrupt:collection.checkpoint('interrupted');raise
        print(json.dumps(progress,allow_nan=False),flush=True)
        return int(not progress['sobol_ready'])
if __name__=='__main__':raise SystemExit(main())
