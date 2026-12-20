"use strict";

const byId = id => document.getElementById(id);
const comparison = byId("comparison");
const order = byId("order");
const chart = byId("chart");
const variants = {
  fast: "Fast attention", explicit: "Explicit attention", causal: "Causal mask",
  gqa: "Grouped queries", wide: "Width 128", fp32: "FP32", h6: "6 heads", h12: "12 heads"
};
const number = value => value.toLocaleString("en-US");
const micros = ns => (ns / 1000).toFixed(3);
const signed = (value, digits = 0) =>
  (value < 0 ? "−" : value > 0 ? "+" : "") + Math.abs(value).toFixed(digits);

function svg(parent, tag, attrs, text) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  if (text !== undefined) el.textContent = text;
  parent.append(el);
  return el;
}

function condition(variant) {
  const heads = { h6: 6, h12: 12 }[variant] || 8;
  const layout = variant === "gqa" ? "8 query heads and 2 key/value heads" : heads + " heads";
  const method = variant === "explicit" ? "Explicit attention" : "Fast attention";
  const precision = variant === "fp32" ? "FP32" : "FP16";
  const width = variant === "wide" ? 128 : 64;
  const mask = variant === "causal" ? "a causal mask" : "no mask";
  return `${method} uses ${layout} of width ${width}, ${precision} inputs and ${mask}.`;
}

function memory(c) {
  const levels = byId("levels");
  levels.replaceChildren();
  const max = Math.max(...c.peak.flat());
  const varied = [...c.live, ...c.excess, ...c.peak].some(([lo, hi]) => lo !== hi);
  byId("ranges").hidden = !varied;

  for (const i of [0, 1]) {
    const row = levels.insertRow();
    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = c.q + i;
    row.append(th);
    const bar = row.insertCell();
    bar.className = "bar";
    bar.setAttribute("aria-hidden", "true");
    // A range in one column need not come from the same call as a range in another.
    if (!varied) {
      const plot = svg(bar, "svg", {});
      const width = bytes => (100 * bytes / max) + "%";
      svg(plot, "rect", {width: width(c.peak[i][0]), height: "100%", fill: "var(--accent)"});
      svg(plot, "rect", {width: width(c.live[i][0]), height: "100%"});
    }
    for (const range of [c.live[i], c.excess[i], c.peak[i]]) {
      const cell = row.insertCell();
      const values = [...new Set(range)];
      cell.textContent = values.map(bytes => number(bytes / 1024)).join("–");
      cell.title = values.map(number).join("–") + " bytes";
    }
  }
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = sorted.length >> 1;
  return (sorted[middle] + sorted[sorted.length - 1 - middle]) / 2;
}

// Keep the zero line visible and every observation on the same linear scale.
function scale(values, left, right) {
  const low = Math.min(0, ...values);
  const high = Math.max(0, ...values) || (low ? 0 : 1);
  const count = right - left < 140 ? 2 : Math.max(3, Math.floor((right - left) / 76));
  const target = (high - low) / count;
  const base = 10 ** Math.floor(Math.log10(target));
  const step = base * [1, 2, 5, 10].find(m => m * base >= target);
  const start = Math.ceil(low / step);
  const end = Math.floor(high / step);
  return {
    x: value => left + (value - low) * (right - left) / (high - low),
    ticks: Array.from({length: end - start + 1}, (_, i) => (start + i) * step),
    digits: Math.max(0, -Math.floor(Math.log10(step)))
  };
}

let study, current, pairs, rows, selected;
const topMargin = 22;
const pitch = 30;

function draw() {
  const width = chart.clientWidth;
  const height = topMargin + pitch * rows.length;
  const left = width < 480 ? 51 : 64;
  const right = width - (width < 480 ? 69 : 90);
  const axis = scale(pairs.map(p => p.delta), left, right);
  chart.setAttribute("height", height);
  chart.replaceChildren();

  function label(x, y, text, anchor = "start") {
    return svg(chart, "text", {x, y, "text-anchor": anchor}, text);
  }
  label(0, 12, "Seed");
  label(width, 12, "Median", "end");
  for (const tick of axis.ticks) {
    const x = axis.x(tick);
    label(x, 12, signed(tick, axis.digits), "middle");
    svg(chart, "line", {x1: x, x2: x, y1: topMargin, y2: height, class: tick ? "grid" : "grid zero"});
  }

  rows.forEach((row, i) => {
    const y = topMargin + pitch * (i + .5);
    const x = axis.x(row.median);
    row.label = label(0, y + 4, row.name);
    label(width, y + 4, signed(row.median, 1), "end");
    svg(chart, "line", {x1: left, x2: right, y1: y, y2: y, class: "grid"});
    row.points.forEach((p, j) => {
      p.x = axis.x(p.delta);
      // A small vertical offset separates nearly coincident timings.
      p.y = y + ((j * 5) % 13) - 6;
      svg(chart, "circle", {cx: p.x, cy: p.y, r: 2.4, class: "dot"});
    });
    svg(chart, "line", {x1: x, x2: x, y1: y - 10, y2: y + 10, class: "median"});
  });
  svg(chart, "circle", {id: "picked", r: 4.8});
  inspect(selected);
}

function inspect(index) {
  selected = Math.max(0, Math.min(index, pairs.length - 1));
  const p = pairs[selected];
  const {q} = current;
  rows.forEach(row => row.label.classList.toggle("active", row.name === p.name));
  byId("picked").setAttribute("cx", p.x);
  byId("picked").setAttribute("cy", p.y);
  const identity = "Seed " + p.name + " · Pair " + p.number;
  byId("identity").textContent = identity;
  byId("first").textContent = p.first + " queries first";
  byId("left").textContent = micros(p.small);
  byId("right").textContent = micros(p.large);
  byId("delta").textContent = signed(p.delta, 3);
  chart.setAttribute("aria-valuenow", selected + 1);
  chart.setAttribute("aria-valuetext", [
    identity, byId("first").textContent, q + " queries " + micros(p.small) + " microseconds",
    (q + 1) + " queries " + micros(p.large) + " microseconds",
    "difference " + signed(p.delta, 3) + " microseconds"
  ].join(", "));
  byId("prev-pair").disabled = !selected;
  byId("next-pair").disabled = selected === pairs.length - 1;
}

function timing() {
  const {q, workers} = current;
  rows = workers.map(worker => {
    const name = worker.seed + (worker.reverse ? " B" : " A");
    const points = worker.pairs.map(([first, small, large], i) => ({
      name, first, small, large, number: i + 1, delta: (large - small) / 1000
    })).filter(p => !order.value || p.first === Number(order.value));
    return {name, points, median: median(points.map(p => p.delta))};
  });
  pairs = rows.flatMap(row => row.points);
  chart.setAttribute("aria-valuemax", pairs.length);
  byId("filter-value").textContent = order.selectedOptions[0].text;
  byId("difference").textContent = `Each dot shows the time for ${q + 1} queries minus the time for ${q}. `
    + `The difference was positive in ${pairs.filter(p => p.delta > 0).length} of ${pairs.length} pairs.`;
  selected = 0;
  draw();
}

function choose(index) {
  comparison.selectedIndex = index;
  current = study.cases[index];
  const {q, keys, variant} = current;
  byId("shape").textContent = `${number(keys)} keys · ${q} → ${q + 1} queries`;
  byId("condition").textContent = condition(variant);
  byId("prev-case").disabled = !index;
  byId("next-case").disabled = index === comparison.options.length - 1;
  byId("left-label").textContent = q + " queries";
  byId("right-label").textContent = (q + 1) + " queries";
  const filter = order.selectedIndex;
  order.replaceChildren(new Option("Both orders", ""),
    new Option(q + " first", q), new Option((q + 1) + " first", q + 1));
  order.selectedIndex = Math.max(0, filter);
  memory(current);
  timing();
}

function start(studies) {
  study = studies[0];
  byId("run").onchange = event => {
    study = studies[event.target.selectedIndex];
    byId("run-label").textContent = event.target.value;
    choose(comparison.selectedIndex);
  };
  byId("inspector").hidden = false;
  byId("machine").textContent = study.device + " · MLX " + study.mlx;
  for (const {q, keys, variant} of study.cases) {
    comparison.add(new Option(`${number(keys)} keys · ${q} → ${q + 1} queries · ${variants[variant]}`));
  }
  comparison.onchange = () => choose(comparison.selectedIndex);
  order.onchange = timing;
  byId("prev-case").onclick = () => choose(comparison.selectedIndex - 1);
  byId("next-case").onclick = () => choose(comparison.selectedIndex + 1);
  byId("prev-pair").onclick = () => inspect(selected - 1);
  byId("next-pair").onclick = () => inspect(selected + 1);
  chart.onkeydown = e => {
    const next = {
      ArrowLeft: selected - 1, ArrowRight: selected + 1,
      ArrowUp: selected - rows[0].points.length, ArrowDown: selected + rows[0].points.length,
      Home: 0, End: pairs.length - 1
    };
    if (Object.hasOwn(next, e.key)) {
      e.preventDefault();
      inspect(next[e.key]);
    }
  };
  chart.onclick = e => {
    const rect = chart.getBoundingClientRect();
    const row = Math.floor((e.clientY - rect.top - topMargin) / pitch);
    if (!rows[row]) return;
    const distance = p => Math.hypot(p.x - e.clientX + rect.left, p.y - e.clientY + rect.top);
    const nearest = rows[row].points.reduce((a, b) => distance(a) < distance(b) ? a : b);
    inspect(pairs.indexOf(nearest));
    chart.focus({preventScroll: true});
  };
  const primary = study.cases.findIndex(c => c.variant === "fast" && c.keys === 4096 && c.q === 8);
  choose(Math.max(0, primary));
  new ResizeObserver(draw).observe(chart);
}

if (window.studies?.[0]?.cases?.length) start(window.studies);
else byId("error").hidden = false;
