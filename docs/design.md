# Testing the ninth query

An earlier sweep of 39 shapes on an M3 Max found a drop in peak MLX active memory between eight and nine queries. The timed pairs in that sweep compared two implementations at the same shape. The two query counts could run many shapes apart. We use new inputs and pair the query counts directly here.

## What we already saw

With 4,096 keys, a cleared allocator and eight FP16 heads of width 64, fast attention added 1,096 KiB at eight queries and 9 KiB at nine. At 512 keys the peaks were 8 and 9 KiB. A follow-up pilot at eight queries found steps at 1,024 and 1,025 keys. We also inspected pilot allocations for a causal mask, grouped heads, FP32 and wider heads. The first Metal captures suggested different paths for eight and nine queries.

These observations informed the design. The reference run will use four new seeds. All processes run on one machine.

## Primary comparison

At 4,096 keys, does the ninth query reduce additional peak active bytes while taking longer? Keep keys and values fixed. Prepend one query so the original eight are identical. Time the two calls consecutively, alternate their order, and report the median of the signed within-pair differences for each process. Positive means the larger shape took longer. Report both orders separately as a check.

Run two processes per seed in opposite case orders. Use eight warm-up pairs and 40 recorded pairs per comparison. Time the Python call through synchronized evaluation on the Metal GPU. Keep the allocator cache enabled. Measure memory separately, clearing idle buffers before each reading. Subtract active bytes with inputs resident. Record both the peak and the final level with output live. Check that release restores the baseline.

Compare the neighboring steps from seven to eight and nine to ten, and vary the key count around 1,024. Repeat the main comparison with explicit attention and with one change at a time on the fast path. Check the common rows and compare both shapes with a stable CPU reference. Treat effects outside the primary comparison as exploratory.

## Predictions for the allocator

The two-pass kernel in MLX 0.31.1 stores a partial output and two FP32 statistics per query head, row and block. At 4,096 keys and eight queries, 128 blocks fit the pilot result. That count is inferred. For eight heads the predicted sizes are 1,024, 32 and 32 KiB.

1. Hold the output live and request those three sizes in succession. If the buffers are reusable, idle bytes should fall from 1,088 KiB through 64 and 32 to zero. At nine queries the cache should start empty. Repeat at 1,024 keys with 64 inferred blocks and at 1,023 keys as a negative control.
2. Keep 128 blocks and change only the number of heads. At twelve heads we predict 1,536 + 48 + 48 = 1,632 KiB above the final live level. At six heads the logical sizes are 768 + 24 + 24 KiB. If the two smaller allocations round up to 32 KiB each, the excess will be 832 KiB. Test both sizes before adjusting any model.
3. Prime the empty cache with a single 15 or 16 KiB allocation. The reuse rule in MLX rejects a buffer at least twice the requested size. For eight queries we expect the live increase to be 15 or 8 KiB respectively. For nine we expect 15 or 16 KiB. This tests whether reuse alone can change the apparent size of the output.

A size match alone cannot establish kernel dispatch. Keep Metal captures separate from the benchmark. No claim about full-model throughput, total device memory or the benefit of padding follows from these calls.

## Follow-up after two full runs

The two full runs at commit `70551cb` gave median paired increases of 393 and 240 µs. Both returned the predicted excesses at six and twelve heads. We checked those allocation sizes in a preflight after writing the original plan. Repeating a deterministic measurement with different values offers little additional evidence about its cause.

We will now test a previously unmeasured **ten-head** case at 4,096 keys. With 128 blocks, eight rows and 64 FP16 values, the predicted partials occupy 1,280 KiB. Each statistics array has 40 KiB of logical data. With rounding to 16 KiB pages, we expect two 48 KiB allocations. The predicted peak above the final live level is **1,376 KiB**. The output adds 10 KiB. We will request 1,280, 40 and 40 KiB with the output held live. We predict an idle sequence of **1,376 → 96 → 48 → 0 KiB**. Nine queries should start with zero idle bytes.

For the six-head case, request the logical sizes 768, 24 and 24 KiB and check for drops of 768, 32 and 32 KiB. At 1,025 keys and eight heads, request 1,024, 32 and 32 KiB and check for the same drops as at 4,096 keys. Independently measure fresh allocations of 24, 32, 40 and 48 KiB. Count a match only if every step agrees in bytes.

For a timing check, repeat the primary comparison in isolation with four different seeds and two starting orders each. Use the same warm-up and pair counts. Disable cyclic garbage collection around the comparison and record the power source, power mode and times. Report whether the median increase remains positive in every process, separately for each order and each half. We set this descriptive check after the first two runs. All recorded comparisons will remain in the results.

## Should a caller split the queries?

The earlier comparison changes how much work the caller asks for. To keep the task fixed, we will give each implementation the same nine queries. One call processes the whole tensor. The other slices it into the first eight rows and the final row, evaluates fast attention on each against the same full keys and values, and concatenates the outputs in their original order.

Use unmasked attention at 1,023, 4,096 and 8,192 keys. Include slicing and concatenation in the timed graph and synchronize once per arm. Compare every output element with the FP64 reference. Measure the peak for each arm separately. Report the signed time difference as split minus whole, including the range of process medians in each order. Repeat the study with the same inputs. A useful split would save time consistently enough to justify any increase in peak memory.
