"""Two views of the primary comparison. All positions use the recorded values."""

from statistics import median

from attention.analysis import medians
from attention.design import Case

THEME = """
svg { --ink:#1f2328; --mute:#576572; --grid:#d4dce2; --accent:#006a87; --bar:#84959e }
@media(prefers-color-scheme:dark) {
 svg { --ink:#edf2f6; --mute:#aab7c2; --grid:#303b45; --accent:#6dcdec; --bar:#8196a3 }
}
text { font: 14px -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
 font-variant-numeric:tabular-nums; fill:var(--mute) }
.heading {font-size:19px; font-weight:600; letter-spacing:-.42px; fill:var(--ink)}
.value {fill:var(--ink); font-weight:600; font-size:15px}
.highlight {fill:var(--accent); font-weight:600; font-size:15px}
.rule {stroke:var(--grid); stroke-width:1}
.bar {fill:var(--bar)}
.mark {fill:var(--accent)}
.spread {stroke:var(--accent); stroke-width:1; opacity:.45}
@media(prefers-reduced-motion:no-preference) {
 .sample {animation:enter .38s ease-out backwards; animation-delay:var(--t)}
 @keyframes enter {from{opacity:0;transform:translateY(4px)} to{opacity:1;transform:translateY(0)}}
}
"""


def text(x, y, s, cls="", anchor="start"):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="{cls}">{s}</text>'


def line(x, y, end, bottom, cls="rule"):
    return f'<line x1="{x}" x2="{end}" y1="{y}" y2="{bottom}" class="{cls}"/>'


def memory(samples):
    yield text(0, 20, "Additional peak memory", "heading")
    yield text(0, 43, "KiB above resident inputs")
    labels = {}
    floor = 207
    for tick in (0, 512, 1024):
        y = floor - tick / 8
        yield line(42, y, 354, y)
        yield text(36, y + 5, f"{tick:,}", anchor="end")
    for q in range(1, 17):
        c = Case("fast", 4096, q)
        values = {(sample[2] - sample[1]) / 1024 for sample in samples[c]}
        if len(values) != 1:
            raise ValueError("The reference chart requires constant memory per shape")
        labels[q] = values.pop()
        height = labels[q] / 8
        x = 52 + (q - 1) * 19.5
        mark = "mark" if q in (8, 9) else "bar"
        yield (
            f'<rect class="sample {mark}" style="--t:{q * 32}ms" x="{x - 6}" '
            f'y="{floor - height}" width="12" height="{height}"/>'
        )
        if q in (1, 4, 8, 9, 12, 16):
            yield text(x, 230, q, "highlight" if q in (8, 9) else "", "middle")
    yield text(188.5, floor - labels[8] / 8 - 6, f"{labels[8]:,g}", "highlight", "middle")
    yield text(208, floor - labels[9] / 8 - 15, f"{labels[9]:,g}", "highlight", "middle")
    yield text(197, 254, "Queries", anchor="middle")


def timing(groups):
    yield text(0, 20, "Time added by the ninth query", "heading")
    yield text(0, 43, "Each dot is one process median")
    left, right = 74, 300

    def x(value):
        if not 0 <= value <= 650:
            raise ValueError("Process median lies outside the reference axis")
        return round(left + (right - left) * value / 650, 2)

    for tick in (0, 200, 400, 600):
        yield line(x(tick), 63, x(tick), 207)
        yield text(x(tick), 230, tick, anchor="middle")
    for i, (label, group) in enumerate(zip(("Run 1", "Run 2", "Isolated"), groups, strict=True)):
        y = 87 + 48 * i
        values = sorted(medians(group))
        yield text(0, y + 5, label)
        yield text(354, y + 5, f"+{median(values):.0f}", "value", "end")
        yield line(left, y, right, y)
        yield line(x(values[0]), y, x(values[-1]), y, "spread")
        # Stack nearby observations into separate lanes without shifting their values.
        last = [-100.0] * 8
        lanes = [0, -7, 7, -14, 14, -21, 21, -28]
        points = []
        for j, v in enumerate(values):
            lane = next(n for n, prev in enumerate(last) if x(v) - prev >= 7)
            last[lane] = x(v)
            points.append((x(v), lanes[lane]))
        offset = (min(p[1] for p in points) + max(p[1] for p in points)) / 2
        for j, (px, dy) in enumerate(points):
            yield (
                f'<circle class="sample mark" style="--t:{610 + i * 140 + j * 26}ms" '
                f'cx="{px}" cy="{y + dy - offset}" r="3.1"/>'
            )
    yield text(187, 254, "Paired difference (µs)", anchor="middle")


def render(samples, groups, mobile):
    width, height = (360, 552) if mobile else (764, 268)
    position = "0 286" if mobile else "404 0"
    return "\n".join(
        [
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">'
            ),
            '<title id="title">Fast attention at 4,096 keys</title>',
            '<desc id="desc">The peak falls at nine queries. Every process median for nine minus eight queries is positive.</desc>',
            "<style>",
            THEME.strip(),
            "</style>",
            '<g transform="translate(3 0)">',
            *memory(samples),
            f'<g transform="translate({position})">',
            *timing(groups),
            "</g></g>",
            "</svg>",
            "",
        ]
    )
