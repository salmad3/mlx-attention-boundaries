# Attention boundaries in MLX

On our M3 Max, MLX fast attention took longer to process nine queries than eight, even as the additional peak memory fell from **1,096 KiB to 9 KiB**.

Both calls used the same 4,096 keys and values. We timed them with the allocator cache enabled, then cleared idle buffers before each memory reading.

<p>
  <picture>
    <source media="(max-width: 560px)" srcset="figures/boundary-mobile.svg">
    <img src="figures/boundary.svg" alt="Extra peak memory falls at the ninth query. Every process recorded a positive median latency difference, including when we timed this comparison in isolation.">
  </picture>
</p>

Each dot shows the median time the ninth query added in one process. The slowdown varied between runs but persisted when we reversed the call order and when we [timed the comparison in isolation](docs/measurements.md#time-added-by-the-ninth-query).

## Is it worth splitting the work?

We tried processing the last row separately and joining it to the output for the first eight. At 4,096 keys, [splitting the block](docs/measurements.md#splitting-the-same-nine-queries) saved about **0.2 ms** in both runs, including the time to slice the input and reassemble the result. The split required about **1.1 MiB** more peak memory.

The split works here because every query can attend to every key. A causal mask would need to preserve each row’s original position. We measured the attention call alone, so the results tell us little about how much time a model would save during decoding.

## Where the memory went

The keys and values alone occupied 8 MiB before either call began. We subtracted the memory already in use so the chart shows only what each call added.

With eight queries, most of the extra memory was available for reuse as soon as the call finished. We kept the output alive and requested [buffers sized for MLX’s two-pass attention code](docs/allocator.md). Those requests emptied the idle pool exactly. With nine queries, the pool was already empty.

The slowdown also appeared at 1,023 keys, where the peak barely changed. The buffer sizes help explain the drop in memory, but the cause of the slowdown remains open.

| Keys | 8 queries | 9 queries |
| ---: | ---: | ---: |
| 1,023 | 8 KiB | 9 KiB |
| 1,024 | 552 KiB | 9 KiB |
| 1,025 | 1,096 KiB | 9 KiB |

We used MLX 0.31.1 with synthetic FP16 inputs, a batch size of one and eight heads of width 64. The [other comparisons](docs/measurements.md#neighboring-shapes-and-variants) cover causal masking, grouped queries and an explicit softmax implementation.

## Explore the measurements

Open `docs/index.html` locally to inspect either full run. Select a dot to see the paired call times or filter by which call went first. Use the arrow keys to move between pairs and processes.

You can also compare the saved runs from the repository root with Python 3.11–3.14 and its standard library.

```sh
python3 -m attention compare results results/repeat
python3 -m attention verify-controls results
```

## Run the benchmark on your Mac

On an Apple silicon Mac with Metal, use uv to record a run and open `rerun/view/index.html` to compare it with the reference. Choose a fresh directory for each run.

```sh
uv run --frozen python -m attention run rerun
python3 -m attention compare results rerun --inspect rerun/view
```

[Study design](docs/design.md) · [Reproduction guide](docs/reproduce.md) · [Raw measurements](results/) · [MIT license](LICENSE)
