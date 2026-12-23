"""Update the overnight handoff from the two durable collector ledgers."""
from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAIN = ROOT / "data_collection/insertion_saltelli_slot098_20261217"
PILOT = ROOT / "validation/insertion_slot098_pilot_20261217"
ANALYSIS = ROOT / "analysis/insertion_slot098_20261218"
STAGES = {
    "prepared": "독립 실행 서비스에서 파일럿 3회 실행",
    "pilot_running": "파일럿 검증 후 정식 Saltelli 수집",
    "collection_running": "정식 수집 완료 후 직접 Sobol 및 Hurdle B",
    "waiting_for_resume": "04:00 한도 점검 및 재개 승인 확인",
    "analysis_running": "분석, 평가, 선택기와 최종 문서 검증",
    "complete": "완료",
    "halted": "로그 확인 후 미완료 작업 재개",
}


def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def put(path, value):
    tmp = path.with_name(f".{path.name}.checkpoint.tmp")
    tmp.write_text(value)
    tmp.replace(path)


def checkpoint(phase, phase_change):
    prev = read(HERE / "progress.json")
    main = read(MAIN / "progress.json")
    pilot = read(PILOT / "progress.json")
    finished = main.get("counts", {}).get("finished", 0)
    pilot_finished = pilot.get("counts", {}).get("finished", 0)
    now = datetime.now(ZoneInfo("Asia/Seoul")).isoformat(timespec="seconds")
    record = dict(phase=phase, updated_at_kst=now, planned_rows=1024, finished_rows=finished,
                  pilot_finished=pilot_finished, main_progress=main, pilot_progress=pilot,
                  runtime=read(MAIN / "runtime.json"), pilot_runtime=read(PILOT / "runtime.json"),
                  mlp_complete=(ANALYSIS / "insertion_hurdle_final.npz").is_file(),
                  collection_path=str(MAIN), pilot_path=str(PILOT), analysis_path=str(ANALYSIS),
                  modified_physics_files=["source_frozen/minimal_scene/research_spec.py", "source_frozen/minimal_scene/research_tasks.py (message only)",
                                          "source_frozen/minimal_scene/config/research_b3_b5.json"],
                  next=STAGES[phase])
    put(HERE / "progress.json", json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    if phase_change and prev.get("phase") != phase:
        with (HERE / "INSERTION_OVERNIGHT_PROGRESS.md").open("a") as stream:
            stream.write(f"\n- {now} **{phase}** · 파일럿 {pilot_finished}/3 · Saltelli {finished}/1024 · {STAGES[phase]}\n")


if __name__ == "__main__":
    checkpoint(sys.argv[1], "--poll" not in sys.argv)
