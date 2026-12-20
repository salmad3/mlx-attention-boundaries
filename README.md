# Attention boundaries in MLX

**Why does a ninth query use less memory and take longer?**

At 4,096 keys, eight queries added **1,096 KiB** to peak MLX active memory. Nine added **9 KiB**. The ninth query also made the call slower in 319 of 320 timed pairs. We repeated the experiment on the same M3 Max and saw the slowdown in 316 of 320 pairs.

<p>
  <picture>
    <source media="(max-width: 560px)" srcset="figures/boundary-mobile.svg">
    <img src="figures/boundary.svg" alt="At 4,096 keys, extra peak memory drops from 1,096 to 9 KiB at the ninth query. Median paired latency rises by 393, 240 and 250 microseconds across three runs.">
  </picture>
</p>

The bars show fast attention with eight FP16 heads of width 64. Each dot summarizes 40 timed pairs in one process. The numbers on the right give the median across processes. The isolated run timed only the calls with eight and nine queries, with new inputs and Python’s cyclic garbage collector disabled.

[Measurements](docs/measurements.md) · [Allocator probes](docs/allocator.md) · [Study design](docs/design.md) · [Reproduce](#reproduce)

## Where the memory went

We kept the eight query rows and prepended one more. Both calls used the same keys and values, which already occupied 8 MiB before measurement began. We measured only the additional active bytes MLX reported during each call.

With eight queries, the output held 8 KiB and the peak rose **1,088 KiB** above that level. After the call, we kept the output live and requested three buffers. The idle pool fell by exactly 1,024, 32 and 32 KiB. With nine queries, the output held 9 KiB and the idle pool was empty.

Those three sizes fit the partial outputs and two statistics arrays in MLX’s two-pass attention code. We [predicted the sizes for ten heads](docs/design.md#follow-up-after-two-full-runs) before testing them. All three matched. The buffer measurements help explain the allocation change. We did not isolate what caused the latency increase.

## Where the pattern starts

With eight queries, the peak rose at both 1,024 and 1,025 keys.

| Keys | 8 queries | 9 queries |
| ---: | ---: | ---: |
| 1,023 | 8 KiB | 9 KiB |
| 1,024 | 552 KiB | 9 KiB |
| 1,025 | 1,096 KiB | 9 KiB |

If your workload crosses this boundary, benchmark both sides with the mask and head layout you use. The [full sweep](docs/measurements.md#memory-sweep) covers 66 shapes. The paired comparisons include a causal mask, grouped queries and an explicit softmax implementation. All calls used synthetic inputs, batch size one and MLX 0.31.1 on one machine.

## Inspect a pair

Open `docs/index.html` locally. Choose **Run 2** to see how much the timings changed. Filter by which query count ran first, then select a dot to see both call times. The arrow keys move between pairs and processes. The inspector works offline.

## Reproduce

From the repository root, use Python 3.11–3.14 to verify both saved runs and compare them. These commands use only the standard library.

```sh
python3 -m attention compare results results/repeat
python3 -m scripts.report --check
```

To record on an Apple silicon Mac with Metal, install the pinned dependencies with uv. Choose a new output directory for each run.

```sh
uv run --frozen python -m attention run rerun
python3 -m attention compare results rerun
```

The [reproduction guide](docs/reproduce.md) covers the separate allocation probes, timing controls, numerical checks and raw record format.
