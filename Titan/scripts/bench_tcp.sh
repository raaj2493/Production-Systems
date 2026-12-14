#!/usr/bin/env bash
# TITAN — reproducible Go vs Rust raw TCP echo benchmark.
#
# Builds both servers + the shared client, runs warm-up, then ROUNDS measured
# runs per server in ABBA order (rust,go / go,rust / ...) to cancel out thermal
# drift on a passively cooled MacBook Air. Between runs it waits for TIME_WAIT
# sockets to drain so ephemeral-port exhaustion can't skew later runs.
#
# Usage:   scripts/bench_tcp.sh
# Tunables (env): ROUNDS N C PAYLOAD TIMEOUT WARMUP RUST_ADDR GO_ADDR
#
# Never touches port 8080 (owned by another local application).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ROUNDS="${ROUNDS:-5}"
N="${N:-10000}"
C="${C:-25}"
PAYLOAD="${PAYLOAD:-128}"
TIMEOUT="${TIMEOUT:-10s}"
WARMUP="${WARMUP:-1000}"
RUST_ADDR="${RUST_ADDR:-127.0.0.1:8082}"
GO_ADDR="${GO_ADDR:-127.0.0.1:8083}"
TIME_WAIT_MAX="${TIME_WAIT_MAX:-500}"

for a in "$RUST_ADDR" "$GO_ADDR"; do
  if [[ "${a##*:}" == "8080" ]]; then
    echo "Refusing to use port 8080 (reserved by another application)." >&2
    exit 1
  fi
done

STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/benchmarks/results/$STAMP-n$N-c$C-p$PAYLOAD"
mkdir -p "$OUT" "$ROOT/bin"

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }

# ---------------------------------------------------------------- build
log "Building (Go: go build, Rust: cargo build --release)"
go build -buildvcs=false -o bin/go-tcp-server ./go-tcp-server
go build -buildvcs=false -o bin/tcp-bench ./tcp-bench
(cd rust-tcp-server && cargo build --release ${CARGO_FLAGS:-} 2>&1 | tail -1)
cp rust-tcp-server/target/release/rust-tcp-server bin/rust-tcp-server

# ---------------------------------------------------------------- environment
{
  echo "date:      $(date)"
  echo "os:        $(sw_vers -productName) $(sw_vers -productVersion) ($(uname -m))"
  echo "cpu:       $(sysctl -n machdep.cpu.brand_string) ($(sysctl -n hw.ncpu) cores)"
  echo "memory:    $(( $(sysctl -n hw.memsize) / 1024 / 1024 / 1024 )) GB"
  echo "go:        $(go version)"
  echo "rustc:     $(rustc --version)"
  echo "somaxconn: $(sysctl -n kern.ipc.somaxconn)"
  echo "ports:     $(sysctl -n net.inet.ip.portrange.first)-$(sysctl -n net.inet.ip.portrange.last)"
  echo "tcp.msl:   $(sysctl -n net.inet.tcp.msl) ms"
  echo "power:     $(pmset -g batt | head -1)"
  echo "params:    ROUNDS=$ROUNDS N=$N C=$C PAYLOAD=$PAYLOAD TIMEOUT=$TIMEOUT WARMUP=$WARMUP"
} > "$OUT/environment.txt"
cat "$OUT/environment.txt"

# ---------------------------------------------------------------- helpers
port_busy() { lsof -nP -iTCP:"${1##*:}" -sTCP:LISTEN >/dev/null 2>&1; }

wait_for_port() {
  for _ in $(seq 1 50); do
    nc -z "${1%:*}" "${1##*:}" >/dev/null 2>&1 && return 0
    sleep 0.1
  done
  echo "Server on $1 did not start" >&2
  return 1
}

time_wait_count() { netstat -an -p tcp 2>/dev/null | grep -c TIME_WAIT || true; }

wait_for_time_wait() {
  local waited=0
  while (( $(time_wait_count) > TIME_WAIT_MAX )); do
    (( waited == 0 )) && log "Waiting for TIME_WAIT sockets to drain ($(time_wait_count))..."
    sleep 2; waited=$((waited + 2))
    (( waited >= 120 )) && { log "TIME_WAIT still high after 120s; continuing"; break; }
  done
  sleep 2 # short idle period so both runs start from the same state
}

RUST_PID=""; GO_PID=""
stop_servers() {
  # Graceful Ctrl+C-equivalent shutdown; verifies queue draining works.
  [[ -n "$RUST_PID" ]] && kill -INT "$RUST_PID" 2>/dev/null || true
  [[ -n "$GO_PID"   ]] && kill -INT "$GO_PID"   2>/dev/null || true
  [[ -n "$RUST_PID" ]] && wait "$RUST_PID" 2>/dev/null || true
  [[ -n "$GO_PID"   ]] && wait "$GO_PID"   2>/dev/null || true
  RUST_PID=""; GO_PID=""
}
trap stop_servers EXIT
trap 'stop_servers; exit 130' INT TERM

# ---------------------------------------------------------------- start servers
for a in "$RUST_ADDR" "$GO_ADDR"; do
  if port_busy "$a"; then
    echo "Port ${a##*:} is already in use. Stop that process first." >&2
    exit 1
  fi
done

./bin/rust-tcp-server > "$OUT/rust-server.log" 2>&1 & RUST_PID=$!
./bin/go-tcp-server -addr "$GO_ADDR" > "$OUT/go-server.log" 2>&1 & GO_PID=$!
wait_for_port "$RUST_ADDR"
wait_for_port "$GO_ADDR"
log "Rust pid=$RUST_PID on $RUST_ADDR | Go pid=$GO_PID on $GO_ADDR"

addr_of() { [[ "$1" == rust ]] && echo "$RUST_ADDR" || echo "$GO_ADDR"; }

run_bench() { # server n outfile
  ./bin/tcp-bench -addr "$(addr_of "$1")" -n "$2" -c "$C" \
    -payload "$PAYLOAD" -timeout "$TIMEOUT" -label "$1" > "$3" || true
}

# ---------------------------------------------------------------- warm-up
for s in rust go; do
  log "Warm-up $s ($WARMUP requests)"
  run_bench "$s" "$WARMUP" "$OUT/warmup-$s.txt"
done

# ---------------------------------------------------------------- measured runs
for r in $(seq 1 "$ROUNDS"); do
  if (( r % 2 == 1 )); then order="rust go"; else order="go rust"; fi
  for s in $order; do
    wait_for_time_wait
    log "Round $r/$ROUNDS: $s"
    run_bench "$s" "$N" "$OUT/$s-r$r.txt"
    grep -E 'Failed:|Throughput:|p50:|p99:' "$OUT/$s-r$r.txt" | tr -s ' ' | paste -sd' ' - | sed 's/^/    /'
  done
done

stop_servers
log "Servers stopped gracefully"

# ---------------------------------------------------------------- summary
field() { awk -v k="$1" '$1==k {print $2}' "$2"; }
median() { sort -g | awk '{a[NR]=$1} END {if (NR==0) {print "n/a"} else if (NR%2) {print a[(NR+1)/2]} else {printf "%.3f\n", (a[NR/2]+a[NR/2+1])/2}}'; }

{
  echo "# TCP benchmark summary ($STAMP)"
  echo
  echo "N=$N, C=$C, payload=$PAYLOAD B, rounds=$ROUNDS (median of rounds)"
  echo
  echo "| Server | req/s | avg ms | p50 ms | p90 ms | p95 ms | p99 ms | p99.9 ms | max ms | failed (total) |"
  echo "|---|---|---|---|---|---|---|---|---|---|"
  for s in rust go; do
    files=("$OUT/$s"-r*.txt)
    row="| $s"
    for k in Throughput: avg: p50: p90: p95: p99: p99.9: max:; do
      row+=" | $(for f in "${files[@]}"; do field "$k" "$f"; done | median)"
    done
    failed=$(for f in "${files[@]}"; do field Failed: "$f"; done | awk '{s+=$1} END {print s}')
    echo "$row | $failed |"
  done
  echo
  echo "## Per-round"
  echo
  echo "| Run | req/s | p50 ms | p99 ms | failed |"
  echo "|---|---|---|---|---|"
  for f in "$OUT"/rust-r*.txt "$OUT"/go-r*.txt; do
    echo "| $(basename "$f" .txt) | $(field Throughput: "$f") | $(field p50: "$f") | $(field p99: "$f") | $(field Failed: "$f") |"
  done
  echo
  echo "## Server shutdown logs"
  echo
  echo '```'
  echo "rust: $(grep -E 'Accepted:' "$OUT/rust-server.log" || echo 'no summary')"
  echo "go:   $(grep -E 'Accepted:' "$OUT/go-server.log" || echo 'no summary')"
  echo '```'
} > "$OUT/summary.md"

echo
cat "$OUT/summary.md"
log "Results: $OUT"
