# 공개 백업의 범위와 재현 자료

이 저장소의 최종 코드는 selective_probing_minimal_sim/에 있고 과거 파일럿·동결 소스 및 초기 코드 사본도 포함된다. 원본 경로 수록을 우선했다.

## 수록한 결과와 재현 입력

- 3개 최종 Task의 design, row ledger, inputs, results 및 최종 보고 자료의 3×1024행 결과표.
- 동결 모델, 물성/행동 설정, 모델 가중치, 정규화와 학습 기록, Sobol bootstrap, PCA/KPCA와 평가 코드 및 결과 그래프.
- 최종 발표 사례 7건의 기록 궤적, XML 및 점수 요약. 해당 자료는 recorded replay에서 이용할 수 있다.
- MuJoCo Menagerie PiPER 모델 및 MIT 라이선스와 이전 파일럿 코드. 원본에 에셋이 없었던 두 11월 4일 동결 XML은 공통 모델 XML과 동일 해시를 확인하여 저장소 내부의 assets 및 LICENSE에 연결했다.

## 추가 원본 보존 필요

공개 Git 저장소의 크기를 고려하여 전체 수집 궤적, 압축 접촉 로그, 상세 계측·보정·실행 로그, 큰 중간 데이터, 가상환경과 캐시는 원본 워크스테이션에 남겼다. 주요 대용량 원본은 data_collection/의 saltelli_main_20261115T052708Z, insertion_saltelli_slot098_20261217, push_saltelli_compensation8_20261208, push_saltelli_final_20261206T111110Z 및 validation/의 독립 검증·파일럿 폴더에 있다. 별도 비공개 저장 공간에 확보하면 역사적 수집의 행별 완전성 확인과 전체 재생 범위가 넓어진다.

과거 보고 자료집의 SOURCE_MANIFEST.csv와 SHA256SUMS는 당시의 전체 자료집 목록이므로 공개 백업의 실제 수록 목록과 일부 차이가 있다. 대상 경로가 빠진 역사적 문서의 링크와 원본 XML·스크립트 절대 경로는 원래 기록을 보존했다. 최종 실행용 XML 재배치 방법은 README 및 replay_archived.py를 참조한다.

Viewer 녹화 영상, 인증정보, 개인정보가 있는 연구계획 문서 원본 및 공개 권한이 확인되지 않은 외부 자료는 공개 백업에서 제외했다.
