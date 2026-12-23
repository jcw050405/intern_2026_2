#!/usr/bin/env bash
set -euo pipefail
run_dir="$(cd -- "$(dirname -- "$0")" && pwd -P)"
project="$(cd -- "$run_dir/../.." && pwd -P)"
python=/home/rllab/selective_probing_sim/.venv/bin/python
codex=/home/rllab/.nvm/versions/node/v24.22.0/bin/codex
export PATH="$(dirname -- "$codex"):$PATH"
export TZ=Asia/Seoul
cd "$project"
exec >>"$run_dir/logs/resume.log" 2>&1
exec 9>"$run_dir/resume.lock"
flock -n 9 || exit 0
echo "$(date -Iseconds) resume invoked"
[[ ! -f "$run_dir/DONE.json" ]] || exit 0
quota="$("$python" -B "$run_dir/quota.py")"
echo "$quota"
printf '%s\n' "$quota" >>"$run_dir/logs/quota.jsonl"
read -r decision reset < <(printf '%s\n' "$quota" | "$python" -B -c '
import json, sys
q = json.load(sys.stdin)
decision = "unknown"
if q["known"]:
    decision = "low" if q["remaining_percent"] <= 15 else "separate_limit" if q.get("separate_limit_exhausted") else "allow"
print(decision, q.get("resets_at_unix") or 0)
')
if [[ "$decision" != allow ]]; then
    echo "$(date -Iseconds) Codex deferred ($decision)"
    if [[ "$decision" == low && "${1:-}" != --retry ]]; then
        now="$(date +%s)"
        if (( reset >= now - 60 && reset <= now + 28800 )); then
            retry_at="$(date -d "@$((reset + 90))" '+%Y-%m-%d %H:%M:%S Asia/Seoul')"
            systemd-run --user --unit=insertion-overnight-20261217-retry \
                --on-calendar="$retry_at" --timer-property=AccuracySec=1s \
                --working-directory="$project" "$run_dir/resume_insertion.sh" --retry
            systemctl --user list-timers insertion-overnight-20261217-retry.timer --no-pager
        fi
    fi
    exit 0
fi
printf '%s\n' "$quota" >"$run_dir/analysis_allowed.json.tmp"
mv -T "$run_dir/analysis_allowed.json.tmp" "$run_dir/analysis_allowed.json"
"$run_dir/ensure_pipeline.sh"
if [[ ! -f "$run_dir/DONE.json" ]]; then
    # This workspace has no top-level Git repository. Keep configured sandbox and approvals.
    args=(exec --skip-git-repo-check --cd "$project" --output-last-message "$run_dir/logs/resume_reply.md")
    if [[ -s "$run_dir/session_id" ]]; then
        read -r session <"$run_dir/session_id"
        if [[ "$session" =~ ^[0-9a-f-]{36}$ ]] &&
           [[ -n "$(find /home/rllab/.codex/sessions -type f -name "rollout-*-$session.jsonl" -print -quit)" ]]; then
            args+=(resume "$session")
        fi
    fi
    echo "$(date -Iseconds) launching one non-interactive Codex turn"
    timeout 1200 "$codex" "${args[@]}" - <"$run_dir/resume_prompt.md"
fi
