# Performance benchmark - ptgen app-core

- Date: 2026-12-15
- Version: app-core 0.1.0
- Script: `benchmarks/run_benchmarks.py`
- Raw data: `benchmarks/results.json`, `benchmarks/results.md`
- Command: `python benchmarks/run_benchmarks.py --json benchmarks/results.json --markdown benchmarks/results.md --sizes 10,50,100,250,500,1000`

## 1. Environment

| Item | Value |
|---|---|
| Python | 3.15.0 |
| OS | Windows 11 |
| Processor | Intel64 Family 6 Model 154 Stepping 4 (GenuineIntel) |
| Repetitions | 3, median reported |
| Memory method | `tracemalloc` peak per stage |

Single-machine measurement. Absolute times will vary on other hardware.

## 2. Workload

A synthetic star topology per size N:

- N devices: one core router with N-1 interfaces, N-1 leaf switches with one interface each.
- N-1 links, N-1 `/30` segments, N-1 addressing entries.
- No VLANs, no services.
- Stages measured separately: JSON parse, IR validation, topology processing, network calculation, configuration planning, and the full 24-rule validation.

This shape stresses interface, link, segment, and addressing counts. It is not a customer topology and does not include `.pkt` export.

## 3. Results

Median milliseconds per stage:

| Devices | JSON parse | IR validation | Topology | Network calc | Config planning | Validation |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.572 | 16.267 | 1.260 | 0.790 | 1.947 | 2.280 |
| 50 | 3.569 | 87.674 | 6.133 | 4.968 | 10.784 | 15.052 |
| 100 | 6.379 | 179.419 | 13.004 | 13.747 | 28.353 | 46.298 |
| 250 | 17.649 | 440.919 | 32.082 | 56.380 | 69.457 | 199.389 |
| 500 | 42.182 | 893.442 | 65.411 | 187.999 | 131.531 | 692.830 |
| 1000 | 85.891 | 1744.316 | 139.482 | 1242.841 | 296.525 | 2565.655 |

Peak traced memory (KiB, maximum stage per size):

| Devices | JSON parse | IR validation | Topology | Network calc | Config planning | Validation |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 29.4 | 7.2 | 22.4 | 15.0 | 49.2 | 16.7 |
| 50 | 160.9 | 21.2 | 106.1 | 74.0 | 288.0 | 73.1 |
| 100 | 335.5 | 44.2 | 232.1 | 154.0 | 593.6 | 153.9 |
| 250 | 861.4 | 105.9 | 552.3 | 400.2 | 1508.0 | 398.8 |
| 500 | 1737.1 | 211.1 | 1149.6 | 807.7 | 3032.5 | 810.9 |
| 1000 | 3491.3 | 424.5 | 2236.5 | 1625.2 | 6083.7 | 1699.2 |

Indicative end-to-end sum of stage medians (not a single run):

| Devices | Sum (ms) |
|---:|---:|
| 10 | 23.1 |
| 50 | 128.2 |
| 100 | 287.2 |
| 250 | 815.9 |
| 500 | 2013.4 |
| 1000 | 6074.7 |

## 4. Analysis

- **Scaling is roughly linear for IR validation, topology, and configuration planning.** From 500 to 1000 devices, IR validation grew 2.0x, topology 2.1x, and configuration planning 2.3x.
- **Validation grew 3.7x** from 500 to 1000 (693 ms to 2566 ms). The remaining superlinear cost is in the pairwise rules (`IP-002`, `IP-003`) and per-VLAN graph work (`SW-004`).
- **Network calculation grew 6.6x** (188 ms to 1243 ms), dominated by the O(n^2) `detect_overlaps` check and VLSM over 1000 requests.
- **Memory is modest:** the largest traced stage at 1000 devices is configuration planning at about 5.9 MiB, followed by JSON parse at 3.4 MiB. Interpreter and library overhead are outside tracemalloc.
- **The earlier quadratic IR validation was fixed.** Before the interval-index change, IR validation at 500 devices measured 14.5 s; it now measures 0.89 s (about 16x faster).

## 5. Bottlenecks (ranked at 1000 devices)

1. Validation, 2566 ms (42% of the stage sum).
2. IR validation, 1744 ms (29%).
3. Network calculation, 1243 ms (20%).
4. Configuration planning, 297 ms (5%).
5. Topology, 139 ms (2%).
6. JSON parse, 86 ms (1%).

## 6. Recommended targets

These are engineering targets derived from the measurements above on this machine. They are **not** product SLAs or customer commitments.

| Stage | Measured at 1000 | Recommended target | Rationale |
|---|---:|---:|---|
| IR validation | 1.74 s | <= 2.0 s | Current headroom; keep as a regression guard |
| Topology | 0.14 s | <= 0.25 s | Small share; regression guard |
| Network calculation | 1.24 s | <= 1.5 s short term; <= 0.5 s after overlap optimization | Pairwise overlap is the main cost |
| Configuration planning | 0.30 s | <= 0.5 s | Linear today |
| Validation | 2.57 s | <= 3.0 s short term; <= 1.0 s after pairwise-rule optimization | Largest cost |
| End-to-end offline sum | 6.07 s | <= 10 s at 1000; <= 1 s at 250 | 250 devices already take 0.82 s |
| Peak stage memory | 5.9 MiB | <= 64 MiB per job | Leaves room for interpreter overhead and concurrent jobs |

## 7. Recommended optimizations

1. Reuse the merged interval index in `IP-002` instead of comparing each interface against every network.
2. Replace pairwise `IP-003` overlap detection with a sort-and-sweep algorithm.
3. Restrict `SW-004` graph work to VLANs that actually have links, and cache per-VLAN adjacency.
4. Cache the compiled JSON Schema validator per process (already constructed once per loader instance).
5. Add a benchmark regression threshold in CI using the recommended targets, with a hardware-specific margin.

## 8. Caveats

- No Packet Tracer export is measured: the exporter cannot produce a file.
- `tracemalloc` adds overhead and reports Python allocations only.
- The synthetic star topology is not representative of every real design.
- Medians of three runs are indicative, not statistically rigorous.
- Results must be re-measured after any optimization or on different hardware.
