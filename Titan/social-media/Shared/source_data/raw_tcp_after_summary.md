# TCP benchmark summary (20261214-151233)

N=10000, C=25, payload=128 B, rounds=3 (median of rounds)

| Server | req/s | avg ms | p50 ms | p90 ms | p95 ms | p99 ms | p99.9 ms | max ms | failed (total) |
|---|---|---|---|---|---|---|---|---|---|
| rust | 22016.58 | 1.132 | 1.005 | 1.603 | 1.852 | 3.629 | 7.498 | 8.405 | 0 |
| go | 23552.85 | 1.058 | 0.940 | 1.413 | 1.706 | 4.228 | 6.572 | 15.197 | 0 |

## Per-round

| Run | req/s | p50 ms | p99 ms | failed |
|---|---|---|---|---|
| rust-r1 | 22261.06 | 0.991 | 3.629 | 0 |
| rust-r2 | 22016.58 | 1.005 | 2.617 | 0 |
| rust-r3 | 11518.54 | 1.692 | 10.654 | 0 |
| go-r1 | 8045.52 | 1.349 | 28.952 | 0 |
| go-r2 | 23552.85 | 0.940 | 4.228 | 0 |
| go-r3 | 25361.91 | 0.904 | 3.045 | 0 |

## Server shutdown logs

```
rust: no summary
go:   Accepted: 31001 | Rejected: 0
```
