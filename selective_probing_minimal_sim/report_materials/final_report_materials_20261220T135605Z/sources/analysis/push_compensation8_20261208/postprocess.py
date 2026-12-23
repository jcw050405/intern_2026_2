"""Fit the adopted Push M0 and run C0/C1/C2 only after a sealed 1024-row run."""
import importlib.util
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREVIOUS = ROOT/'analysis/final_lift_push_20261206T111110Z'
COLLECTION = ROOT/'data_collection/push_saltelli_compensation8_20261208'
OUT = HERE/'artifacts'
MIDPOINT = {'mass_kg': .105, 'keff_N_mm': .65, 'mu_table': .55}
SEED = 20261124


def module(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_json(path,value):
    with path.open('x') as f:
        json.dump(value,f,indent=2,allow_nan=False)


def select(data, model_path, normal, c2, train):
    cases = {'C0': {}, 'C1': MIDPOINT, 'C2': {c2: MIDPOINT[c2]}}
    return {name: train.select_from_checkpoint('push',name,estimates,checkpoint=model_path,
                normalization=normal,c2={'selected_C2_property':c2},seed=SEED)
            for name,estimates in cases.items()}


def fit_m0(train, data, stage, normal, c2):
    x,y,null = (data[k] for k in ('x','y','null_mask'))
    dev,held,folds=train.block_splits(data['base_index'],SEED)
    assert len(dev)==816 and len(held)==208
    search=[]
    for lr in train.LEARNING_RATES:
        oof = np.full(len(y),np.nan)
        epochs=[]
        for ti,vi in folds:
            model, history = train.fit_model('M0',x[ti],y[ti],lr,validation=(x[vi],y[vi]))
            epochs.append(history['score']['selected_epoch'])
            oof[vi]=model.predict(x[vi])
        assert np.isfinite(oof[dev]).all()
        rmse=float(np.sqrt(np.mean((oof[dev]-y[dev])**2)))
        search.append(dict(lr=lr,epochs=int(np.median(epochs)),oof_RMSE=rmse,fold_epochs=epochs))
    best=min(search,key=lambda s:s['oof_RMSE'])
    kwargs=dict(epochs={'score':best['epochs']})
    model,_=train.fit_model('M0',x[dev],y[dev],best['lr'],**kwargs)
    pred=model.predict(x[held])
    held_metrics=train.summarize(y[held],pred,null[held])
    np.savez_compressed(stage/'heldout_predictions.npz',sample_id=data['sample_id'][held],
                        raw_J=data['raw_J'][held],training_J=y[held],prediction=pred)
    final, history=train.fit_model('M0',x,y,best['lr'],**kwargs)
    filename=stage/'push_final.npz'
    train.save_model(filename,'M0',final,data['bounds'],data['columns'])
    reloaded=train.load_model(filename,data['bounds'],data['columns'])
    np.testing.assert_array_equal(reloaded.predict(x),final.predict(x))
    all_metrics=train.summarize(y,reloaded.predict(x),null)
    info=dict(model='M0',architecture=list(train.SIZES),parameters=2561,training_objective='MSE + L2',
              version='push_compensation8_20261208',compensation_m=.008,training_rows=len(y),
              heldout_rows=len(held),selected=best,search=search,training_settings=train.COMMON,
              initialization_seed=train.FIT_SEED,split_seed=SEED,heldout_metrics=held_metrics,
              full_fit_metrics=all_metrics,checkpoint_sha256=train.digest(filename),
              derived_training_data_sha256=train.digest(stage/'push_data.npz'),c2_property=c2,
              final_training_history=history)
    write_json(stage/'final_training.json',info)
    return info,select(data,filename,normal,c2,train)


def report(stage, summary, sobol, fit, selection):
    r2=fit['heldout_metrics']['overall']['R2']
    r2_text='N/A' if r2 is None else f'{r2:.5f}'
    lines=[
        '# 고정 8 mm Push Saltelli 수집 및 MLP 학습',
        '',
        'Push만 1,024회 수집했다. 동일한 Saltelli 표본의 범위는 명령 속도 0.05–2.00 m/s, 접촉 높이 0.55–0.90 H, offset ±0.15 W였다. 모든 회차의 70 mm 목표 이동에 대해 수평 EE 자세와 최종 높이 증가 8 mm를 적용했다.',
        '',
        f'유효 J {summary["raw_valid"]}회, 원본 null {summary["raw_null"]}회. 원본 null은 보존했고 승인된 실패를 학습용 배열에서만 0으로 변환했다. 원인별 집계 {summary["raw_null_causes"]}.',
        '',
        '기존 Push M0 구조와 블록 단위 분할을 재사용했다. 개발 816행에서 두 학습률을 3-fold로 비교하고 보류 208행에서 평가했다. 마지막 체크포인트는 전체 1,024행으로 재학습했다.',
        '',
        f'보류 R² {r2_text}, MAE {fit["heldout_metrics"]["overall"]["MAE"]:.5f}, RMSE {fit["heldout_metrics"]["overall"]["RMSE"]:.5f}.',
        f'신규 데이터의 직접 Sobol 물성 ST 1위는 `{sobol["selected_C2_property"]}`이다. 1·2위의 ST 차이 95% 구간은 {sobol["top_minus_second_CI95"]}.',
        '',
        '| 조건 | 명령 속도 [m/s] | 접촉 높이 [H] | 측방 offset [W] | 예측 기대 J |',
        '|---|---:|---:|---:|---:|',
    ]
    for name,row in selection.items():
        a=row['action_physical']
        lines.append(f'| {name} | {a["speed_m_s"]:.5f} | {a["height_ratio"]:.5f} | {a["lateral_offset_ratio"]:.5f} | {row["predicted_expected_score"]:.6f} |')
    lines += [
        '',
        'C1과 C2는 범위 중앙값을 대표 입력으로 사용했다. C2는 선정 물성 하나만 입력했다. 위 J는 MLP 예측이며 별도 MuJoCo 물리 평가 점수가 아니다.',
        '',
        '- [신규 수집 원본](../../../data_collection/push_saltelli_compensation8_20261208/results.csv)',
        '- [상태 및 입력별 점수 CSV](push_scores.csv)',
        '- [모델](push_final.npz) · [학습 설정과 성능](final_training.json) · [정규화](normalization.json)',
        '- [직접 Sobol](sobol_summary.json) · [C0/C1/C2 예측 결과](selection_c012.json)',
    ]
    (stage/'PUSH_COMPENSATION8_REPORT.md').write_text('\n'.join(lines)+'\n')


def main():
    if OUT.exists():
        raise FileExistsError(OUT)
    analyze=module('prior_push_analysis',PREVIOUS/'analysis/analyze.py')
    train=module('prior_push_training',PREVIOUS/'push_mlp/train_push.py')
    data,summary,design_seed,rows=analyze.load_push(COLLECTION)
    if not np.any(data['y']>0):
        raise ValueError('No positive observed J; a meaningful Push fit cannot be evaluated')
    for row in rows:
        ep=COLLECTION/'episodes/push'/row['sample_id']
        cfg=json.loads((ep/'configuration.json').read_text())
        diag=json.loads((ep/'push_step_diagnostics.json').read_text())
        assert cfg['execution']['push_z_rise_m']==diag['push_z_rise_m']==.008
    with TemporaryDirectory(dir=HERE,prefix='postprocess-') as workspace:
        stage=Path(workspace)/'artifacts'
        stage.mkdir()
        analyze.OUT=stage
        analyze.write_csv('push_scores.csv',rows)
        np.savez_compressed(stage/'push_data.npz',**data)
        sobol=analyze.estimate_push(data,summary,design_seed,COLLECTION)
        write_json(stage/'sobol_summary.json',sobol)
        normal=train.normalize_setup(data)
        normal['data_score_version']='Push horizontal orientation, fixed 8 mm terminal rise, unchanged J'
        write_json(stage/'normalization.json',normal)
        fit,selection=fit_m0(train,data,stage,normal,sobol['selected_C2_property'])
        for val in selection.values():
            val['model_path']=str(OUT/'push_final.npz')
            val['fixed_push_z_rise_m']=.008
        write_json(stage/'selection_c012.json',selection)
        report(stage,summary,sobol,fit,selection)
        stage.rename(OUT)
    print((OUT/'PUSH_COMPENSATION8_REPORT.md').read_text(),flush=True)
    print(OUT/'PUSH_COMPENSATION8_REPORT.md',flush=True)


if __name__=='__main__':
    main()
