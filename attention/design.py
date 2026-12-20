"""The measurement plan is shared by the workers and the offline verifier."""

from dataclasses import dataclass
from itertools import product
from random import Random

SEEDS = (17, 29, 61, 89)
WORKERS = tuple(product(SEEDS, (False, True)))
WARMUP, PAIRS, REPEATS = 8, 40, 3
KEYS = (512, 1023, 1024, 1025, 2048, 4096, 8192)
VARIANTS = ("fast", "explicit", "causal", "gqa", "wide", "fp32", "h6", "h12")


@dataclass(frozen=True)
class Case:
    variant: str
    keys: int
    q: int

    @property
    def heads(self):
        return {"h6": 6, "h10": 10, "h12": 12}.get(self.variant, 8)

    @property
    def kv_heads(self):
        return 2 if self.variant == "gqa" else self.heads

    @property
    def width(self):
        return 128 if self.variant == "wide" else 64

    @property
    def precision(self):
        return 4 if self.variant == "fp32" else 2

    @property
    def output_bytes(self):
        return self.q * self.heads * self.width * self.precision

    @property
    def input_bytes(self):
        return self.output_bytes + 2 * self.keys * self.kv_heads * self.width * self.precision

    @property
    def rows(self):
        return list(range(self.q)) if self.q <= 16 else [0, self.q // 2, self.q - 1]


# In timing cases q is the smaller count. The second member is always q + 1.
PAIRED = (
    *(Case("fast", k, 8) for k in KEYS),
    Case("fast", 4096, 7),
    Case("fast", 4096, 9),
    *(Case(v, 4096, 8) for v in VARIANTS[1:]),
)


def query_counts(keys):
    if keys == 4096:
        return (*range(1, 18), 31, 32, 33, 64, 128, 256, 512, 1024, 2048, 4096)
    if 1023 <= keys <= 1025:
        return range(1, 11)
    return (1, 8, 9)


SURVEY = tuple(
    Case(v, k, q) for k in KEYS for q in query_counts(k) for v in ("fast", "explicit")
) + tuple(Case(v, 4096, q) for v in VARIANTS[2:] for q in (8, 9))

# Sizes in KiB. The two negative controls make the same requests.
DRAINS = {
    Case("fast", 1023, 8): (512, 16, 16),
    Case("fast", 1024, 8): (512, 16, 16),
    Case("fast", 4096, 8): (1024, 32, 32),
    Case("fast", 4096, 9): (1024, 32, 32),
    Case("h6", 4096, 8): (768, 32, 32),
    Case("h12", 4096, 8): (1536, 48, 48),
}
PRIMERS = (0, 15, 16)


def order(cases, seed, reverse):
    items = list(cases)
    Random(seed).shuffle(items)
    return items[::-1] if reverse else items
