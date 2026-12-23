"""Stop the coordinator immediately after a fully recorded confirmation goal."""
from pathlib import Path
import json,os,signal,time
from goal_watch import user_goal_met
from search_runner import summarize,atomic
P=Path(__file__).resolve().parent
seen={};offset=0
while not (P/'final_summary.json').exists():
 f=P/'trial_results.jsonl'
 if f.exists() and f.stat().st_size>offset:
  with f.open() as h:
   h.seek(offset)
   for line in h:
    try:r=json.loads(line)
    except ValueError:break
    offset+=len(line.encode())
    if r['phase']!='confirmation':continue
    seen.setdefault(r['batch'],{})[r['sample']['sample_id']]=r['diagnostic']
  for index,rows in seen.items():
   batch=next(P.glob('batches/B%03d_confirmation'%index))
   m=json.loads((batch/'collection_manifest.json').read_text())
   summary=summarize(list(rows.values()))
   b={'phase':'confirmation','planned':m['planned_total'],'summary':summary}
   if user_goal_met(b):
    record={'reason':'user_empirical_frequency_goal_met_full_confirmation_journal','batch':index,'summary':summary,'requested_unix':time.time()}
    if not (P/'STOP_REQUESTED.json').exists():atomic(P/'STOP_REQUESTED.json',record)
    atomic(P/'GOAL_STOP_EVIDENCE.json',record)
    pid=json.loads((P/'experiment_manifest.json').read_text())['coordinator_pid']
    try:
     args=Path('/proc/%s/cmdline'%pid).read_bytes().split(b'\0')
     if any(x.endswith(b'/search_runner.py') for x in args):os.kill(pid,signal.SIGINT)
    except ProcessLookupError:pass
    except FileNotFoundError:pass
    raise SystemExit(0)
 time.sleep(.01)
