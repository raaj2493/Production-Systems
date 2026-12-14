# TCP benchmark summary (20261214-143355)

N=10000, C=25, payload=128 B, rounds=3 (median of rounds)

| Server | req/s | avg ms | p50 ms | p90 ms | p95 ms | p99 ms | p99.9 ms | max ms | failed (total) |
|---|---|---|---|---|---|---|---|---|---|
| rust | 2060.52 | 12.101 | 12.735 | 13.365 | 13.724 | 15.291 | 22.914 | 25.890 | 0 |
| go | 23030.91 | 1.082 | 1.020 | 1.432 | 1.587 | 1.920 | 2.673 | 2.985 | 0 |

## Per-round

| Run | req/s | p50 ms | p99 ms | failed |
|---|---|---|---|---|
| rust-r1 | 2033.77 | 12.752 | 15.291 | 0 |
| rust-r2 | 2069.50 | 12.735 | 16.125 | 0 |
| rust-r3 | 2060.52 | 12.731 | 15.077 | 0 |
| go-r1 | 23686.60 | 1.020 | 1.774 | 0 |
| go-r2 | 23030.91 | 0.999 | 1.920 | 0 |
| go-r3 | 22506.11 | 1.020 | 2.059 | 0 |

## Server shutdown logs

```
rust: no summary
go:   Accepted: 31001 | Rejected: 0
```
