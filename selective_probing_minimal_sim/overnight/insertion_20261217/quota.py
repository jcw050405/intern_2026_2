"""Read the installed Codex app server's 300-minute allowance without a turn."""
import datetime as dt
import json
import math
import os
import selectors
import subprocess
import time
from zoneinfo import ZoneInfo

CODEX = "/home/rllab/.nvm/versions/node/v24.22.0/bin/codex"
KST = ZoneInfo("Asia/Seoul")


def fetch_rate_limits():
    with subprocess.Popen(
        [CODEX, "app-server", "--listen", "stdio://"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        def send(message):
            proc.stdin.write(json.dumps(message).encode() + b"\n")
            proc.stdin.flush()

        def read_response(request_id):
            deadline = time.monotonic() + 18
            buffer = b""
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout, selectors.EVENT_READ)
                while sel.select(max(0, deadline - time.monotonic())):
                    chunk = os.read(proc.stdout.fileno(), 65536)
                    if not chunk:
                        break
                    buffer += chunk
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        response = json.loads(line)
                        if response.get("id") == request_id:
                            if "error" in response:
                                raise RuntimeError("App Server returned an error for request " + str(request_id))
                            return response["result"]
                    if time.monotonic() >= deadline:
                        break
            raise TimeoutError("App Server response unavailable")

        try:
            send({"id": 1, "method": "initialize", "params": {
                "clientInfo": {"name": "insertion_overnight", "title": "Insertion overnight", "version": "1"}
            }})
            read_response(1)
            send({"method": "initialized"})
            send({"id": 2, "method": "account/rateLimits/read"})
            return read_response(2)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()


def main():
    output = {"checked_at_kst": dt.datetime.now(KST).isoformat(), "window_minutes": 300, "known": False}
    try:
        result = fetch_rate_limits()
        bucket = (result.get("rateLimitsByLimitId") or {}).get("codex") or result.get("rateLimits") or {}
        windows = [w for w in (bucket.get("primary"), bucket.get("secondary"))
                   if w and w.get("windowDurationMins") == 300]
        if len(windows) != 1:
            raise ValueError("App Server did not return one Codex 300-minute window")
        used, reset = windows[0]["usedPercent"], windows[0].get("resetsAt")
        if isinstance(used, bool) or not math.isfinite(used) or not 0 <= used <= 100:
            raise ValueError("Invalid usedPercent")
        weekly = next((w for w in (bucket.get("primary"), bucket.get("secondary"))
                       if w and w.get("windowDurationMins") == 10080), None)
        weekly_used = weekly.get("usedPercent") if weekly else None
        reached = bucket.get("rateLimitReachedType")
        output.update(known=True, used_percent=used, remaining_percent=100-used,
                      resets_at_unix=reset, resets_at_kst=dt.datetime.fromtimestamp(reset, KST).isoformat() if reset else None,
                      weekly_used_percent=weekly_used, rate_limit_reached_type=reached,
                      separate_limit_exhausted=(weekly_used is not None and weekly_used >= 100) or bool(reached))
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        output.update(known=False, reason=str(exc))
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
