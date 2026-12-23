"""Finish the evidence index and ZIP; no simulation, fitting, or image generation."""
import csv,json,hashlib,shutil,zipfile,sys,math
from pathlib import Path
from collections import defaultdict
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(sys.argv[1]).resolve()
def load(name):return json.loads((OUT/name).read_text())
def csvread(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def savecsv(name,rows):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def write(name,text):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf-8')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
manifest=csvread(OUT/'SOURCE_MANIFEST.csv')
def copy(rel,cat,version):
    src=ROOT/rel;dst=OUT/'sources'/rel
    if dst.exists():return
    dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    manifest.append(dict(package_path=str(dst.relative_to(OUT)),source_path=str(src),category=cat,version=version,note='',bytes=dst.stat().st_size,sha256=sha(src)))
# Additional original reports anchor the historical chronology.
for rel in ['analysis/a1_a4_20261117T103914Z/REPORT.md','analysis/b1_b5_20261117T112513Z/REPORT.md','validation/lift_hurdle_push_20261206T081004Z/LIFT_HURDLE_FINAL_AND_PUSH_PILOT_REPORT.md','validation/insertion_slot098_pilot_20261217/verified_pilot.json']:
    if (ROOT/rel).exists():copy(rel,'chronology_original_evidence',rel.split('/')[1])
# Recorded finite candidate groups used for ranking metrics: four actual actions/property group.
candidates=[]
predfiles={'lift':'analysis/lift_mlp_comparison_20261206T075350Z/predictions.npz','push':'analysis/unified_hurdle_20261208/artifacts/predictions.npz','insertion':'analysis/insertion_slot098_20261218/heldout_predictions.npz'}
for task,path in predfiles.items():
    data={r['sample_id']:r for r in csvread(OUT/f'01_data/{task}_final_1024.csv')}
    with np.load(ROOT/path,allow_pickle=False) as z:
        ids=z['heldout_sample_ids'] if task=='lift' else z['sample_id'];pred=z['B_heldout'] if task=='lift' else z['B'] if task=='push' else z['prediction']
    grouped=defaultdict(list)
    for sid,prediction in zip(ids.tolist(),pred.tolist()):
        r=data[sid];grouped[(r['base_index'],r['mass_kg'],r['keff_N_mm'],r['mu_table'])].append((r,prediction))
    for group in grouped.values():
        if len(group)<=1:continue
        assert len(group)==4
        for r,prediction in group:
            candidates.append(dict(task=task,base_index=r['base_index'],sample_id=r['sample_id'],candidate_semantics='Four recorded equal-property Saltelli actions, NOT continuous Adam candidate trace',mass_kg=r['mass_kg'],keff_N_mm=r['keff_N_mm'],mu_table=r['mu_table'],actions=json.dumps({k:r[k] for k in ['grip_force_N','height_ratio','acceleration_m_s2','speed_m_s','lateral_offset_ratio','tilt_deg'] if k in r}),raw_J=r['raw_J'],original_null=r['original_null'],analysis_J=r['analysis_J'],stored_holdout_prediction=prediction,prediction_source=path))
assert len(candidates)==312;savecsv('05_selection/recorded_ranking_action_candidates.csv',candidates)
# Existing training curves reside in JSON; do not create a missing Push PNG.
training_sources={'lift':'validation/lift_hurdle_push_20261206T081004Z/lift/final_training.json','push':'analysis/unified_hurdle_20261208/artifacts/final_training.json','insertion':'analysis/insertion_slot098_20261218/final_training.json'}
train_rows=[];loss_rows=[]
for task,p in training_sources.items():
    d=json.loads((ROOT/p).read_text());selected=d.get('selected',{});epochs=d.get('epochs',selected.get('epochs'));lr=d.get('lr',selected.get('lr'))
    tm=d['training_metrics'];tm=tm.get('overall',tm)
    train_rows.append(dict(task=task,branch_architecture='6-32-16-1 x 2',hidden_activation='tanh,tanh',output_activation='sigmoid',prediction='gate*quality',parameters=1538,learning_rate=lr,gate_epochs=epochs['gate'],quality_epochs=epochs['quality'],batch_size=64,Adam_beta1=.9,Adam_beta2=.999,Adam_epsilon=1e-8,L2=.0001,initialization_seed=20262124,shuffle_seed=20262125,train_rows=1024,train_fit_R2=tm['R2'],train_fit_MAE=tm['MAE'],train_fit_RMSE=tm['RMSE'],metric_semantics='Full-data training fit, NOT independent test performance',source=p))
    branches=d.get('training_history',d.get('branches',{}))
    for branch in ['gate','quality']:
        for point in branches[branch]['history']:
            loss_rows.append(dict(task=task,stage='final_all1024_refit',branch=branch,epoch=point['epoch'],train_loss=point['train_loss'],validation_loss=point.get('validation_loss'),source=p))
savecsv('03_models/final_training_settings_and_fit.csv',train_rows);savecsv('03_models/original_recorded_final_loss_history.csv',loss_rows)
write('03_models/METRIC_ATTRIBUTION.md','''# 최종 모델 지표 귀속 검증

저장된 보류 예측 배열에서 지표를 다시 집계했으며 모델 추론·학습은 하지 않았다. 원본 JSON과 수치가 일치한다. 확인한 원본과 12월18일 통합 보고서에서는 Lift와 Push의 지표가 뒤바뀌지 않았다. 외부 발표자료나 사용자가 별도로 작성한 문서의 오기는 확인 범위 밖이다.

| Task | 보류 R² | MAE | RMSE | Ranking Accuracy | Mean Top-1 Regret |
|---|---:|---:|---:|---:|---:|
| Lift | 0.906476 | 0.063015 | 0.142777 | 0.745455 | 0.002940 |
| Push (고정8mm) | 0.404749 | 0.101714 | 0.185939 | 0.776860 | 0.036803 |
| Insertion (0.98W) | 0.855641 | 0.011199 | 0.058196 | 1.000000 | 0.000000 |

- 각 Task는 개발816행/102블록, 보류208행/26블록. 표는 개발 모델의 보류 평가다. 전체1024행 최종 재학습 체크포인트의 학습행 적합도와 구분한다.
- 최종1024행 학습 적합도 R²는 Lift0.960277, Push0.687381, Insertion0.695763이다. 이를 보류 성능으로 쓰지 않는다.
- Push0.215552는 같은8mm 데이터의 이전 M0 모델이다. 최종 Hurdle B의 R²0.404749와 구분한다. Push B의 순위 정확도는 개선됐지만 M0의 regret0.026000보다 B의0.036803이 크다.
- 순위 지표는 동일 물성의 기록된4행동 후보×26그룹에서 계산한다. 실제 점수 동률 쌍은 제외하며 예측 동률은0.5점으로 처리한다. 연속 선택 행동의 독립 MuJoCo 성능이 아니다.
- Insertion의 양수 보류행은5개뿐이고 실제 비동률 쌍은6개(동률150개)다. 순위100%와 regret0을 광범위한 완전 성능으로 주장할 수 없다.
- `metric_attribution_verification.json`, `verified_final_holdout_metrics.csv`, `final_training_settings_and_fit.csv`와 원본 JSON/NPZ를 함께 확인한다.
''')
write('02_sobol/NULL_AND_ESTIMATOR_POLICY.md','''# 최종 Sobol과 null 처리

이 ZIP의 3개 최종1024행 CSV는 원래 J, 원래 null 여부, 종료 상태/원인과 승인된 분석용 J를 분리한다. 미실행 행을0으로 만들지 않았다. 원본 데이터는 수정하지 않았다.

| Task | 원본 유효 | 원본 null | 원인 | 파생 처리 |
|---|---:|---:|---|---|
| Lift | 1010 | 14 | 메시 반전14 | 승인된 null14만 분석/학습에서0 |
| Push8mm | 772 | 252 | 메시 반전175, 로봇–환경 접촉77 | 승인된 null252만0 |
| Insertion0.98W | 896 | 128 | 메시 반전111, 해제 미관측16, 운반 중 fixture 조기 접촉1 | 승인된 null128만0 |

직접 Sobol은 이 파생 점수 전체1024행을 사용했다. 따라서 정상 종료의 Task 점수뿐 아니라 승인된 실행 오류의 벌점도 포함하는 민감도다. 원본 유효 행만의 분석과 구분한다. 메시 반전은 정상적인 물체 변형으로 해석하지 않는다.

D6/N128, 블록별 A,AB0…AB5,B. 전체평균 중심화, Saltelli S1/Jansen ST, 완전 블록 복원추출20000회, seed20261116, percentile95% CI. 2차 지수 미계산. 기존 코드·결과·bootstrap 배열을 복사했으며 이번에는 Sobol을 재계산하지 않았다.

C2 물성은 Lift질량, Push마찰, Insertion질량이다. Insertion은 희소 양수점수 때문에 ST>1 및 음수 S1 추정이 있고 CI가 넓다. 상위 물성 간 차이 CI가0을 포함하므로 점추정1위를 통계적으로 확정된 우위로 표현하지 않는다. 기존 수치를 임의로0~1로 자르지 않았다.
''')
availability=[
 dict(item='1. 최종 Saltelli CSV와 설정',task='All',status='확보',details='Task별1024행 입력+원본J+파생J CSV, 원본CSV, 설계/seed, 모든 입력config, rows/worker receipts, 동결코드/모델자산',location='01_data/ 및 sources/의 Task별 collection'),
 dict(item='2. 최종 Sobol',task='All',status='확보',details='S1/ST/95%CI,20000bootstrap 원본배열, 실제 분석코드와 null정책. 이번 재계산 없음',location='02_sobol/ 및 sources/'),
 dict(item='3. 모델/설정/지표/손실기록',task='All',status='확보',details='최종체크포인트,개발체크포인트,코드,분할,정규화,원본JSON/NPZ와학습history. Lift/Push 지표 귀속 확인',location='03_models/ 및 sources/'),
 dict(item='3. Loss PNG',task='Lift,Insertion',status='확보',details='최종Lift 학습손실PNG,InsertionGate/QualityPNG. Lift 비교개발곡선도별도 보존',location='sources/validation/lift_hurdle_push_20261206T081004Z/lift/figures/ 및 sources/analysis/insertion_slot098_20261218/'),
 dict(item='3. 최종 Push Hurdle Loss PNG',task='Push',status='미확보',details='원본 최종Hurdle PNG없음. 원본JSON 및 추출 loss CSV는 확보. 구 M0곡선을 최종Hurdle그림으로 대체하지 않음',location='03_models/original_recorded_final_loss_history.csv'),
 dict(item='4. 최종 Linear PCA',task='Lift',status='확보',details='최종Lift1024입력에대한2D/3D,분산,loading,좌표,코드',location='sources/analysis/final_lift_push_20261206T111110Z/analysis/lift_pca*'),
 dict(item='4. 최종 Kernel PCA',task='Lift',status='확보(혼합그림 주의)',details='최종Lift입력의RBF결과확보. 일부전체그림은구버전Push와합쳐짐. Lift부분만최종으로해석',location='sources/analysis/desktop_redesign_20261206T043651Z/'),
 dict(item='4. 최종 Linear/Kernel PCA',task='Push8mm,Insertion0.98W',status='미확보',details='최종데이터와일치하는기존PCA없음. 구Push/InsertionPCA는HISTORICAL표시로만첨부',location='04_figures/FIGURE_INDEX.csv'),
 dict(item='4. 최종 입력 Scatter/Heatmap',task='Insertion0.98W',status='확보',details='전체6입력,J색상행동쌍,3x3Heatmap,상위물성2개와행동. 원본null별도표시',location='sources/analysis/insertion_plots_20261220/ 및 insertion_top2_property_plots_20261220/'),
 dict(item='4. 최종 입력 Scatter/Heatmap',task='Lift,Push8mm',status='일부 미확보',details='최종데이터의입력-JScatter/Heatmap은찾지못함. 모델보류Scatter및PCA와구버전상호작용그림은별도구분',location='04_figures/FIGURE_INDEX.csv'),
 dict(item='5. 최종 C0/C1/C2 선택',task='All',status='확보(예측)',details='대표물성입력/미측정격자/선택행동/예측/모델해시/seed. Adam행동은연속최적화이며고정유한행동격자아님',location='05_selection/ 및 sources/deployment/'),
 dict(item='5. 모든 Adam 후보 행동과 점수 추적',task='All',status='완전 추적 미확보',details='8시작점/50업데이트규칙과seed,선택start/step 및최종행동확보. 모든중간행동의완전한기존로그는없음. 재최적화하지않음',location='sources/deployment/lift_push_selector_unified_hurdle_20261208/_lift_push_core/selector.py'),
 dict(item='5. 실제 C0/C1/C2 평가',task='Lift',status='부분 완료 원본 확보',details='최종Hurdle294배정/288종료/6중단. 동일98Oracle시나리오. 미완료6개는null실패와구분',location='05_selection/lift_Hurdle_actual_evaluation_294_records.csv'),
 dict(item='5. 최종 C0/C1/C2 실제 평가',task='Push8mm,Insertion0.98W',status='미실행/미확보',details='최종모델이새로선택한연속행동의독립MuJoCo평가없음. 구588평가를대체결과로쓰지않음',location='05_selection/representative_C0_C1_C2_predictions.csv'),
 dict(item='6. 성공/부분/실패/null별 Viewer 캡처',task='All',status='조건별 최종 캡처 미확보',details='프로젝트내기존Viewer개발PNG6개는구버전. 최신조건별캡처세트없음. 대표점수/입력/오류/재생경로는CSV로확보. 새캡처생성안함',location='06_cases/ 및 04_figures/FIGURE_INDEX.csv'),
 dict(item='6. 정확한 J0/J1 대표',task='Push8mm',status='해당 원본 표본 없음',details='유효772개모두0<J<1. 저속중J0.98553/J0.02467대표를별도표기. null을물리적0점실패로혼동하지않음',location='06_cases/representative_conditions_and_scores.csv'),
 dict(item='6. 최종 Saltelli trajectory',task='Lift',status='현재 미확보',details='최종Lift본수집episodes디렉터리없음. 설계/입력/점수/receipt는확보. 최종Hurdle평가저장trajectory사례는별도로존재',location='sources/validation/lift_hurdle_push_20261206T081004Z/lift/'),
 dict(item='7. 환경/물체/로봇 이미지',task='Lift/Push 과거 Viewer',status='기존자료 확보',details='테이블/시편/로봇의기존Viewer화면과piper모델이미지. 단순충돌형상개발Viewer도있어최종원형상캡처로표현하지않음',location='04_figures/FIGURE_INDEX.csv 및 sources/robot_models/'),
 dict(item='7. Trajectory 이미지',task='Push 파일럿',status='기존자료 확보',details='EE목표/실제XZ궤적과보정파일럿의기존그림. 본수집전체또는최신3Task전용Trajectory이미지로확대해석금지',location='sources/validation/push_upward_compensation_20261208/analysis/ 및 push_trajectory_correction_20261207/analysis/'),
 dict(item='8. 설계 변경 연혁',task='All',status='작성',details='검증된문서/코드변경기록과날짜순정리. 원인이명시되지않은경우미확인으로표시',location='08_RESEARCH_DESIGN_CHANGELOG.md')]
savecsv('MATERIALS_AVAILABILITY.csv',availability)
write('MISSING_AND_LIMITATIONS.md','# 미확보 자료와 해석 제한\n\n'+ '\n'.join('- **'+r['item']+' / '+r['task']+' — '+r['status']+'**: '+r['details'] for r in availability if '미확보' in r['status'] or '미실행' in r['status'] or '일부' in r['status'] or '완전' in r['status'] or '없음' in r['status'])+'''\n\n이 목록은 프로젝트의 식별 가능한 기존 파일과 그 출처에 근거한다. 사용자 개인 화면녹화나 이름만으로 실험을 식별할 수 없는 외부 스크린샷은 연구 증거로 임의 편입하지 않았다. ZIP에 기존 모든 대용량 trajectory/영상 전체를 넣지는 않았다. 대표 사례의 원본 경로와 재생가능 여부를 제공한다.\n\nJ=1/부분/J=0은 점수 구간이지 새로운 이진 성공 기준이 아니다. 특히 Lift는 일시적인 유지 이력 때문에 최종 낙하에도 부분 점수가 남을 수 있다. null은 수치/물리 중단으로 평가하지 못한 원본 상태이며 승인된 파생0과 분리한다.\n''')
write('05_selection/SELECTION_AND_EVALUATION.md','''# 행동 선택과 평가 자료 읽기

`representative_C0_C1_C2_predictions.csv`는 3Task×3조건의 저장된 대표 선택 결과다. C1은 중앙 물성105g/0.65N/mm/0.55를 모의 추정값으로 사용한다. C2는 Task별ST1위 물성 하나만 전달하며 C0에는 물성을 넣지 않는다. 실제 센서 추정 성능이 아니다. 대표9개 사례의 실제점수 빈칸은 미평가를 뜻한다.

C0는 미측정3축 각각 양끝포함10점,1000조합; C2는 미측정2축100조합; C1은1조합. 이 물성 격자는 행동 후보군과 다르다. 행동은[0,1]에서 동일seed20261124의8시작점 Adam ascent,lr0.03,50업데이트,범위투영으로 연속최적화한다. 코드를 복사했고 이번에 재최적화하지 않았다. 모든중간행동·목적값의 완전한저장추적은 확인되지 않았다.

`recorded_ranking_action_candidates.csv`는 모델순위평가에 실제로 사용한 동일물성4개의기록행동×26그룹×3Task다. 각 후보의실제/파생J와당시저장예측을함께보존한다. 이를 Adam이새로생성한후보나독립연속행동평가로표현하지않는다.

`lift_Hurdle_actual_evaluation_294_records.csv`는 최종LiftHurdle모델의294배정행(288종료,6중단)이다. 원본행의Oracle물성입력,선택행동,특정입력예측,주변화기대예측,실제J와종료상태를정리했다. 파생 점수와대응비교는 원본`lift_paired_rows.csv`, `lift_scenario_comparisons.csv`, `lift_summary.json`을 함께확인한다. 대응평가98시나리오와294실행을같은수의독립물성시나리오로취급하지않는다.

11월24일588회평가는구단일출력MLP와구Push속도영역의별도버전이다. 자료는보존했지만최종PushHurdle/Insertion선택행동의실제점수로대체하지않는다. C0/C2의주변화기대점수와특정참물성에서의예측값도구분한다.
''')
write('06_cases/VIEWER_AND_SCENE_EVIDENCE.md','''# Viewer와 장면 증거

최종 Saltelli 점수 범주별 대표 조건은 `representative_conditions_and_scores.csv`에 기록했다. 점수 범주를 새 성공판정으로 바꾸지 않았다. 재생은 원래 데스크톱의 저장scene/trajectory가필요하다. ZIP에는대용량trajectory전체를포함하지않았고본작업에서Viewer를실행하거나캡처하지않았다.

확인 가능한 기존 캡처:

| 원본 PNG | 식별 근거 | 버전/주의 |
|---|---|---|
| analysis/desktop_redesign_20261206T043651Z/viewer_lift.png | 동폴더viewer_capture.log: lift_S000_C0,J0.7153074891 | 11월24일구MLP평가의저장재생. 화면프레임은초기접근이고표시J는최종저장점수 |
| analysis/desktop_redesign_20261206T043651Z/viewer_push.png | 동로그: push_7m_s,J0.4628864691 | 속도7m/s탐색파일럿.최종0.05–2m/s본수집결과가아님 |
| analysis/desktop_revision_20261206/viewer_final_lift.png | final_lift_render.log+REPORT: lift_S000_C0,J0.7153074891 | 저장재생·충돌형상개발Viewer |
| analysis/desktop_revision_20261206/viewer_final_push.png | final_push_render.log+REPORT: push_S000_C0,J0.7979669414 | 구11월평가·충돌형상개발Viewer.최신8mm결과아님 |
| analysis/desktop_revision_20261206/viewer_lift.png,viewer_push.png | 동폴더Viewer개발기록 | 일반개발화면.특정최종점수범주를단정하지않음 |

원본 경로앞에 ZIP의`sources/`를 붙이면 복사본 위치다. 로봇/테이블/시편구성을보여주지만프레임의동작단계와최종J를혼동하지않는다. 로봇모델참고이미지는`sources/robot_models/mujoco_menagerie/agilex_piper/piper.png`다.

Push 상향 보정/수평목표 파일럿의기존XZ궤적그림과원본분석표를함께포함했다. 최신3Task의최종성공·실패를모두보여주는Trajectory이미지세트는없다. 새그림·스크린샷을임의로만들어기존자료처럼표현하지않았다.
''')
write('08_RESEARCH_DESIGN_CHANGELOG.md','''# 연구 설계 변경 연혁과 근거

정리일:2026-12-20. 연구방향의사용자결정과실제구현·실행결과를분리했다. 기존문서의상단최신항목이과거“현행”표보다우선한다. 아래원본은ZIP의`sources/`아래같은경로에있다. 근거에명시되지않은변경이유는추정하지않는다.

| 날짜 | 결정/변경과 상태 | 이유 또는 당시 확인 사실 | 원본 근거 |
|---|---|---|---|
| 2026-10-07 | Task-aware selective probing,물성3개와C0/C1/C2,직접Sobol을연구방향으로정리 | Task별필요물성을선택측정해정보/측정비용을줄이는연구목적.당시설계와구현완료는구분 | docs/source/연구계획_최종통합_2026-10-07.md,docs/RESEARCH_DECISIONS.md |
| 2026-11-03 | B3–B5 Task점수/행동과기록구조구현승인 | 과거Grasp/Drag개발Task와최종Lift/Push/Insertion정의를구분해실행가능한기반구축 | docs/RESEARCH_DECISIONS.md의11-03항목 |
| 2026-11-09 | zero arm·접촉기준배치,파지력정의와높이/상대상승을후속확정 | 실제초기자세·힘정의·물체배치를문서와맞추려는정합성작업.세부변수의독립인과효과검증아님 | docs/RESEARCH_DECISIONS.md의11-09항목 |
| 2026-11-12 | Insertion관절역할,Joint6좌우기울기,파지력3–6N,파지상실중단/Insert EE–슬롯사전차단해제,삽입후J6복귀 | 당시경로/조기차단과삽입동작의검증을위한단계별승인.실제충돌·수치검사까지제거한것아님 | docs/RESEARCH_DECISIONS.md의11-12항목 |
| 2026-11-14~15 | Insertion제한물성·고정강성·높이확장탐색 | 성공관측영역과동작후보를확인.낮은강성/높이확장은별도실험예외이며정식prior를자동변경하지않음 | docs/RESEARCH_DECISIONS.md의11-14/15항목 |
| 2026-11-15 | 공통m10–200g,k0.3–1.0N/mm,μ0.1–1.0에서D6/N128Saltelli본수집시작.당시LiftF0.3–3N,Pushv0.01–0.05m/s,Insertion슬롯0.95W | 승인범위와실제동결설계를맞춰직접Sobol/MLP공동데이터수집 | docs/RESEARCH_DECISIONS.md,docs/CHAT_HANDOFF_20261116.md |
| 2026-11-16 | 수집중단,Insertion674종료/350대기보존,Lift/Push우선.당시Pushnull210의가정분석 | 원자료를보호하며오류점수의영향과불완전표본문제를구분 | docs/CHAT_HANDOFF_20261116.md |
| 2026-11-17 | A1–A4MLP/직접Sobol및B1–B5C0/C1/C2최적화구현 | 연속Task점수예측과정보제한을지키는행동선택구축.승인된Pushnull은파생점수에만0 | analysis/a1_a4_20261117T103914Z/REPORT.md,analysis/b1_b5_20261117T112513Z/REPORT.md |
| 2026-11-22 | LiftF3–6N시도와압축10%margin제거.이후최종범위0.3–6N으로승인변경 | 기존좁은힘범위의제약과형상페널티를검토.3–6N파일럿에서힘정착실패/반전이관측됐고최종범위는저력까지포함.범위와점수가함께바뀌어단독효과로분리불가 | analysis/lift_revision_resaltelli_20261122T105958Z/REPORT.md,analysis/lift_push_final_20261122T112342Z/REPORT.md,각code_changes.diff |
| 2026-11-22~23 | Lift712행중단후별도승인으로기존ID/seed유지재개.최종Lift/당시Push각1024종료 | 관련Saltelli행의반전집중으로3/최근8안전규칙이발동했던것과수집시스템장애를구분.원본null보존/승인된파생0 | analysis/lift_push_resume_20261123T061755Z/REPORT.md |
| 2026-11-24 | 새단일출력MLP와선택기연결,Oracle98시나리오×2Task×3조건588평가 | 실제선택행동점수와모델예측을분리해확인.실제센서추정기평가아님 | analysis/new_mlp_selection_20261124T111340Z/REPORT.md,validation/ab_independent_20261124T115800Z/REPORT.md |
| 2026-12-06 | Lift모델비교후Hurdle B채택,최종1024재학습.대응평가294중288종료/6중단보존 | 보류RMSE/기록행동Top1regret등을기준으로후속모델선정.완료되지않은6행을임의실패0으로처리하지않음 | analysis/lift_mlp_comparison_20261206T075350Z/LIFT_MLP_ARCHITECTURE_COMPARISON_REPORT.md,validation/lift_hurdle_push_20261206T081004Z/LIFT_HURDLE_FINAL_AND_PUSH_PILOT_REPORT.md |
| 2026-12-06 | Push속도0.05–2.00m/s로확정해새1024행.0.05–3제안폐기.KernelPCA/clustering·출력clip관련후속개발종료 | 명령속도영역검토와기존모델예측/최적화문제점검.명령속도와실제추종속도는구분 | docs/RESEARCH_DECISIONS.md의12-06항목,analysis/desktop_redesign_20261206T043651Z/REPORT.md |
| 2026-12-07 | Push수평EE목표/궤적파일럿및접촉동역학분석 | 목표회전과실제기울기/높이추종·테이블접촉을관측.동역학원인을단일요인으로확정하지않음 | validation/push_trajectory_correction_20261207/PUSH_TRAJECTORY_AND_EE_ORIENTATION_CORRECTION_REPORT.md |
| 2026-12-08 | Push진행률에따라최종+8mm를적용한수평EE버전1024새수집.속도0.05–2.00유지 | 자세/위치추종과접촉문제를다룬상향보정파일럿후고정8mm승인.새독립행동변수로추가하지않음 | docs/RESEARCH_DECISIONS.md의12-08항목,validation/push_upward_compensation_20261208/PUSH_UPWARD_TRAJECTORY_COMPENSATION_REPORT.md,Pushcollection_manifest.json |
| 2026-12-08 | 세Task공통Hurdle B구조확정,Push8mm Hurdle학습.Lift기존Hurdle재사용 | 같은구조와독립가중치를사용하는통일방향.최종Push회귀/순위개선과regret악화를함께보고 | analysis/unified_hurdle_20261208/UNIFIED_HURDLE_MLP_AND_REALWORLD_HANDOFF_REPORT.md |
| 2026-12-17 | Insertion전용슬롯0.95W→0.98W(45mm시편gap42.75→44.10mm).3파일럿후별도1024실행 | 사용자승인간격완화.구0.95W의낮은점수와경로/정렬문제를고려한변경이나슬롯하나의독립인과효과로확정하지않음.나머지행동/점수/수치설정유지 | docs/RESEARCH_DECISIONS.md의12-17항목,overnight/insertion_20261217/INSERTION_OVERNIGHT_PLAN.md,Insertion최종보고서 |
| 2026-12-18 | Insertion0.98W1024완료,직접Sobol/Hurdle/오프라인선택기완료 | 유효896/null128.물성C2질량점추정선정이나CI불확실.최종연속선택행동의독립물리평가는미실행 | analysis/insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md |
| 2026-12-20 | Insertion기존1024행으로산점도/Heatmap및상위물성2개시각화 | 최종보고서와관측영역확인을위한기초분석.물리/학습/점수/범위변경없음 | analysis/insertion_plots_20261220/summary.json,analysis/insertion_top2_property_plots_20261220/summary.json |

최종 C2는Lift질량/Push테이블마찰/Insertion질량이다. 과거Push질량선택을최종8mm결과로옮겨적지않는다. 최종Saltelli데이터버전이서로다르므로3Task데이터를같은연구설정/동일실행일의반복으로표현하지않는다.
''')
# A compact README indexes all required evidence and limitations.
write('README.md','''# POSTECH 종합설계 최종보고서 자료집

정리일2026-12-20. 기존파일수집·입력/점수대조·저장예측지표확인만수행했다. 신규MuJoCo,모델학습/추론,선택최적화,Sobol/PCA재계산,Viewer실행/새캡처를하지않았다. 기존연구코드·모델·실험데이터는수정하지않았다.

## 먼저 볼 파일

- `MATERIALS_AVAILABILITY.csv`: 필수1–8번자료의확보상태,버전,위치.
- `MISSING_AND_LIMITATIONS.md`: 미확보/미실행항목과해석제한.
- `01_data/{lift,push,insertion}_final_1024.csv`: 각1024개의입력·원래J/null·파생J·오류·실험출처. CSV빈점수는null이며0과다르다.
- `01_data/actual_settings.json`: 실제범위/seed/기저블록/공통baseconfig/표본0실행입력/매니페스트.모든행의원본input설정도동봉.
- `02_sobol/final_indices_all_tasks.csv`: 최종S1/ST/95%CI.원본JSON/Bootstrap/분석코드는`sources/`.
- `03_models/METRIC_ATTRIBUTION.md`: Lift/Push지표뒤바뀜검증과평가정의. `verified_final_holdout_metrics.csv`를보고서표의기준으로사용.
- `03_models/final_training_settings_and_fit.csv`, `original_recorded_final_loss_history.csv`: 최종학습설정/학습적합도/저장Loss원본값.
- `04_figures/FIGURE_INDEX.csv`: 기존PNG별버전/역할.최종과HISTORICAL을구분.
- `05_selection/`: 최종선택예시9개,기록된순위평가후보312개,최종Lift실제평가294배정기록및설명.
- `06_cases/`: 대표점수범주별입력/오류,저장재생명령,기존캡처의출처.점수범주를새이진성공기준으로바꾸지않음.
- `08_RESEARCH_DESIGN_CHANGELOG.md`: 날짜순설계변경과근거.
- `SOURCE_MANIFEST.csv`: 복사본마다정확한데스크톱원본경로/버전/SHA256/용량.
- `SHA256SUMS`: ZIP내각파일의해시. 압축을푼최상위폴더에서`sha256sum -c SHA256SUMS`로확인.

## 최종 데이터 버전과 원본 분포

| Task | 최종조건 | 유효 | J0 | J1 | 부분 | null |
|---|---|---:|---:|---:|---:|---:|
| Lift | F0.3–6N,압축margin0,11월22/23수집 | 1010 | 415 | 44 | 551 | 14 |
| Push | 수평EE,+8mm,속도0.05–2m/s,12월8수집 | 772 | 0 | 0 | 772 | 252 |
| Insertion | 슬롯0.98W,12월17/18수집 | 896 | 868 | 22 | 6 | 128 |

공통물성은m10–200g,k0.3–1.0N/mm,μ0.1–1.0.시편45mm정육면체,그리퍼마찰0.5。Lift행동F0.3–6N,h0.55–1H,a0.05–0.20m/s²; Push행동v0.05–2m/s,h0.55–0.90H,offset±0.15W; Insertion행동F3–6N,h0.50–0.90H,tilt±15°。정식수집은각1024행/D6/N128.상세물리/solver/제어/접촉/보정은Task별동결소스와행별config가근거다.활성공통코드의오래된Push범위/Insertion슬롯을최종설정으로쓰지않는다.

## 최종 모델 및 실제 평가의 경계

세Task모두독립Gate/Quality(각6→32→16→1,tanh/tanh/sigmoid),1538파라미터,예측g×q다.보류208행R²는Lift0.906476,Push0.404749,Insertion0.855641이다.확인한원본에서Lift/Push는뒤바뀌지않았다.최종전체1024행재학습의훈련적합도와혼용하지않는다.

최종LiftHurdleOracle대응평가는294배정/288종료/6중단이다.최신PushHurdle8mm와Insertion0.98W의새연속선택행동은독립MuJoCo평가가없다.대표선택기예시의J는예측이며실제점수빈칸을채우지않았다.과거11월588평가는별도구버전으로동봉했다.

## 그림의 버전 주의

최종LiftLinearPCA와LiftKernelPCA자료,최종InsertionScatter/Heatmap을확보했다.최신Push8mm/Insertion0.98W의PCA,최종Lift/Push입력-JHeatmap,최종PushHurdleLossPNG,최종Task별점수범주Viewer캡처세트는확인되지않았다.기존자료만수집하라는요청에따라새그림으로대체하지않았다.구버전그림과Viewer개발화면은분명히HISTORICAL로분류했다.

## 보존 및 실행 주의

`sources/`는원본프로젝트상대경로를유지한복사본이다.원본MD의상대링크가ZIP에없는대용량실험폴더를참조할수있으므로SOURCE_MANIFEST와자료인덱스를우선사용한다.전체trajectory/영상은동봉하지않았고대표원본경로만기록했다.모든과거실험을복원하는실행패키지가아니다.포함된collector/학습/후처리스크립트는근거자료이며자료확인을위해실행하지않는다.
''')
copy(str(Path(__file__).relative_to(ROOT)),'materials_completion_and_packaging_code','2026-12-20, no model or physics execution')
savecsv('SOURCE_MANIFEST.csv',manifest)
# Verify the real originals remained unchanged, and all copied bytes match.
for r in manifest:
    assert sha(Path(r['source_path']))==r['sha256'],r['source_path']
    assert sha(OUT/r['package_path'])==r['sha256'],r['package_path']
verification=dict(copied_files=len(manifest),all_original_and_copy_hashes_match=True,final_csv_rows={t:len(csvread(OUT/f'01_data/{t}_final_1024.csv')) for t in ['lift','push','insertion']},ranking_candidate_rows=len(candidates),saved_holdout_metrics_recomputed_and_match=True,lift_push_metric_swap_in_checked_originals=False,new_simulations=0,new_training=0,new_figures=0,scope='This material collection only; existing source artifacts may themselves document past simulations/training.')
write('PACKAGE_VERIFICATION.json',json.dumps(verification,ensure_ascii=False,indent=2)+'\n')
files=sorted(p for p in OUT.rglob('*') if p.is_file() and p.name!='SHA256SUMS')
write('SHA256SUMS',''.join(sha(p)+'  '+str(p.relative_to(OUT))+'\n' for p in files))
archive=OUT.with_suffix('.zip')
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
    for p in sorted(OUT.rglob('*')):
        if p.is_file():z.write(p,arcname=str(Path(OUT.name)/p.relative_to(OUT)))
with zipfile.ZipFile(archive) as z:
    bad=z.testzip();assert bad is None,bad
archive.with_suffix('.zip.sha256').write_text(sha(archive)+'  '+archive.name+'\n')
print(json.dumps(dict(zip=str(archive),bytes=archive.stat().st_size,MiB=round(archive.stat().st_size/1024**2,2),files=len(files)+1,verification=verification),ensure_ascii=False,indent=2))
