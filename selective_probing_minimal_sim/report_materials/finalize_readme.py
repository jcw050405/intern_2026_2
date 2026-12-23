"""Polish new evidence-package documentation and refresh its ZIP only."""
from pathlib import Path
import hashlib,zipfile,json
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'report_materials/final_report_materials_20261220T135605Z'
(OUT/'README.md').write_text('''# POSTECH 종합설계 최종보고서 자료집

정리일: 2026-12-20. 기존 파일을 수집하고 입력·점수 및 저장 예측 지표를 확인했다. 이번 작업에서 신규 MuJoCo 실행, 모델 학습·추론, 행동 최적화, Sobol·PCA 재계산, Viewer 실행·캡처는 하지 않았다. 기존 연구 코드·모델·원본 데이터는 변경하지 않았다.

## 자료 안내

| 위치 | 내용 |
|---|---|
| `MATERIALS_AVAILABILITY.csv` | 요청한 1–8번 자료의 확보 상태, 버전, 위치 |
| `MISSING_AND_LIMITATIONS.md` | 미확보·미실행 항목과 해석 제한 |
| `01_data/{lift,push,insertion}_final_1024.csv` | Task별 1,024행. 물성·행동, 원본 J/null, 파생 J, 오류, 출처 |
| `01_data/actual_settings.json` | 실제 범위, seed, 블록 구조, base config, 표본 0의 실행 입력, 매니페스트 |
| `02_sobol/` | 최종 S1·ST·95% CI와 null 처리 설명 |
| `03_models/` | 확인한 보류 지표, 최종 학습 설정·적합도, 원본 Loss 기록, 지표 귀속 검증 |
| `04_figures/FIGURE_INDEX.csv` | 기존 이미지별 출처·버전·역할 |
| `05_selection/` | 최종 C0/C1/C2 예시 9개, 기록된 순위 평가 후보 312개, Lift 실제 평가 294배정 기록 |
| `06_cases/` | 대표 점수 범주의 조건·오류·재생 명령과 기존 Viewer 캡처 출처 |
| `08_RESEARCH_DESIGN_CHANGELOG.md` | 날짜순 연구 설계 변경과 근거 |
| `sources/` | 프로젝트 상대 경로를 유지한 원본 파일 복사본: 코드·모델·설정·CSV·JSON·NPZ·PNG 등 |
| `SOURCE_MANIFEST.csv` | 각 복사본의 정확한 원본 경로·버전·용량·SHA256 |
| `SHA256SUMS` | 이 자료집의 파일별 해시. 압축 해제 후 최상위 폴더에서 `sha256sum -c SHA256SUMS`로 확인 |

원본 Sobol bootstrap 배열, 모델 체크포인트, 정규화, 학습·분석 코드와 그래프는 `sources/` 아래 해당 원래 경로에 있다. CSV의 빈 원본 점수는 null이며 숫자 0과 다르다.

## 최종 데이터 버전

| Task | 최종 조건·수집 시기 | 유효 | J=0 | J=1 | 부분 점수 | 원본 null |
|---|---|---:|---:|---:|---:|---:|
| Lift | F=0.3–6N, 압축 margin=0, 11월 22–23일 | 1010 | 415 | 44 | 551 | 14 |
| Push | 수평 EE·고정 +8mm, 속도 0.05–2m/s, 12월 8일 | 772 | 0 | 0 | 772 | 252 |
| Insertion | 슬롯 0.98W, 12월 17–18일 | 896 | 868 | 22 | 6 | 128 |

모두 D=6, N=128, Task당 1,024행이다. 공통 물성은 m=10–200g, k=0.3–1.0N/mm, μ=0.1–1.0이다. 시편은 45mm 정육면체이고 그리퍼 마찰계수는 0.5다.

- Lift 행동: F=0.3–6N, h=0.55–1.00H, a=0.05–0.20m/s².
- Push 행동: v=0.05–2.00m/s, h=0.55–0.90H, offset=±0.15W.
- Insertion 행동: F=3–6N, h=0.50–0.90H, tilt=±15°.

세부 물리·solver·제어·접촉·재료 보정은 Task별 동결 소스와 모든 행의 원본 input config를 기준으로 한다. 활성 공통 코드에 남은 구형 Push 범위와 Insertion 슬롯을 최종 설정으로 옮겨 적지 않는다. Insertion 실제 수집 timestep은 0.00025초이며 공통 base template의 0.0005초와 구분한다.

## 모델 지표와 실제 평가의 구분

세 Task 모두 독립 Gate·Quality 네트워크를 사용한다. 각 네트워크는 6→32→16→1, tanh/tanh/sigmoid이며 최종 예측은 g×q, 전체 파라미터는 1,538개다.

| Task | 보류 R² | MAE | RMSE | Ranking Accuracy | Mean Top-1 Regret |
|---|---:|---:|---:|---:|---:|
| Lift | 0.906476 | 0.063015 | 0.142777 | 0.745455 | 0.002940 |
| Push | 0.404749 | 0.101714 | 0.185939 | 0.776860 | 0.036803 |
| Insertion | 0.855641 | 0.011199 | 0.058196 | 1.000000 | 0.000000 |

각 Task의 보류 208행에 대한 지표다. 저장된 예측 배열로 확인했으며 원본 JSON과 일치한다. 확인한 원본 및 12월 18일 통합 표에서는 Lift·Push 지표가 뒤바뀌지 않았다. 전체 1,024행 최종 재학습의 훈련 적합도와 혼용하지 않는다. Insertion의 순위 정확도 100%는 실제 비동률 6쌍에서 나온 값이며 양수 보류행은 5개뿐이다.

최종 Lift Hurdle의 Oracle 대응 평가는 294배정·288종료·6중단이다. 최신 Push Hurdle 8mm와 Insertion 0.98W의 새 연속 선택 행동에는 독립 MuJoCo 평가가 없다. 대표 선택 예시의 J는 예측이며 실제 점수 빈칸을 채우지 않았다. 11월의 588회 평가는 별도 구버전으로 분류했다. 실제 센서 물성 추정 성능과 Oracle 평가도 구분한다.

## 그림과 미확보 자료

최종 Lift Linear PCA와 Lift Kernel PCA 자료, 최종 Insertion Scatter·Heatmap을 확보했다. 일부 Kernel PCA 전체 그림에는 구버전 Push가 함께 있으므로 버전을 확인한다.

다음은 최종 버전에 맞는 기존 자료를 확인하지 못했다. 새로 생성해 원본처럼 대신하지 않았다.

- 최신 Push 8mm·Insertion 0.98W의 Linear/Kernel PCA.
- 최종 Lift·Push의 입력–J 산점도 및 Heatmap. 모델 보류 산점도와 구버전 그림은 별도 보존했다.
- 최종 Push Hurdle의 Loss PNG. 원본 JSON의 학습 이력과 추출 CSV는 포함했다.
- 최종 Task별 성공·부분·실패·null을 모두 갖춘 Viewer 캡처 세트. 기존 개발 화면 6개는 과거 버전이다.

Push 유효 점수는 모두 0<J<1이므로 원본 J가 정확히 0 또는 1인 사례가 없다. 저속 중 1과 0에 가까운 사례를 별도로 기록했다. J 점수 범주를 새로운 이진 성공 기준으로 바꾸지 않는다.

## 보존과 실행 주의

이 ZIP은 보고서 근거 자료집이며 모든 과거 실험을 복원하는 실행 패키지가 아니다. 대용량 trajectory·영상 전체는 넣지 않았고, 대표 사례의 원래 경로와 재생 가능 여부를 기록했다. 최종 Lift 본수집의 episodes 폴더는 현재 없지만 입력·점수·receipt는 보존되어 있다. 이후 Lift Hurdle 평가의 저장 궤적과 혼동하지 않는다.

원본 MD의 일부 상대 링크는 ZIP에 포함하지 않은 실험 폴더를 참조할 수 있다. 이 인덱스와 SOURCE_MANIFEST를 우선 사용한다. 동봉된 collector·학습·후처리 코드는 근거 자료이며 자료 확인을 위해 실행할 필요가 없다.
''',encoding='utf-8')
p=OUT/'08_RESEARCH_DESIGN_CHANGELOG.md';s=p.read_text();s=s.replace('사용자승인간격완화.구0.95W의낮은점수와경로/정렬문제를고려한변경이나슬롯하나의독립인과효과로확정하지않음.나머지행동/점수/수치설정유지','사용자가 승인한 간격 완화. 승인 시 구체적 변경 이유의 원문은 이번 자료에서 확정하지 않음. 슬롯 하나의 독립 인과효과를 검증한 비교가 아니며 나머지 행동·점수·수치 설정은 유지')
p.write_text(s,encoding='utf-8')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
files=sorted(p for p in OUT.rglob('*') if p.is_file() and p.name!='SHA256SUMS')
(OUT/'SHA256SUMS').write_text(''.join(sha(p)+'  '+str(p.relative_to(OUT))+'\n' for p in files))
archive=OUT.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
 for p in sorted(OUT.rglob('*')):
  if p.is_file():z.write(p,arcname=str(Path(OUT.name)/p.relative_to(OUT)))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
archive.with_suffix('.zip.sha256').write_text(sha(archive)+'  '+archive.name+'\n')
print(json.dumps(dict(zip=str(archive),MiB=round(archive.stat().st_size/1024**2,2),files=len(files)+1,zip_CRC_check='passed'),indent=2))
