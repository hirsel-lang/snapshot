# Benchmark

Time of `diff.equal` followed by `diff.unified` on snapshots of 40-byte lines: equal,
with ten lines changed, and with every line changed, which the default edit-distance
cap refuses. `snapshot.check` skips the diff when the bytes are equal. The program
fails on a wrong answer.

From the root of the checkout:

```sh
hirsel build bench --release -o bench/run && bench/run
```

On one core of an Intel Core i9-13900, the median of three runs in milliseconds:

| Snapshot | Equal | Ten lines changed | Every line changed |
|---:|---:|---:|---:|
| 10 KB | 0.02 | 0.04 | 0.47 |
| 100 KB | 0.24 | 0.24 | 0.76 |
| 1 MB | 2.2 | 2.2 | 1.8 |
| 10 MB | 25 | 26 | 18 |
