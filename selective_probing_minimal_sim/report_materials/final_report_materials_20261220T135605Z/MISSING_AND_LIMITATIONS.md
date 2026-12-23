# 미확보 자료와 해석 제한

- **3. 최종 Push Hurdle Loss PNG / Push — 미확보**: 원본 최종Hurdle PNG없음. 원본JSON 및 추출 loss CSV는 확보. 구 M0곡선을 최종Hurdle그림으로 대체하지 않음
- **4. 최종 Linear/Kernel PCA / Push8mm,Insertion0.98W — 미확보**: 최종데이터와일치하는기존PCA없음. 구Push/InsertionPCA는HISTORICAL표시로만첨부
- **4. 최종 입력 Scatter/Heatmap / Lift,Push8mm — 일부 미확보**: 최종데이터의입력-JScatter/Heatmap은찾지못함. 모델보류Scatter및PCA와구버전상호작용그림은별도구분
- **5. 모든 Adam 후보 행동과 점수 추적 / All — 완전 추적 미확보**: 8시작점/50업데이트규칙과seed,선택start/step 및최종행동확보. 모든중간행동의완전한기존로그는없음. 재최적화하지않음
- **5. 최종 C0/C1/C2 실제 평가 / Push8mm,Insertion0.98W — 미실행/미확보**: 최종모델이새로선택한연속행동의독립MuJoCo평가없음. 구588평가를대체결과로쓰지않음
- **6. 성공/부분/실패/null별 Viewer 캡처 / All — 조건별 최종 캡처 미확보**: 프로젝트내기존Viewer개발PNG6개는구버전. 최신조건별캡처세트없음. 대표점수/입력/오류/재생경로는CSV로확보. 새캡처생성안함
- **6. 정확한 J0/J1 대표 / Push8mm — 해당 원본 표본 없음**: 유효772개모두0<J<1. 저속중J0.98553/J0.02467대표를별도표기. null을물리적0점실패로혼동하지않음
- **6. 최종 Saltelli trajectory / Lift — 현재 미확보**: 최종Lift본수집episodes디렉터리없음. 설계/입력/점수/receipt는확보. 최종Hurdle평가저장trajectory사례는별도로존재

이 목록은 프로젝트의 식별 가능한 기존 파일과 그 출처에 근거한다. 사용자 개인 화면녹화나 이름만으로 실험을 식별할 수 없는 외부 스크린샷은 연구 증거로 임의 편입하지 않았다. ZIP에 기존 모든 대용량 trajectory/영상 전체를 넣지는 않았다. 대표 사례의 원본 경로와 재생가능 여부를 제공한다.

J=1/부분/J=0은 점수 구간이지 새로운 이진 성공 기준이 아니다. 특히 Lift는 일시적인 유지 이력 때문에 최종 낙하에도 부분 점수가 남을 수 있다. null은 수치/물리 중단으로 평가하지 못한 원본 상태이며 승인된 파생0과 분리한다.
