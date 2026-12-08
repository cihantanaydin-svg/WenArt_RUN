#!/usr/bin/env bash
# Round P0 (8 Dec 2026, docs/roadmap_structure.md phase 0): the reading bake-off, pod arm. The open-weight models of
# check.yaml (qwen = Qwen3-VL-8B, glm = GLM-4.6V-Flash, agent = the 27B FP8 model) answer the committed items of
# `python -m wenart.read_bakeoff build` one model after another; nothing but the open models runs here (no closed model,
# no API key). Run by scripts/pod_entry.sh (cwd /workspace/repo; WENART_RESULTS, WENART_JOB_DIR and WENART_DEADLINE set;
# the watchdog and the self-stop are pod_entry.sh's).
#
#   scripts/gpu_run.py run --job scripts/jobs/read_bakeoff.sh --max-minutes 60 --purpose "P0: reading bake-off, pod arm"
#
# Steps (each timed; a failed step is recorded and the next one still runs; exit 1 when any failed):
#   1. setup: vLLM + the models of check.yaml (scripts/pod_setup_polish.sh, part check; HF_HOME on the container disk);
#   2. ask-<key> for each key of BAKEOFF_MODELS (default "qwen glm agent"): python -m wenart.read_bakeoff run --arm pod
#      --key <key> --serve (wenart.run.servers starts the server with the model's own flags and sizes it from the GPU's
#      memory and the model's sequences: 16k of context above 40 GB, two 1568 px images are about 6k tokens;
#      BAKEOFF_SERVER_FLAGS, empty by default, are appended and must not repeat a flag servers.py sets); nothing new is
#      sent after WENART_DEADLINE; the answers go to pod-<key>.json as they come;
#   3. summary: python -m wenart.read_bakeoff summary (the rules arm and any other arm file in the folder, too).
# The items (items.json and images/) come from the repo: BAKEOFF_ITEMS (default results/read_bakeoff/p0), built on the CPU
# and committed, so the pod answers exactly what was reviewed; the pod never builds them. Results: $WENART_RESULTS/read_bakeoff/ (a copy of that
# folder with the pod-<key>.json files and summary.md), the vLLM logs (tail 200) and this job's log.
#
# Env (all optional): BAKEOFF_MODELS, BAKEOFF_ITEMS, BAKEOFF_SERVER_FLAGS, BAKEOFF_KINDS (comma list), BAKEOFF_LIMIT.
set -Eeuo pipefail

WS="${WENART_WS:-/workspace}"
LOGS="${WENART_LOGS:-$WS/logs}"
REPO="${WENART_REPO:-$WS/repo}"
JOB="${JOB_ID:-read_bakeoff}"
LOG=$LOGS/read_bakeoff-$JOB.log
mkdir -p "$LOGS"
exec > >(tee -a "$LOG") 2>&1

JOB_DIR="${WENART_JOB_DIR:-$WS/jobs/$JOB}"
RESULTS="${WENART_RESULTS:-$JOB_DIR/results}"
FAST="${WENART_FAST:-/opt/wenart}"
PY="${WENART_PY:-$WS/venv/bin/python}"
export HF_HOME="${WENART_HF_HOME:-$FAST/hf}"
export HF_XET_HIGH_PERFORMANCE=1
export WENART_JOB_DIR="$JOB_DIR" WENART_RESULTS="$RESULTS" WENART_LOGS="$LOGS" WENART_PY="$PY"
BAKEOFF_MODELS="${BAKEOFF_MODELS:-qwen glm agent}"
BAKEOFF_ITEMS="${BAKEOFF_ITEMS:-results/read_bakeoff/p0}"
BAKEOFF_SERVER_FLAGS="${BAKEOFF_SERVER_FLAGS:-}"
OUT=$RESULTS/read_bakeoff
FAILED=()
START_STAMP=$LOGS/read_bakeoff-$JOB.start

ts() { date -u +%Y-%m-%dT%H:%M:%SZ; }
log() { echo "[$(ts)] read_bakeoff: $*"; }

case "${WENART_DEADLINE:-}" in
  '') ;;
  *[!0-9.]*) log "WENART_DEADLINE '${WENART_DEADLINE}' is not epoch seconds: ignored"; unset WENART_DEADLINE ;;
esac

copy_results() {
  mkdir -p "$RESULTS/logs" "$OUT"
  local f
  for f in "$LOGS"/vllm-*.log "$LOGS"/hf-download-*.log "$LOGS"/setup-polish-*.log; do
    if [ -f "$f" ] && [ "$f" -nt "$START_STAMP" ]; then
      tail -n 200 "$f" > "$RESULTS/logs/$(basename "$f")" 2>/dev/null || true
    fi
  done
  cp -f "$LOG" "$RESULTS/" 2>/dev/null || true
  log "results copied to $RESULTS: $(find "$RESULTS" -type f | wc -l) files"
}

# kill_vllm: a server left behind by a step that died (the pid file of wenart.run.servers).
kill_vllm() {
  local pid
  [ -f "$JOB_DIR/vllm.pid" ] || return 0
  pid=$(cat "$JOB_DIR/vllm.pid" 2>/dev/null) || pid=""
  if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
    log "stopping vllm (pid $pid) left by a step"
    kill -TERM -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
    sleep 10
    kill -KILL -- "-$pid" 2>/dev/null || true
  fi
  rm -f "$JOB_DIR/vllm.pid"
}

on_error() { log "ERROR at line $1: $2"; exit 1; }
trap 'on_error $LINENO "$BASH_COMMAND"' ERR
on_exit() {
  local rc=$?
  trap - ERR
  set +e
  kill_vllm
  copy_results
  log "job $JOB ends with exit code $rc"
  exit "$rc"
}
trap 'on_exit' EXIT
trap 'exit 143' TERM

# run_step <name> <command...>: timed, failure recorded, the job goes on, results flushed.
run_step() {
  local name=$1; shift
  local t0 rc=0
  t0=$(date +%s)
  log "step start: $name"
  "$@" || rc=$?
  log "step end: $name rc=$rc in $(( $(date +%s) - t0 )) s"
  if [ "$rc" -ne 0 ]; then FAILED+=("$name"); fi
  kill_vllm
  copy_results
  return 0
}

: > "$START_STAMP"
cd "$REPO"
mkdir -p "$RESULTS" "$OUT" "$JOB_DIR"
log "job $JOB: models [$BAKEOFF_MODELS], items $BAKEOFF_ITEMS, deadline ${WENART_DEADLINE:-none}, server flags '$BAKEOFF_SERVER_FLAGS'"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null || log "nvidia-smi failed"
if [ ! -f "$BAKEOFF_ITEMS/items.json" ]; then
  log "no $BAKEOFF_ITEMS/items.json: run 'python -m wenart.read_bakeoff build --out $BAKEOFF_ITEMS' and commit it first"
  exit 1
fi
# the pod works on a copy: the committed folder stays as built
cp -a "$BAKEOFF_ITEMS/." "$OUT/"
rm -rf "$OUT/_work"
log "items: $("$PY" -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["items"]))' "$OUT/items.json")"

run_step setup env AGENT_MODELS="agent" CHECK_MODELS="qwen glm" POLISH_RECOG_PARTS="vllm models" POLISH_MODE=final \
  POLISH_PHASES="check" bash scripts/pod_setup_polish.sh
export HF_HUB_OFFLINE=1

read -r -a KEYS <<< "$BAKEOFF_MODELS"
for key in "${KEYS[@]}"; do
  ARGS=(run --arm pod --key "$key" --serve --out "$OUT" --job-dir "$JOB_DIR" --logs-dir "$LOGS")
  if [ -n "$BAKEOFF_SERVER_FLAGS" ]; then ARGS+=(--server-flags "$BAKEOFF_SERVER_FLAGS"); fi
  if [ -n "${WENART_DEADLINE:-}" ]; then ARGS+=(--deadline "$WENART_DEADLINE"); fi
  if [ -n "${BAKEOFF_KINDS:-}" ]; then ARGS+=(--kinds "$BAKEOFF_KINDS"); fi
  if [ -n "${BAKEOFF_LIMIT:-}" ]; then ARGS+=(--limit "$BAKEOFF_LIMIT"); fi
  run_step "ask-$key" "$PY" -m wenart.read_bakeoff "${ARGS[@]}"
done

run_step summary "$PY" -m wenart.read_bakeoff summary --out "$OUT"

if [ "${#FAILED[@]}" -gt 0 ]; then
  log "FAILED steps: ${FAILED[*]}"
  exit 1
fi
log "all steps ok"
