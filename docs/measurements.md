# Recorded measurements

We ran the full study twice on the same inputs, then timed the primary comparison alone with new inputs. The [study design](design.md) explains how we paired the calls.

## Time added by the ninth query

For each pair, subtract the time for eight queries from the time for nine. The table reports the median of those differences in microseconds at 4,096 keys. Both full runs showed a slowdown, but the size changed substantially. We did not record power or thermal conditions for those runs, so we cannot attribute the difference to a specific cause. A and B used the same seed and opposite starting orders. Each half contains ten pairs in each order.

| Run | Pairs slower at nine | Median across processes (µs) |
| --- | ---: | ---: |
| Run 1 | 319 / 320 | +392.6 |
| Run 2 | 316 / 320 | +240.2 |
| Isolated | 315 / 320 | +250.3 |

### Differences by process

| Run | Seed | All | Eight first | Nine first | First half | Last half |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 17 A | +436.8 | +431.4 | +448.8 | +484.9 | +431.4 |
| 1 | 17 B | +275.6 | +281.4 | +275.6 | +251.2 | +307.5 |
| 1 | 29 A | +380.8 | +381.3 | +374.4 | +380.8 | +377.4 |
| 1 | 29 B | +609.2 | +632.6 | +584.0 | +760.2 | +567.5 |
| 1 | 61 A | +498.0 | +532.6 | +468.4 | +547.7 | +468.4 |
| 1 | 61 B | +258.0 | +270.7 | +248.0 | +268.2 | +255.7 |
| 1 | 89 A | +220.0 | +228.1 | +220.0 | +220.0 | +225.8 |
| 1 | 89 B | +404.3 | +407.9 | +404.3 | +347.8 | +422.8 |
| 2 | 17 A | +220.9 | +254.7 | +213.0 | +252.2 | +214.0 |
| 2 | 17 B | +236.7 | +236.7 | +219.8 | +226.2 | +242.9 |
| 2 | 29 A | +374.8 | +374.8 | +388.9 | +402.6 | +361.1 |
| 2 | 29 B | +248.4 | +251.7 | +223.2 | +239.7 | +248.4 |
| 2 | 61 A | +243.6 | +243.6 | +226.1 | +252.5 | +218.5 |
| 2 | 61 B | +248.5 | +247.7 | +251.4 | +247.7 | +261.1 |
| 2 | 89 A | +212.1 | +191.0 | +237.2 | +193.2 | +228.0 |
| 2 | 89 B | +209.7 | +244.5 | +202.3 | +207.9 | +222.8 |
| Isolated | 131 A | +255.6 | +239.2 | +256.1 | +261.7 | +230.4 |
| Isolated | 131 B | +233.8 | +233.8 | +232.0 | +251.9 | +207.6 |
| Isolated | 149 A | +201.1 | +224.0 | +197.6 | +198.6 | +229.5 |
| Isolated | 149 B | +256.0 | +259.8 | +244.1 | +205.6 | +266.8 |
| Isolated | 167 A | +242.3 | +213.5 | +274.4 | +233.9 | +257.6 |
| Isolated | 167 B | +245.0 | +243.4 | +245.3 | +245.8 | +243.0 |
| Isolated | 191 A | +259.6 | +231.8 | +260.7 | +262.5 | +209.5 |
| Isolated | 191 B | +258.1 | +259.1 | +258.1 | +263.7 | +257.9 |

## Neighboring shapes and variants

The [variant definitions](reproduce.md#check-numerical-agreement) describe the change from the default. Times are in microseconds. For each quantity, take the median within a process, then the median across processes. The paired difference can differ from the subtraction of the two time columns. The range spans the eight process medians of paired differences.

Each peak is the increase in MLX active memory above the resident baseline in KiB. Each column summarizes 24 separate measurements with idle buffers cleared. A single value means all readings agreed before rounding. Explicit attention includes an additional two bytes in several rows.

### Run 1

| Variant | Keys | Queries | Peak KiB | Smaller | Larger | Difference | Range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fast | 512 | 8 → 9 | 8 → 9 | 213.7 | 242.9 | +31.8 | +25.7 to +94.9 |
| fast | 1,023 | 8 → 9 | 8 → 9 | 225.3 | 316.2 | +85.2 | +59.0 to +145.6 |
| fast | 1,024 | 8 → 9 | 552 → 9 | 259.7 | 351.1 | +87.6 | +59.3 to +206.0 |
| fast | 1,025 | 8 → 9 | 1096 → 9 | 248.4 | 318.3 | +69.9 | +45.0 to +187.6 |
| fast | 2,048 | 8 → 9 | 1096 → 9 | 258.1 | 409.9 | +138.6 | +103.4 to +300.7 |
| fast | 4,096 | 8 → 9 | 1096 → 9 | 337.2 | 739.4 | +392.6 | +220.0 to +609.2 |
| fast | 8,192 | 8 → 9 | 1096 → 9 | 398.3 | 1101.6 | +655.1 | +471.2 to +757.4 |
| fast | 4,096 | 7 → 8 | 967 → 1096 | 288.3 | 299.0 | +13.5 | +7.2 to +27.3 |
| fast | 4,096 | 9 → 10 | 9 → 10 | 701.6 | 674.8 | +1.7 | -155.9 to +134.7 |
| explicit | 4,096 | 8 → 9 | 520.002 → 585.002 | 717.6 | 701.0 | +5.0 | -45.3 to +47.1 |
| causal | 4,096 | 8 → 9 | 1096 → 9 | 346.8 | 701.8 | +355.0 | +243.0 to +594.4 |
| gqa | 4,096 | 8 → 9 | 1096 → 9 | 335.2 | 702.2 | +348.1 | +228.9 to +499.5 |
| wide | 4,096 | 8 → 9 | 2128 → 32 | 362.9 | 1168.2 | +793.8 | +663.5 to +893.1 |
| fp32 | 4,096 | 8 → 9 | 2128 → 32 | 307.8 | 684.8 | +360.4 | +274.3 to +661.2 |
| h6 | 4,096 | 8 → 9 | 838 → 6.75 | 270.5 | 517.2 | +242.0 | +200.8 to +465.8 |
| h12 | 4,096 | 8 → 9 | 1644 → 13.5 | 392.1 | 690.9 | +275.3 | +201.8 to +412.7 |

### Run 2

| Variant | Keys | Queries | Peak KiB | Smaller | Larger | Difference | Range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fast | 512 | 8 → 9 | 8 → 9 | 207.9 | 240.0 | +27.7 | +24.3 to +71.6 |
| fast | 1,023 | 8 → 9 | 8 → 9 | 221.7 | 291.7 | +68.7 | +56.7 to +151.6 |
| fast | 1,024 | 8 → 9 | 552 → 9 | 232.3 | 280.3 | +54.7 | +42.8 to +123.4 |
| fast | 1,025 | 8 → 9 | 1096 → 9 | 232.0 | 288.7 | +52.1 | +48.9 to +95.7 |
| fast | 2,048 | 8 → 9 | 1096 → 9 | 247.0 | 357.4 | +109.1 | +101.0 to +160.0 |
| fast | 4,096 | 8 → 9 | 1096 → 9 | 276.5 | 527.8 | +240.2 | +209.7 to +374.8 |
| fast | 8,192 | 8 → 9 | 1096 → 9 | 333.7 | 877.4 | +534.8 | +470.7 to +609.9 |
| fast | 4,096 | 7 → 8 | 967 → 1096 | 265.6 | 277.9 | +12.5 | +9.3 to +19.5 |
| fast | 4,096 | 9 → 10 | 9 → 10 | 528.6 | 538.2 | +6.2 | +0.1 to +116.0 |
| explicit | 4,096 | 8 → 9 | 520.002 → 585.002 | 535.4 | 530.8 | -1.4 | -6.4 to +9.7 |
| causal | 4,096 | 8 → 9 | 1096 → 9 | 283.6 | 535.7 | +246.2 | +193.3 to +285.9 |
| gqa | 4,096 | 8 → 9 | 1096 → 9 | 277.5 | 515.1 | +233.9 | +196.1 to +262.2 |
| wide | 4,096 | 8 → 9 | 2128 → 32 | 300.4 | 861.4 | +548.0 | +476.1 to +833.2 |
| fp32 | 4,096 | 8 → 9 | 2128 → 32 | 284.8 | 601.5 | +311.5 | +272.2 to +422.8 |
| h6 | 4,096 | 8 → 9 | 838 → 6.75 | 266.6 | 474.6 | +207.6 | +198.1 to +285.8 |
| h12 | 4,096 | 8 → 9 | 1644 → 13.5 | 311.1 | 473.2 | +166.9 | +154.8 to +193.7 |

## Splitting the same nine queries

A negative difference means splitting was faster. The first two time columns summarize each arm separately. The paired difference is the median across process medians. The order columns give the range of process medians for each call order. All times are in microseconds.

| Run | Keys | Whole | Split | Difference | Whole first | Split first | Peak KiB, whole → split |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,023 | 295.6 | 271.8 | -27.9 | -56.5 to -13.4 | -41.4 to -20.4 | 9 → 18 |
| 1 | 4,096 | 540.9 | 336.7 | -201.0 | -230.0 to -135.8 | -348.4 to -136.5 | 9 → 1174 |
| 1 | 8,192 | 884.7 | 416.1 | -413.8 | -485.7 to -334.7 | -627.1 to -331.4 | 9 → 1174 |
| 2 | 1,023 | 318.6 | 274.0 | -41.3 | -166.8 to -20.5 | -125.4 to -26.2 | 9 → 18 |
| 2 | 4,096 | 540.5 | 330.2 | -199.6 | -226.6 to -128.1 | -265.8 to -207.6 | 9 → 1174 |
| 2 | 8,192 | 898.1 | 422.7 | -469.8 | -567.4 to -329.9 | -564.8 to -385.3 | 9 → 1174 |

## Memory sweep

Run 1, eight FP16 heads of width 64. The two implementations receive the same inputs. All sizes are in KiB. Excess is peak minus the active level while the output was live.

| Keys | Queries | Fast peak | Fast excess | Explicit peak |
| ---: | ---: | ---: | ---: | ---: |
| 512 | 1 | 1 | 0 | 9.00195 |
| 512 | 8 | 8 | 0 | 72.002 |
| 512 | 9 | 9 | 0 | 89.002 |
| 1,023 | 1 | 1 | 0 | 16.9863 |
| 1,023 | 2 | 2 | 0 | 34.002 |
| 1,023 | 3 | 3 | 0 | 51.002 |
| 1,023 | 4 | 4 | 0 | 68.002 |
| 1,023 | 5 | 5 | 0 | 85.002 |
| 1,023 | 6 | 6 | 0 | 102.002 |
| 1,023 | 7 | 7 | 0 | 119.002 |
| 1,023 | 8 | 8 | 0 | 136.002 |
| 1,023 | 9 | 9 | 0 | 153.002 |
| 1,023 | 10 | 10 | 0 | 170.002 |
| 1,024 | 1 | 69 | 68 | 17.002 |
| 1,024 | 2 | 138 | 136 | 34.002 |
| 1,024 | 3 | 207 | 204 | 51.002 |
| 1,024 | 4 | 276 | 272 | 68.002 |
| 1,024 | 5 | 345 | 340 | 85.002 |
| 1,024 | 6 | 414 | 408 | 102.002 |
| 1,024 | 7 | 483 | 476 | 119.002 |
| 1,024 | 8 | 552 | 544 | 136.002 |
| 1,024 | 9 | 9 | 0 | 153.002 |
| 1,024 | 10 | 10 | 0 | 170.002 |
| 1,025 | 1 | 69 | 68 | 33.002 |
| 1,025 | 2 | 138 | 136 | 50.002 |
| 1,025 | 3 | 207 | 204 | 67.002 |
| 1,025 | 4 | 276 | 272 | 84.002 |
| 1,025 | 5 | 709 | 704 | 101.002 |
| 1,025 | 6 | 838 | 832 | 118.002 |
| 1,025 | 7 | 967 | 960 | 135.002 |
| 1,025 | 8 | 1096 | 1088 | 152.002 |
| 1,025 | 9 | 9 | 0 | 169.002 |
| 1,025 | 10 | 10 | 0 | 186.002 |
| 2,048 | 1 | 69 | 68 | 33.002 |
| 2,048 | 8 | 1096 | 1088 | 264.002 |
| 2,048 | 9 | 9 | 0 | 297.002 |
| 4,096 | 1 | 69 | 68 | 65.002 |
| 4,096 | 2 | 138 | 136 | 130.002 |
| 4,096 | 3 | 207 | 204 | 195.002 |
| 4,096 | 4 | 276 | 272 | 260.002 |
| 4,096 | 5 | 709 | 704 | 325.002 |
| 4,096 | 6 | 838 | 832 | 390.002 |
| 4,096 | 7 | 967 | 960 | 455.002 |
| 4,096 | 8 | 1096 | 1088 | 520.002 |
| 4,096 | 9 | 9 | 0 | 585.002 |
| 4,096 | 10 | 10 | 0 | 650.002 |
| 4,096 | 11 | 11 | 0 | 715.002 |
| 4,096 | 12 | 12 | 0 | 780.002 |
| 4,096 | 13 | 13 | 0 | 845.002 |
| 4,096 | 14 | 14 | 0 | 910.002 |
| 4,096 | 15 | 15 | 0 | 975.002 |
| 4,096 | 16 | 16 | 0 | 1040 |
| 4,096 | 17 | 32 | 0 | 1120 |
| 4,096 | 31 | 32 | 0 | 2016 |
| 4,096 | 32 | 32 | 0 | 2080 |
| 4,096 | 33 | 48 | 0 | 2160 |
| 4,096 | 64 | 64 | 0 | 4160 |
| 4,096 | 128 | 128 | 0 | 8320 |
| 4,096 | 256 | 256 | 0 | 16640 |
| 4,096 | 512 | 512 | 0 | 33280 |
| 4,096 | 1,024 | 1024 | 0 | 66560 |
| 4,096 | 2,048 | 2048 | 0 | 133120 |
| 4,096 | 4,096 | 4096 | 0 | 266240 |
| 8,192 | 1 | 69 | 68 | 129.002 |
| 8,192 | 8 | 1096 | 1088 | 1032 |
| 8,192 | 9 | 9 | 0 | 1161 |
