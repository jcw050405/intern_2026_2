"""Observed two-input scatter and approved-range tercile summaries; no fitting."""
import csv,json,os,sys
from pathlib import Path
import numpy as np
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
PREV=ROOT/'analysis/task_score_visualization_20261121T061936Z'
sys.path.insert(0,str(PREV))
from visualize_scores import Reader,score_masks
os.environ['MPLCONFIGDIR']=str(OUT/'plot_cache')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
SOURCE=ROOT/'data_collection/saltelli_main_20261115T052708Z'
reader=Reader()
samples={r['sample_id']:r for r in map(json.loads,reader.read(SOURCE/'design/samples.jsonl').splitlines()) if r['task'] in ('lift','push')}
settings={
 'lift':dict(x='mass_kg',scale=1000,y='grip_force_N',bounds=[[10,200],[.3,3]],xlabel='Mass m [g]',ylabel='Bilateral contact-normal force F [N]'),
 'push':dict(x='height_ratio',scale=1,y='lateral_offset_ratio',bounds=[[.55,.90],[-.15,.15]],xlabel='Contact height h/H [-]',ylabel='Lateral offset / W [-]')}
allstats=[];tables=[];report=['# Lift・Push 主要変数の観測関係\n','既存 Saltelli 本実験のみ。新規 MuJoCo、予測、学習、平滑化、点数式変更なし。\n']
report[0]='# Lift・Push 주요 변수의 관측 관계\n'
report[1]='기존 Saltelli 본실험만 사용했다. 신규 MuJoCo·예측·학습·평활화·점수식 변경 없음.\n'
for task,s in settings.items():
 rows=list(csv.DictReader(reader.read(PREV/f'{task}_raw_inputs_scores.csv').decode().splitlines()))
 assert len(rows)==1024 and len({r['sample_id'] for r in rows})==1024
 raw=[]
 for r in rows:
  sid=r['sample_id'];sample=samples[sid]
  ledger=reader.json(SOURCE/'rows'/f'{sid}.json');summary=reader.json(SOURCE/'episodes'/task/sid/'summary.json')
  assert ledger['state']=='finished' and ledger['sample']==sample
  j=None if r['J']=='' else float(r['J'])
  assert j==ledger['result']['J']==summary['J']
  assert r['status']==summary['status'] and (r['original_null']=='True')==(j is None)
  for col,val in zip(sample['columns'],sample['values']):assert float(r[col])==val
  raw.append(j)
 masks=score_masks(raw);null=masks['null'];valid=~null
 assert null.sum()==(0 if task=='lift' else 210)
 x=np.array([float(r[s['x']])*s['scale'] for r in rows]);y=np.array([float(r[s['y']]) for r in rows])
 actual=np.array([np.nan if j is None else j for j in raw]);derived=np.where(null,0,actual)
 xe=np.linspace(*s['bounds'][0],4);ye=np.linspace(*s['bounds'][1],4)
 assert ((x>=xe[0])&(x<=xe[-1])&(y>=ye[0])&(y<=ye[-1])).all()
 # Left closed/right open, with final maximum included. No quantile-driven boundaries.
 ix=np.searchsorted(xe[1:-1],x,side='right');iy=np.searchsorted(ye[1:-1],y,side='right')
 cellmeans=np.full((3,3),np.nan);counts=np.zeros((3,3),int);nullcounts=counts.copy()
 stats=[]
 for b in range(3):
  for a in range(3):
   pick=(ix==a)&(iy==b);n=int(pick.sum());nn=int((pick&null).sum())
   mean=float(derived[pick].mean()) if n else None
   validmean=float(actual[pick&valid].mean()) if (pick&valid).any() else None
   counts[b,a]=n;nullcounts[b,a]=nn;cellmeans[b,a]=mean if mean is not None else np.nan
   stats.append(dict(task=task,x_bin=['low','middle','high'][a],y_bin=['low','middle','high'][b],x_min=float(xe[a]),x_max=float(xe[a+1]),y_min=float(ye[b]),y_max=float(ye[b+1]),n=n,n_valid=n-nn,n_original_null=nn,mean_J=mean,mean_valid_raw_J=validmean,small_n=n<30,raw_J_zero=int((pick&masks['zero']).sum()),raw_J_one=int((pick&masks['one']).sum())))
 assert counts.sum()==1024 and nullcounts.sum()==null.sum()
 np.testing.assert_allclose(np.nansum(cellmeans*counts)/1024,derived.mean(),atol=1e-14)
 allstats+=stats
 # Preserve original missing state and explicit derivative policy separately.
 records=[]
 for i,r in enumerate(rows):records.append(dict(r,J_heatmap=float(derived[i]),null_to_zero_for_heatmap=bool(null[i]),x_bin=int(ix[i]),y_bin=int(iy[i])))
 with (OUT/f'{task}_plot_data.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=records[0].keys());w.writeheader();w.writerows(records)
 fig,ax=plt.subplots(figsize=(8.5,6.6),layout=None)
 points=ax.scatter(x[valid],y[valid],c=actual[valid],norm=Normalize(0,1),cmap='viridis',s=25,alpha=.85,edgecolors='none')
 if null.any():ax.scatter(x[null],y[null],marker='x',color='.48',s=29,linewidths=1.1,label=f'Original J=null (n={null.sum()})');ax.legend(loc='upper left',fontsize=9)
 ax.set(xlabel=s['xlabel'],ylabel=s['ylabel'],xlim=s['bounds'][0],ylim=s['bounds'][1],title=f'{task.title()} | observed inputs and original J\nvalid={valid.sum()}, original null={null.sum()}')
 ax.grid(alpha=.18);fig.colorbar(points,ax=ax,label='Original observed J',ticks=[0,.25,.5,.75,1])
 fig.subplots_adjust(left=.13,right=.9,bottom=.16,top=.87);fig.text(.5,.018,'Other four inputs vary. No causal isolation; overlapping rows may conceal points.',ha='center',fontsize=9)
 fig.savefig(OUT/f'{task}_interaction_scatter.png',dpi=180);plt.close(fig)
 fig,ax=plt.subplots(figsize=(9,7.5),layout=None)
 mesh=ax.pcolormesh(xe,ye,cellmeans,cmap='viridis',vmin=0,vmax=1,edgecolors='white',linewidth=2)
 for b in range(3):
  for a in range(3):
   label=f'mean J={cellmeans[b,a]:.3f}\nn={counts[b,a]}'
   if task=='push':label+=f'\nnull={nullcounts[b,a]}'
   if counts[b,a]<30:label+='\nSMALL n (<30)'
   ax.text((xe[a]+xe[a+1])/2,(ye[b]+ye[b+1])/2,label,ha='center',va='center',fontsize=11,color='white' if cellmeans[b,a]<.5 else 'black')
 ax.set(xlabel=s['xlabel'],ylabel=s['ylabel'],xticks=xe,yticks=ye,title=f'{task.title()} | mean J by approved-range thirds\n'+('Original valid scores; no imputation' if task=='lift' else 'Derived heatmap scores only: original null -> 0'))
 fig.colorbar(mesh,ax=ax,label='Cell mean J',ticks=[0,.25,.5,.75,1])
 fig.subplots_adjust(left=.13,right=.9,bottom=.18,top=.87);fig.text(.5,.022,'Low / middle / high = equal-width approved-range thirds.\nCells are descriptive; Saltelli rows are structurally related. n counts rows, not independent blocks.',ha='center',fontsize=9)
 fig.savefig(OUT/f'{task}_interaction_heatmap.png',dpi=180);plt.close(fig)
 report+= [f'\n## {task.title()}\n',f'입력 1024개, 유효 {valid.sum()}개, 원래 null {null.sum()}개. Heatmap 전체 가중 평균 J={derived.mean():.6f}.\n',f'X 경계: {xe.tolist()}, Y 경계: {ye.tolist()}. 구간은 승인 범위 3등분이며 [하한,상한), 마지막만 상한 포함.\n','| Y 구간 \\ X 구간 | 낮음 | 중간 | 높음 |\n|---|---|---|---|\n']
 for b in range(3):
  labels=[]
  for a in range(3):
   label=f'{cellmeans[b,a]:.4f} (n={counts[b,a]}'
   if task=='push':label+=f', null={nullcounts[b,a]}'
   labels.append(label+')')
  report.append('| '+['낮음','중간','높음'][b]+' | '+' | '.join(labels)+' |\n')
 report.append(f'\n[산점도]({task}_interaction_scatter.png) · [Heatmap]({task}_interaction_heatmap.png)\n')
with (OUT/'cell_statistics.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=allstats[0].keys());w.writeheader();w.writerows(allstats)
(OUT/'cell_statistics.json').write_text(json.dumps(allstats,indent=2)+'\n')
reader.verify()
(OUT/'provenance.json').write_text(json.dumps(dict(source_collection=str(SOURCE.relative_to(ROOT)),reused_extraction=str(PREV.relative_to(ROOT)),consumed_files=reader.files,files_verified_unchanged=len(reader.files),no_Insertion_analysis=True,matplotlib=matplotlib.__version__,numpy=np.__version__,small_sample_flag='n < 30, descriptive flag only; not inferential adequacy'),indent=2)+'\n')
(OUT/'REPORT.md').write_text(''.join(report)+'\n## 관측 결과와 한계\n\nLift는 질량이 증가할수록 높은 점수가 관측되는 파지력 영역이 위로 이동하는 대각선 형태가 보인다. 낮은 질량·중간 파지력 셀 평균은 0.9815인 반면 중간 질량·중간 파지력은 0.0892, 중간 질량·높은 파지력은 0.6035다. 높은 질량은 모든 파지력 구간에서 평균이 0~0.0088이다. 다만 낮은 질량에서도 중간 파지력 평균(0.9815)이 높은 파지력(0.9454)보다 높으므로 단순한 단조 증가나 정확한 성공 경계를 주장하지 않는다. 평균 J는 이진 성공률로 다시 정의하지 않았다.\n\nPush는 산점도에서 중앙 Offset 주변에 높은 유효 점수가 많이 보이지만 낮은 점수와 null도 섞인다. null=0 Heatmap의 최고 셀은 h/H=0.6667~0.7833, Offset/W=−0.05~0.05(평균 0.8580, n=114, null=2)다. 최저 셀은 낮은 높이·음의 Offset(0.3563, n=129, null=40)이다. 이 차이에는 유효 점수 차이와 null 비율 차이가 함께 반영된다. 예를 들어 중앙 Offset에서 낮은 높이 셀은 유효 점수만의 평균이 0.8997이지만 102건 중 null 35개를 0으로 포함하면 0.5910으로 내려간다. 따라서 최고 파생 평균 셀이 유효 점수만의 평균도 최고라는 뜻은 아니다. 셀별 유효 점수 평균도 cell_statistics.csv/.json에 별도로 보존했다.\n\n모든 셀 n=102~133으로 사전 표시 기준 n<30에 해당하는 셀은 없다. 이는 통계적 충분성 보장이 아니다. Saltelli 관련 행이 같은 투영 좌표에 겹칠 수 있으며 n은 독립 표본 블록 수가 아닌 행 수다. 다른 네 입력도 동시에 변하므로 두 변수만의 인과효과, 물리적 최적값, 일반화된 성공 영역을 확정할 수 없다. 낮음·중간·높음은 표본 분위수가 아니라 승인 범위의 동일 폭 구간이다.\n\n산점도는 원래 유효 J만 0~1 색상으로 표현하고 Push 원래 null 210개는 회색 ×로 표시했다. Heatmap에서만 승인된 분석용 null→0을 적용했다. 원래 J와 원래 null 여부, 실패 관련 필드, 변환 여부를 *_plot_data.csv에 유지했다. 원본 또는 기존 분석물의 0점 재기록은 없다. Insertion은 분석하지 않았다.\n\n## 실행 및 검증\n\n기존 visualize_scores.py의 Reader와 score_masks 및 기존 추출 CSV를 재사용했다. Lift/Push 2048개 입력 각각을 frozen design·완료 ledger·원래 summary의 J와 대응 확인했다. 소비한 파일은 provenance.json에 SHA256·크기·mtime를 남기고 실행 전후 불변을 확인했다. Matplotlib은 기존 분석 폴더의 plot_packages를 읽어 재사용하고 캐시는 이번 새 폴더에만 기록했다. analyze.py는 재현 코드, cell_statistics.csv/.json은 18개 셀의 평균·표본 수·원래 null 수·원래 0/1 수·유효 점수 평균이다. PNG 4개를 육안 확인했으며 독립 재집계 및 PNG 형식 검증은 verification.json에 기록했다.\n')
print(json.dumps(allstats,indent=2))
