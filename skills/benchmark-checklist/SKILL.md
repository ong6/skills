---
name: benchmark-checklist
description: >-
  Vets a performance, latency, throughput, or eval benchmark before reporting or acting on a number
  (profiled bottleneck, fair tuning, physical limits, error counts, alternating repeat runs,
  end-to-end share, and proof the work ran). Use whenever running a benchmark, measuring latency,
  comparing models or configs, or claiming a speedup or regression. Not for rough estimates with
  no measured run, or qualitative architecture tradeoffs.
---

# Benchmark Checklist

Apply this gate before trusting, reporting, or acting on any measured performance number: a before/after diff, a latency budget, a regression claim, or a model/library/config comparison. Answer each question from a real run, not a guess about the code.

**Quick ballpark exception:** When the user only asks for a rough ballpark, one run is enough — still check questions 4 and 7 and label it as a single run. A choice between options is never a ballpark.

## Before running

- Write down the exact claim you intend to test (for example, "p50 turn latency drops 25% on 100-turn replay").
- Read the benchmark harness so you know what it times, counts, warms up, and ignores.
- Check host load (`uptime`, core count via `nproc` or `sysctl -n hw.ncpu`). If the box is busy and cannot be quieted, interleave runs so both sides see the same noise and note it.

## Seven vetting questions

1. **What is the limiter?** Profile in a separate run you do not report (profilers add overhead). Use CPU/IO monitoring (`top`, `pidstat`) and a real profiler (`py-spy`, `node --cpu-prof`, `perf`, trace spans) to map the hot spot to source. Check the load generator too — if it saturates first, you measured the harness. If a change did not move the number, the limiter explains why.
2. **Were all sides tuned fairly?** Run every option the way production runs it: release builds, production flags, batching/transaction settings, connection pools, realistic cache warmth, and identical data/versions. Comparing a tuned path against defaults compares configurations, not implementations. If a setting is the bottleneck (debug build, missing index, commit per row), tune it and re-measure before picking a winner.
3. **Does it violate physical limits?** Do the back-of-the-envelope math: throughput vs disk/network bandwidth, ops/sec times cost vs core count, and Amdahl's law (removing a 10% stage yields at most an 11% speedup). A result past a physical limit measured a cache hit, no-op, or bug.
4. **Did it error or produce wrong outputs?** Count failures, timeouts, retries, and non-2xx responses, and verify output correctness. Fast rejections and early timeouts look like speedups. Add error counting if the script lacks it.
5. **Does it reproduce?** Run each side at least 5 times, alternating (`A, B, A, B, ...`) so warmup, caches, and thermal/background drift favor neither. Report median and range (or p50/p95). A gap smaller than run-to-run spread is **no measurable difference**.
6. **Does it matter end-to-end?** Pair any microbenchmark with the end-to-end user path at realistic payload sizes and concurrency, and state the micro piece's share of the whole.
7. **Did the work actually happen inside the timer?** Confirm requests reached the server, rows were committed, bytes were read, and results were consumed. Unawaited promises, uniterated generators, dead-code elimination, and cached responses produce bogus numbers.

## Report format

- **Verdict first:** `faster`, `slower`, `no measurable difference`, or `inconclusive`.
- **Evidence line:** metric + unit, run count, median and range, and named limiter (for example, *"p50 41 ms -> 33 ms, median of 7 alternating runs, range 32–35 ms after, limited by single-core JSON parsing"*).
- **Inconclusive rule:** Call the result `inconclusive` whenever a difference is claimed without a named limiter, one side ran untuned, or questions 4 and 7 were not checked. Name the exact gap.
