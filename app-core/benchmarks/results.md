# Benchmark results

- Measured: 2026-12-15T14:14:13Z
- Python 3.15.0 on Windows 11
- Processor: Intel64 Family 6 Model 154 Stepping 4, GenuineIntel
- Median of 3 runs; memory is tracemalloc peak.

| Devices | IR bytes | Stage | Median ms | Peak KiB |
|---:|---:|---|---:|---:|
| 10 | 9660 | json_parse | 0.572 | 29.4 |
| 10 | 9660 | ir_validation | 16.267 | 7.2 |
| 10 | 9660 | topology | 1.26 | 22.4 |
| 10 | 9660 | network_calculation | 0.79 | 15.0 |
| 10 | 9660 | configuration_planning | 1.947 | 49.2 |
| 10 | 9660 | validation | 2.28 | 16.7 |
| 50 | 48962 | json_parse | 3.569 | 160.9 |
| 50 | 48962 | ir_validation | 87.674 | 21.2 |
| 50 | 48962 | topology | 6.133 | 106.1 |
| 50 | 48962 | network_calculation | 4.968 | 74.0 |
| 50 | 48962 | configuration_planning | 10.784 | 288.0 |
| 50 | 48962 | validation | 15.052 | 73.1 |
| 100 | 98116 | json_parse | 6.379 | 335.5 |
| 100 | 98116 | ir_validation | 179.419 | 44.2 |
| 100 | 98116 | topology | 13.004 | 232.1 |
| 100 | 98116 | network_calculation | 13.747 | 154.0 |
| 100 | 98116 | configuration_planning | 28.353 | 593.6 |
| 100 | 98116 | validation | 46.298 | 153.9 |
| 250 | 248248 | json_parse | 17.649 | 861.4 |
| 250 | 248248 | ir_validation | 440.919 | 105.9 |
| 250 | 248248 | topology | 32.082 | 552.3 |
| 250 | 248248 | network_calculation | 56.38 | 400.2 |
| 250 | 248248 | configuration_planning | 69.457 | 1508.0 |
| 250 | 248248 | validation | 199.389 | 398.8 |
| 500 | 498058 | json_parse | 42.182 | 1737.1 |
| 500 | 498058 | ir_validation | 893.442 | 211.1 |
| 500 | 498058 | topology | 65.411 | 1149.6 |
| 500 | 498058 | network_calculation | 187.999 | 807.7 |
| 500 | 498058 | configuration_planning | 131.531 | 3032.5 |
| 500 | 498058 | validation | 692.83 | 810.9 |
| 1000 | 997682 | json_parse | 85.891 | 3491.3 |
| 1000 | 997682 | ir_validation | 1744.316 | 424.5 |
| 1000 | 997682 | topology | 139.482 | 2236.5 |
| 1000 | 997682 | network_calculation | 1242.841 | 1625.2 |
| 1000 | 997682 | configuration_planning | 296.525 | 6083.7 |
| 1000 | 997682 | validation | 2565.655 | 1699.2 |
