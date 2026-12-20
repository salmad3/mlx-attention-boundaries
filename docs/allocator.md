# Accounting for 1,088 KiB

The eight-query output occupies 8 KiB. When the call finished, MLX reported another 1,088 KiB idle. We wanted to know whether we could predict how much of that pool three independent requests would consume.

## A candidate layout

In MLX 0.31.1, the first pass of [vector attention](https://github.com/ml-explore/mlx/blob/v0.31.1/mlx/backend/metal/kernels/sdpa_vector.h#L180-L325) writes a partial output, a sum and a maximum for each query head, query row and block. At width 64, the partial takes 128 bytes in FP16 and the two statistics take four bytes each in FP32.

The observed excess of 1,114,112 bytes fits 128 blocks. Dividing that excess by eight heads, eight rows and 136 bytes per block gives 128. We inferred the count from the original measurement. For eight queries at 1,024 keys, the same calculation gives 64 blocks.

The query count matters too. At 4,096 keys, four queries left 272 KiB above the live output, consistent with 64 blocks. At five queries the excess rose to 704 KiB. With 128 blocks, the partials would take 640 KiB and each 20 KiB statistics array would occupy 32 KiB after rounding. This calculation fits the [observed step](measurements.md#memory-sweep). We did not observe the block selection rule directly.

As a consistency check, we [assumed the same 128 blocks](design.md#follow-up-after-two-full-runs) for ten heads, between the six and twelve we had already tested. Commit `72ccf89` records the prediction before the measurements in `b51c6f5`. This gives 10 × 8 × 128 = 10,240 entries. The partials occupy 1,280 KiB and each statistics array holds 40 KiB of data. We expected each 40 KiB request to occupy 48 KiB. In separate checks on this Mac, fresh 24, 32, 40 and 48 KiB requests occupied 32, 32, 48 and 48 KiB respectively.

## What the idle pool returned

We cleared the cache, evaluated one attention call and kept its output live. We requested three byte arrays and held all three until the last reading. The table gives the idle pool in KiB before the first request and after each successive request. Every process produced the same sequence for its case.

| Heads | Keys | Queries | Requests in KiB | Idle pool in KiB |
| ---: | ---: | ---: | --- | --- |
| 8 | 1,023 | 8 | 512, 16, 16 | 0 → 0 → 0 → 0 |
| 8 | 1,024 | 8 | 512, 16, 16 | 544 → 32 → 16 → 0 |
| 8 | 1,025 | 8 | 1,024, 32, 32 | 1,088 → 64 → 32 → 0 |
| 8 | 4,096 | 8 | 1,024, 32, 32 | 1,088 → 64 → 32 → 0 |
| 8 | 4,096 | 9 | 1,024, 32, 32 | 0 → 0 → 0 → 0 |
| 6 | 4,096 | 8 | 768, 24, 24 | 832 → 64 → 32 → 0 |
| 10 | 4,096 | 8 | 1,280, 40, 40 | 1,376 → 96 → 48 → 0 |
| 10 | 4,096 | 9 | 1,280, 40, 40 | 0 → 0 → 0 → 0 |
| 12 | 4,096 | 8 | 1,536, 48, 48 | 1,632 → 96 → 48 → 0 |

The [follow-up](../results/follow-up.jsonl) contains the ten-head case, the 1,025-key case and the six-head requests for 24 KiB. Both full runs used 32 KiB requests for that last case. For each step, the recorded active increase also matched the predicted allocation. The probes identify reusable sizes. They cannot tell us what the buffers contained.

## Why a 9 KiB output sometimes occupies 16 KiB

MLX’s [reuse rule](https://github.com/ml-explore/mlx/blob/v0.31.1/mlx/backend/common/buffer_cache.h#L24-L39) looks for the smallest idle buffer large enough for a request. At these sizes it rejects a buffer at least twice the size of the request.

Starting with an empty pool, the live increases were 8 and 9 KiB. We then put a single buffer into the pool before calling attention. With a 15 KiB buffer, the live increase was 15 KiB for either output. With a 16 KiB buffer, it was 8 KiB for eight queries and 16 KiB for nine. The eight-query request hit the rejection threshold exactly. Peak minus the live level remained 1,088 KiB at eight queries and zero at nine under all three starting conditions.

## What the captures show

We recorded [four separate Metal captures](../results/capture.json). The eight-query records at 1,024 and 4,096 keys contained the name `sdpa_vector_2pass_2_float16_t_64` and the fields `partials`, `sums`, `maxs` and `blocks`. At nine queries and 4,096 keys we found `NQ_aligned`, `NK_aligned`, `qL_rem` and `kL_rem`, which also appear in [Steel attention parameters](https://github.com/ml-explore/mlx/blob/v0.31.1/mlx/backend/metal/kernels/steel/attn/params.h#L26-L30).

The 1,023-key capture yielded only generic input names from the list we checked. An absent name is inconclusive. We inspected the capture record for literal names without decoding a dispatch trace. File lengths can omit small allocations or count linked files twice. We used MLX counters for every byte estimate.
