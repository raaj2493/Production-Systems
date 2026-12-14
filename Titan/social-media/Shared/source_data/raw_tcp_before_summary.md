# TCP benchmark summary (20261214-144913)

N=10000, C=25, payload=128 B, rounds=3 (median of rounds)

| Server | req/s | avg ms | p50 ms | p90 ms | p95 ms | p99 ms | p99.9 ms | max ms | failed (total) |
|---|---|---|---|---|---|---|---|---|---|
| rust | 2163.00 | 11.554 | 12.598 | 13.532 | 14.077 | 15.440 | 17.961 | 23.750 | 0 |
| go | 24215.94 | 1.030 | 0.929 | 1.351 | 1.714 | 2.871 | 5.183 | 6.080 | 0 |

## Per-round

| Run | req/s | p50 ms | p99 ms | failed |
|---|---|---|---|---|
| rust-r1 | 2163.00 | 12.598 | 18.855 | 0 |
| rust-r2 | 2263.78 | 12.325 | 15.440 | 0 |
| rust-r3 | 2139.39 | 12.603 | 14.889 | 0 |
| go-r1 | 24215.94 | 0.929 | 2.871 | 0 |
| go-r2 | 24875.40 | 0.916 | 2.247 | 0 |
| go-r3 | 23635.78 | 0.939 | 3.276 | 0 |

## Server shutdown logs

```
rust: no summary
go:   Accepted: 31001 | Rejected: 0
```
