# Reproducing the measurements

The recorded device was an Apple M3 Max running macOS 27.3 with Python 3.14.4, MLX 0.31.1 and NumPy 2.4.3. We used the Metal GPU and a single host process at a time. Run the commands from the repository root. No model weights or datasets are required.

## Inspect saved runs

```sh
python3 -m attention verify results
python3 -m attention compare results results/repeat
python3 -m scripts.report --check
```

The first two commands verify worker file hashes, worker identities, environments, shape order, pairing, timing signs, sample counts, numerical error limits and memory accounting. The third regenerates the charts, tables and inspector data in memory and checks them against the files on disk. Run the tests below for the recorded device’s specific outcomes, including every step of the buffer probes.

```sh
uv run --frozen python -m unittest discover -s tests
```

Linux can replay both archives and run the CPU tests. Only the measurement commands need Metal. The lockfile pins dependencies for Python 3.11–3.14. Running the tests on a CPU cannot establish that an MLX build reproduces the original timings.

## Record a comparison

Close competing GPU workloads if practical. Leave the machine on the same power source across runs. Record both runs even when their timing distributions differ.

```sh
uv run --frozen python -m attention run rerun/first
uv run --frozen python -m attention run rerun/second
python3 -m attention compare rerun/first rerun/second
python3 -m attention compare results rerun/first --inspect rerun/view
```

Open `rerun/view/index.html` to compare your machine with the reference. Run 1 corresponds to the first directory on the command line and Run 2 to the second. The files are self-contained and work without a server.

Each destination must be new. The recorder starts eight processes serially. It stores completed worker files in a staging directory until validation succeeds. If a worker or a check fails, the recorder stops and prints the path to the incomplete run. The verifier checks the experimental protocol without requiring a different device to reproduce this Mac’s peaks.

The two full runs used four seeds with a shuffled case order and its reverse per seed. A process prepares the smaller query tensor from the final rows of the larger tensor. Keys and values stay resident across calls. The first query count alternates by pair and flips in the second process for the same seed. Timing starts immediately before the Python call and ends after evaluation and GPU synchronization. The allocator cache stays enabled. The timer excludes input creation, output release and validation. These times include host overhead. Machine load, clock speeds and thermal state can vary. The original full runs lack power and thermal records. New runs include timestamps and the power source and mode at the start and end of each timing pass.

We measured memory after timing, in a separate pass. Each case gets one warm-up, then three readings with idle buffers cleared and peak counters reset before each call. We release the output after recording the peak and active levels. Cached free buffers, host arrays and allocations outside MLX’s active counter fall outside this measure.

## Check numerical agreement

The [CPU implementation](../attention/inputs.py) uses the same rounded inputs and evaluates stable softmax in FP64. It checks all heads and all rows through 16 queries. At larger sizes, it checks the first, middle and final rows. We check finiteness across the full output. A separate comparison uses every shared row of each adjacent pair.

The default is unmasked FP16 with batch size one, eight heads and width 64. The explicit variant multiplies the queries by the transposed keys, scales the scores, applies precise softmax and multiplies by the values. The other variants change one property of fast attention at 4,096 keys.

| Variant | Change |
| --- | --- |
| causal | Last query aligns with the last key |
| gqa | Two key and value heads serve eight query heads |
| wide | Head width 128 |
| fp32 | FP32 inputs |
| h6, h12 | Six or twelve heads |

The CPU checks and shared-row comparisons use absolute maximum error and relative L2 error. We flag either measure above 0.003 for FP16 or 0.00002 for FP32. We chose these limits after preflight to catch large errors on standard normal inputs. Across the two sweeps the largest sampled absolute errors were below 0.000121 for default fast attention and 0.000259 for explicit attention. The eight shared rows at 4,096 keys differed by at most 0.00006104 on the default fast path. Equal mathematical inputs can produce different rounded outputs.

## Check the timing and memory trade-off

```sh
mkdir -p rerun
uv run --frozen python -m attention controls rerun/controls
python3 -m attention verify-controls rerun/controls
uv run --frozen python scripts/capture.py > rerun/capture.json
```

The [isolated run](../results/follow-up.jsonl) starts eight fresh processes with four new seeds. Each measures only the primary pair before testing the allocator. We disabled Python cyclic garbage collection during that comparison. The machine reported AC power and power mode 2 at every check. The design changed several conditions together, so the timing difference between runs cannot be attributed to garbage collection.

The [split experiment](../attention/split.py) starts fresh processes after the isolated comparison. The two implementations receive the same nine unmasked queries and the same keys and values. One calls fast attention once. The other slices the queries at row eight, calls fast attention on each slice and concatenates the outputs in order. Both evaluate the final tensor and synchronize once inside the timed interval. We check all rows against FP64 and compare the two outputs directly. At 4,096 keys the largest absolute difference between the implementations was below 0.000062.

The split records store the name of the method run first, followed by the whole and split durations in nanoseconds. Each process alternates method order. The [measurements](measurements.md#splitting-the-same-nine-queries) show the results for each order. For a fresh run, use the same commands with a new directory.

The optional capture script starts a separate Metal process per shape. It writes a temporary trace, retains selected names and file lengths, and deletes the trace. Metal’s capture layout can change. A failed extraction does not invalidate the separate allocator measurements.

## Read a raw worker file

Each JSON Lines file begins with the seed, order flag, environment and sample counts. The remaining records have a variant, key count, query count and section. One nanosecond is the timer unit. Memory counters are bytes unless a request is explicitly in KiB.

| Section | Record |
| --- | --- |
| timing | Each pair stores the query count run first, then elapsed nanoseconds for the smaller and larger shapes in that fixed order. The suffix field compares their overlapping rows. |
| memory | Each sample stores idle bytes before the call, active baseline, peak, active with output, idle with output and active after release. The rows field lists zero-based CPU reference positions. |
| drains | After the memory sample, each step records the request in KiB, remaining idle bytes and active bytes. Earlier requests remain live. |
| primers | The primer field gives the size in KiB of a single buffer released into the cleared pool. Zero leaves the pool empty. |

The follow-up uses one line per process, including timing, independent allocations and probes. Each worker manifest covers its own full run. The separate `controls.json` file covers the isolated comparison, both split runs and the reference capture when present. The tests check the reported capture names and allocation sequences.
