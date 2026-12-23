# Insertion 0.98W 야간 실행 계획

사용자 승인 범위는 Insertion 전용 슬롯 변경, 대표 파일럿 3회, 신규 Saltelli 1,024행, 직접 Sobol, Hurdle B 학습과 오프라인 C0/C1/C2다. 이전 0.95W 수집과 Lift/Push의 원자료·모델·코드는 보존한다.

- 신규 수집 `data_collection/insertion_saltelli_slot098_20261217/`
- 파일럿 `validation/insertion_slot098_pilot_20261217/`
- 분석 `analysis/insertion_slot098_20261218/`
- 새벽 재개 2026-12-18 04:00 Asia/Seoul. Codex 300분 사용량은 App Server에서 확인한다.
- 독립 수집 프로세스의 상태는 collection의 runtime.json, progress.json, rows/, worker_results/ 및 episode receipts를 기준으로 판단한다.
- 파생 분석은 1,024개 고유 설계 행과 승인 실패만 사용한다. 외부 중단은 재개 대상으로 분류한다.

## 실행 확인

- systemd 사용자 타이머 insertion-overnight-20261217.timer는 2026-12-18 04:00:00 KST에 활성 등록했다. 로그는 logs/timer_registration.log, logs/resume.log 및 logs/quota.jsonl에 저장한다.
- 기존 Codex 스레드가 로컬 세션 아카이브에 있으면 해당 UUID로 비대화형 재개한다. 아카이브가 사라졌으면 같은 승인 범위의 resume_prompt.md로 새 실행을 한다. 한도 확인 실패 시 Codex를 호출하지 않는다. 낮은 한도에는 실제 resetsAt 이후 1회만 예약한다.
- 독립 물리 서비스 insertion-physics-20261217.service는 0.98W 파일럿 3회 및 정식 Saltelli 1,024행을 실행한다. 별도 로컬 복구 감시는 36시간 안에 외부 중단 조건에서만 최대 2회 재개한다. 사용자의 명시적 중단은 보존한다.
- 사용자 관리자 서비스가 활성이고 Linger=no다. Codex CLI 종료는 독립 서비스에 영향을 주지 않는다. 시스템이 꺼지거나 마지막 데스크톱 세션에서 로그아웃하면 해당 서비스의 지속은 보장되지 않는다.
- 활성 minimal_scene의 과거 기본 0.95W 코드는 보존했다. 새 실행의 물리 코드는 정식 collection/source_frozen에 있으며 새 run의 변경된 물리 파라미터는 슬롯 간격이다.
- 자료가 봉인되면 동일한 직접 Sobol, 기존 블록 분할 Hurdle 코드 및 공통 선택기를 호출한다. 04:00 한도 검사 통과 기록이 있을 때 분석을 시작한다.
- 최종 분석과 문서 발행 경로는 analysis/insertion_slot098_20261218/INSERTION_FINAL_SIMULATION_AND_HURDLE_REPORT_20261218.md다. 파생 점수, 그래프, 모델 가중치 및 재생 명령도 이 디렉터리에 저장한다.
