# 처음 읽어주세요 — 데스크톱 Codex 설치 꾸러미

## 이 파일은 무엇인가?
이 꾸러미는 실제 PiPER/CAN이 연결된 노트북이 아니라 **MuJoCo 시뮬레이션 데스크톱**을 위한 Codex 컨텍스트입니다.

해당 컴퓨터의 프로젝트 폴더는 다음과 같이 확인되었습니다.

```text
/home/rllab/selective_probing_minimal_sim/
├── minimal_scene/
└── robot_models/
```

## 사용자 작업 — 압축 해제 후 Codex 실행

1. 이 ZIP을 데스크톱의 `~/Downloads`에 다운로드합니다.
2. 기존 `AGENTS.md`가 이미 있다면 백업을 먼저 만드세요. 프로젝트 자료/실험 결과를 덮어쓰지 마세요.
3. 터미널에서 다음을 실행합니다.

```bash
cd ~/selective_probing_minimal_sim
unzip -n ~/Downloads/capstone_desktop_codex_pack_2026-10-17.zip -d ~/selective_probing_minimal_sim
ls AGENTS.md README_FIRST.md docs/RESEARCH_DECISIONS.md docs/SIMULATION_TECHNICAL_STATUS.md
codex
```

**주의:** `unzip -n`은 같은 이름의 파일이 있으면 기존 파일을 유지합니다. 기존 `AGENTS.md`가 있다면 Codex 지침이 예전 내용일 수 있으므로 사용자에게 알려주세요.

4. Codex에서 `/model`을 입력해 `GPT-6.1-Sol`, reasoning `Medium`을 선택합니다.
5. `docs/NEXT_STEPS.md`의 첫 프롬프트를 Codex에 입력합니다.

이후 Codex는 파일 읽기, 명령 실행, 로그 분석을 직접 수행하므로 사용자가 매번 터미널 출력 사진을 찍을 필요가 없습니다.

## 파일 설명

```text
AGENTS.md                       Codex 행동 규칙 (데스크톱용)
README_FIRST.md                 이 설치 안내

docs/RESEARCH_DECISIONS.md      최신 연구 내용·승인 상태
docs/SIMULATION_TECHNICAL_STATUS.md  MuJoCo 구현·실행 결과·문제
docs/PROVENANCE_AND_OPEN_ITEMS.md   자료 출처·불일치·미확정
docs/NEXT_STEPS.md              첫 Codex 입력문과 후속 순서

docs/source/                    사용자가 첨부한 원본 MD의 무수정 사본
```

이 꾸러미가 현재 데스크톱의 프로그램 파일을 직접 읽거나 수정한 것은 아닙니다. 실제 코드와 가상환경 상태는 데스크톱에서 Codex가 검사해야 합니다.
