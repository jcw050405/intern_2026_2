"""Wait for the live collection and run T3–T8 once on the sealed outputs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
COLLECTION=ROOT/'data_collection/push_saltelli_final_20261206T111110Z'
REPORT=OUT/'FINAL_LIFT_PUSH_SIMULATION_AND_SELECTOR_REPORT.md'
ART=OUT/'analysis'
TRAIN=OUT/'push_mlp'
DEPLOY=ROOT/'deployment/lift_push_selector_final_20261206T111110Z'


def read(path):
    return json.loads(path.read_text())


def run(name,path,*args):
    print(f'START {name}',flush=True)
    subprocess.run([sys.executable,'-B',str(path),*map(str,args)],check=True,cwd=ROOT)
    print(f'DONE {name}',flush=True)


def wait():
    while True:
        progress=read(COLLECTION/'progress.json')
        rt=read(COLLECTION/'runtime.json')
        if 'ended_at_unix' in rt:
            if (progress['phase'] not in ('attempts_finished','complete')
                    or progress['counts']['finished']!=1024
                    or progress['counts'].get('interrupted',0)
                    or (COLLECTION/'STOP_REQUESTED.json').exists()):
                raise RuntimeError(f'Collection ended before the complete sealed design: {progress}')
            return
        os.kill(rt['pid'],0)
        time.sleep(20)


def finish_docs():
    results=read(ART/'sobol_summary.json')
    ls=results['lift']['selected_C2_property']
    ps=results['push']['selected_C2_property']
    c=results['push']['score_counts']
    model=read(TRAIN/'final_training.json')
    notes={
        'RESEARCH_DECISIONS.md': (
            f'최종 시뮬레이션 선정 결과 Lift C2는 `{ls}`, Push C2는 `{ps}`다. '
            f'최종 Lift는 Hurdle B이고 신규 Push는 `{model["model"]}`다. 이 버전의 공통 선택기와 이전 압축 파일의 경로는 '
            f'[통합 보고서](../{REPORT.relative_to(ROOT)})에 있다.'),
        'SIMULATION_TECHNICAL_STATUS.md': (
            f'새 Push 본수집 1,024행 완료. 유효 원본 J {c["raw_valid"]}행과 원본 null {c["raw_null"]}행을 보존했다. '
            f'Lift 최종 Hurdle 학습본과 기존 직접 Sobol을 재사용했고, Push의 신규 직접 Sobol·선형 PCA·MLP 비교와 공통 선택기를 완성했다. '
            f'이전 압축을 분리 경로에서 풀어 오프라인 6개 조건을 확인했다. '
            f'[통합 보고서](../{REPORT.relative_to(ROOT)}) 및 [신규 실행 설정](../{(COLLECTION/"collection_manifest.json").relative_to(ROOT)}).'),
    }
    for filename,note in notes.items():
        path=ROOT/'docs'/filename
        old=path.read_text()
        first,rest=old.split('\n',1)
        stanza='## 2026-12-06 Lift·Push 최종 시뮬레이션과 선택기\n\n'+note+'\n\n'
        if stanza not in old:
            path.write_text(first+'\n\n'+stanza+rest.lstrip())


def main():
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[key]='1'
    wait()
    run('T3/T4 Push Sobol and linear PCA',ART/'analyze.py','push')
    run('T2 Push score components and actual-speed diagnostics',OUT/'push_diagnostics.py')
    run('T5 M0/A/B comparison and selected full-data refit',TRAIN/'train_push.py')
    run('T5 comparison figures',TRAIN/'make_figures.py')
    run('T6/T7 bundle and six relocated offline cases',OUT/'package/build_bundle.py',
        '--push-checkpoint',TRAIN/'push_final.npz','--push-normalization',TRAIN/'normalization.json',
        '--push-training',TRAIN/'final_training.json','--push-c2',ART/'sobol_summary.json')
    run('T8 representative native replay paths',OUT/'viewer_cases.py')
    run('T8 integrated report',OUT/'write_report.py')
    finish_docs()
    print(f'ALL_FINAL_STAGES_COMPLETE={REPORT}',flush=True)


if __name__=='__main__':
    main()
