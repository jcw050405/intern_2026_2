"""One-second system samples; separate from timed physics loops."""
import json
from pathlib import Path
import subprocess
import time

root = Path(__file__).resolve().parent
last = None
with (root / 'utilization.jsonl').open('x') as output:
    while not (root / 'STOP_MONITOR').exists():
        fields = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:]))
        total, idle = sum(fields[:8]), fields[3]+fields[4]
        row = {'unix_time': time.time(), 'cpu_busy_percent': None}
        if last:
            row['cpu_busy_percent'] = 100*(1-(idle-last[1])/(total-last[0]))
        last = total, idle
        query = subprocess.run(['nvidia-smi', '--query-gpu=index,utilization.gpu,memory.used,temperature.gpu,power.draw',
                                '--format=csv,noheader,nounits'], capture_output=True, text=True)
        row['gpu_csv'] = query.stdout.strip()
        output.write(json.dumps(row)+'\n')
        output.flush()
        time.sleep(1)
