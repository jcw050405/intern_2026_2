# 승인된 Insertion 작업 이어서 수행

작업 디렉터리는 /home/rllab/selective_probing_minimal_sim이다. AGENTS.md와 overnight/insertion_20261217/INSERTION_OVERNIGHT_PLAN.md, INSERTION_OVERNIGHT_PROGRESS.md 및 progress.json을 읽는다. 2026-12-17 사용자 승인으로 Insertion 0.98W 버전의 파일럿 3회와 새 정식 Saltelli 1,024행, 직접 Sobol 및 독립 Hurdle B, C0/C1/C2 오프라인 선택, 결과/문서 갱신을 진행한다. 0.95W 기존 수집과 Lift/Push 자료·코드·모델은 보존한다. 실제 PiPER 및 ROS를 실행하지 않는다.

기존 독립 실행 서비스와 저장 진행 상태를 점검한다. 정상 수집 중이면 중복 시작하거나 LLM으로 반복 확인할 필요 없이 로컬 파이프라인에 맡긴다. 외부 중단은 완료 receipt와 잠금을 확인한 후 이 작업 디렉터리의 재개 경로로 처리한다. 설정 오류는 로그로 입증하고 고친다. analysis 완료 시 검증 결과, Sobol C2, 모델 평가, C0/C1/C2, 재생 명령과 최종 보고서 경로를 확인한다. 점수/범위/제어를 임의 변경하거나 물리·수치 오류를 숨기지 않는다. 한도 조회는 quota.py를 쓰고, 300분 잔여 15% 이하나 확인 불가 시 안전한 상태를 기록하고 종료한다.
