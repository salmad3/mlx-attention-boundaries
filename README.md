# Attention boundaries in MLX

On the M3 Max we tested, MLX fast attention took longer to process nine queries than eight, even though its additional peak memory fell from **1,096 KiB to 9 KiB**.

We kept the same 4,096 keys and values on the GPU and added a query at the front. That left the original queries intact, so we could check their answers as well as time the call.

<p>
  <picture>
    <source media="(max-width: 560px)" srcset="figures/boundary-mobile.svg">
    <img src="figures/boundary.svg" alt="Extra peak memory falls at the ninth query. Every process recorded a positive median latency difference, including when we timed this comparison in isolation.">
  </picture>
</p>

The size of the slowdown varied between runs. It persisted when we reversed the order of the calls and when we [timed them in isolation](docs/measurements.md#time-added-by-the-ninth-query). The timer includes the Python call and the wait for the GPU. We measured memory separately, clearing idle buffers before each call.

## What changed at nine queries?

The keys and values already occupied 8 MiB before either call began. The chart shows how much more memory MLX counted as active while computing the result.

With eight queries, most of that memory was available for reuse as soon as the call finished. We kept the output alive and asked MLX for buffers sized to hold the partial results that its two-pass attention code would produce. The requests emptied the idle pool exactly. With nine queries, the pool was already empty.

The same calculation [predicted the buffer sizes](docs/allocator.md) when we changed the number of heads. That gives us a plausible explanation for the memory drop. The measurements leave open which part of the call took longer.

## Does the key length matter?

With a shorter sequence, adding a query can increase the peak instead. The change is easy to miss if you benchmark only powers of two.

| Keys | 8 queries | 9 queries |
| ---: | ---: | ---: |
| 1,023 | 8 KiB | 9 KiB |
| 1,024 | 552 KiB | 9 KiB |
| 1,025 | 1,096 KiB | 9 KiB |

These measurements come from synthetic, unmasked FP16 inputs with a batch size of one and eight heads of width 64 on MLX 0.31.1. The [other comparisons](docs/measurements.md#neighboring-shapes-and-variants) show what changed with a causal mask, grouped queries and an explicit softmax implementation.

## Explore the measurements

Open `docs/index.html` in a local copy of the repository. Select a dot to see the two call times behind it. Switch runs or filter by which call went first. The arrow keys move between pairs and processes.

To compare the saved runs from a terminal, use Python 3.11–3.14 from the repository root. Only the standard library is required.

```sh
python3 -m attention compare results results/repeat
```

## Compare your Mac

On an Apple silicon Mac with Metal, use uv to record a run and open `rerun/view/index.html` to compare it with the reference. Choose a fresh directory for each run.

```sh
uv run --frozen python -m attention run rerun
python3 -m attention compare results rerun --inspect rerun/view
```

[Study design](docs/design.md) · [Reproduction guide](docs/reproduce.md) · [Raw measurements](results/)
