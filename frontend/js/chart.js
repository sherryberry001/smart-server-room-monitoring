// Enkel linjegraf på canvas, utan externa bibliotek.
//
// En graf per storhet (temperatur och luftfuktighet för sig). Två skalor
// i samma graf gör den svår att läsa, så det görs aldrig.
// Funktioner: rutnät, tidsaxel, streckade larmgränser, avbrott i linjen
// när data saknas, direktetiketter vid linjens slut och hårkors med
// tooltip när man pekar.

import { fmt, h, num } from "./util.js";

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function niceStep(raw) {
  const exp = Math.floor(Math.log10(raw));
  const base = raw / 10 ** exp;
  const nice = base <= 1 ? 1 : base <= 2 ? 2 : base <= 2.5 ? 2.5 : base <= 5 ? 5 : 10;
  return nice * 10 ** exp;
}

function valueTicks(lo, hi, count) {
  const step = niceStep((hi - lo) / Math.max(1, count - 1));
  const ticks = [];
  for (let v = Math.floor(lo / step) * step; v <= hi + step * 0.001; v += step) {
    if (v >= lo - step * 0.001) ticks.push(Math.round(v * 1000) / 1000);
  }
  return ticks;
}

const TIME_STEPS = [600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 432000, 604800];

function timeTicks(from, to, width) {
  const maxTicks = Math.max(2, Math.floor(width / 90));
  const step = TIME_STEPS.find((s) => (to - from) / s <= maxTicks) || TIME_STEPS[TIME_STEPS.length - 1];
  const midnight = new Date(from * 1000);
  midnight.setHours(0, 0, 0, 0);
  let t = midnight.getTime() / 1000;
  while (t < from) t += step;
  const ticks = [];
  for (; t <= to; t += step) ticks.push(t);
  return { ticks, step };
}

function nearest(points, t) {
  let lo = 0;
  let hi = points.length - 1;
  if (hi < 0) return null;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (points[mid][0] < t) lo = mid + 1;
    else hi = mid;
  }
  if (lo > 0 && Math.abs(points[lo - 1][0] - t) < Math.abs(points[lo][0] - t)) lo -= 1;
  return points[lo];
}

export class LineChart {
  constructor(container, { unit, decimals = 1, label }) {
    this.container = container;
    this.unit = unit;
    this.decimals = decimals;
    this.canvas = h("canvas", { class: "chart-canvas", role: "img", "aria-label": label });
    this.tooltip = h("div", { class: "chart-tooltip", hidden: true });
    container.append(this.canvas, this.tooltip);
    this.data = { series: [], thresholds: [], from: 0, to: 1, bucket: 60 };
    this.hoverX = null;
    new ResizeObserver(() => this.draw()).observe(container);
    this.canvas.addEventListener("pointermove", (e) => {
      this.hoverX = e.clientX - this.canvas.getBoundingClientRect().left;
      this.draw();
    });
    this.canvas.addEventListener("pointerleave", () => {
      this.hoverX = null;
      this.draw();
    });
  }

  setData(data) {
    this.data = data;
    this.draw();
  }

  draw() {
    const width = this.container.clientWidth;
    const height = this.container.clientHeight || 240;
    if (!width) return;
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = Math.round(width * dpr);
    this.canvas.height = Math.round(height * dpr);
    this.canvas.style.width = `${width}px`;
    this.canvas.style.height = `${height}px`;
    const ctx = this.canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const colors = {
      text: cssVar("--text"),
      text2: cssVar("--text-2"),
      grid: cssVar("--grid"),
      axis: cssVar("--axis"),
      surface: cssVar("--surface"),
      warning: cssVar("--status-warning"),
      critical: cssVar("--status-critical"),
    };
    const { series, thresholds, from, to, bucket } = this.data;
    const directLabels = series.length > 0 && series.length <= 4 && width > 480;
    const pad = { l: 46, r: directLabels ? 78 : 14, t: 10, b: 26 };
    const pw = width - pad.l - pad.r;
    const ph = height - pad.t - pad.b;
    ctx.font = "12px system-ui, -apple-system, 'Segoe UI', sans-serif";
    ctx.textBaseline = "middle";

    const values = [];
    for (const s of series) for (const p of s.points) if (p[1] != null) values.push(p[1]);
    if (!values.length) {
      ctx.fillStyle = colors.text2;
      ctx.textAlign = "center";
      ctx.fillText("Ingen data för vald period", width / 2, height / 2);
      this.tooltip.hidden = true;
      return;
    }

    // Y-skalan omfattar data och varningsgränserna. Kritiska gränser tas
    // med när data har passerat varningsgränsen på samma sida.
    let dataLo = Math.min(...values);
    let dataHi = Math.max(...values);
    const shown = thresholds.filter((t) => {
      if (t.kind === "warning") return true;
      const warn = thresholds.find((w) => w.kind === "warning" && w.side === t.side);
      return warn && (t.side === "high" ? dataHi >= warn.value : dataLo <= warn.value);
    });
    let lo = Math.min(dataLo, ...shown.map((t) => t.value));
    let hi = Math.max(dataHi, ...shown.map((t) => t.value));
    const margin = (hi - lo) * 0.08 || 1;
    lo -= margin;
    hi += margin;
    const yTicks = valueTicks(lo, hi, Math.max(3, Math.floor(ph / 45)));
    lo = Math.min(lo, yTicks[0]);
    hi = Math.max(hi, yTicks[yTicks.length - 1]);
    const x = (t) => pad.l + ((t - from) / (to - from)) * pw;
    const y = (v) => pad.t + ((hi - v) / (hi - lo)) * ph;

    // Rutnät och y-axel
    ctx.lineWidth = 1;
    ctx.textAlign = "right";
    for (const v of yTicks) {
      const yy = Math.round(y(v)) + 0.5;
      ctx.strokeStyle = colors.grid;
      ctx.beginPath();
      ctx.moveTo(pad.l, yy);
      ctx.lineTo(pad.l + pw, yy);
      ctx.stroke();
      ctx.fillStyle = colors.text2;
      ctx.fillText(num(v, Number.isInteger(v) ? 0 : 1), pad.l - 8, yy);
    }

    // Tidsaxel
    const { ticks, step } = timeTicks(from, to, pw);
    ctx.strokeStyle = colors.axis;
    ctx.beginPath();
    ctx.moveTo(pad.l, pad.t + ph + 0.5);
    ctx.lineTo(pad.l + pw, pad.t + ph + 0.5);
    ctx.stroke();
    ctx.textAlign = "center";
    ctx.fillStyle = colors.text2;
    for (const t of ticks) {
      ctx.fillText(step >= 86400 ? fmt.day(t) : fmt.shortTime(t), x(t), pad.t + ph + 15);
    }

    // Larmgränser, streckade och märkta
    ctx.save();
    ctx.setLineDash([5, 4]);
    ctx.textAlign = "left";
    ctx.textBaseline = "bottom";
    for (const t of shown) {
      const yy = Math.round(y(t.value)) + 0.5;
      ctx.strokeStyle = t.kind === "critical" ? colors.critical : colors.warning;
      ctx.beginPath();
      ctx.moveTo(pad.l, yy);
      ctx.lineTo(pad.l + pw, yy);
      ctx.stroke();
      ctx.fillStyle = colors.text2;
      const label = `${t.kind === "critical" ? "Kritisk" : "Varning"} ${num(t.value, 1)} ${this.unit}`;
      ctx.fillText(label, pad.l + 4, t.side === "high" ? yy - 2 : yy + 14);
    }
    ctx.restore();

    // Linjer. Ett glapp större än tre intervall ritas som avbrott.
    const gap = Math.max(bucket * 3, 60);
    ctx.lineWidth = 2;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    for (const s of series) {
      ctx.strokeStyle = s.color;
      ctx.fillStyle = s.color;
      ctx.setLineDash(s.dashed ? [6, 4] : []);
      let prev = null;
      let segment = [];
      const flush = () => {
        if (segment.length === 1) {
          ctx.beginPath();
          ctx.arc(segment[0][0], segment[0][1], 2.5, 0, Math.PI * 2);
          ctx.fill();
        } else if (segment.length > 1) {
          ctx.beginPath();
          segment.forEach(([px, py], i) => (i ? ctx.lineTo(px, py) : ctx.moveTo(px, py)));
          ctx.stroke();
        }
        segment = [];
      };
      for (const p of s.points) {
        if (p[1] == null) continue;
        if (prev && p[0] - prev[0] > gap) flush();
        segment.push([x(p[0]), y(p[1])]);
        prev = p;
      }
      flush();
    }
    ctx.setLineDash([]);

    // Direktetiketter vid linjens slut, knuffade isär om de krockar
    if (directLabels) {
      const labels = series
        .map((s) => {
          const last = [...s.points].reverse().find((p) => p[1] != null);
          return last ? { s, y: y(last[1]) } : null;
        })
        .filter(Boolean)
        .sort((a, b) => a.y - b.y);
      for (let i = 1; i < labels.length; i++) labels[i].y = Math.max(labels[i].y, labels[i - 1].y + 15);
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      for (const l of labels) {
        ctx.strokeStyle = l.s.color;
        ctx.beginPath();
        ctx.moveTo(pad.l + pw + 6, l.y);
        ctx.lineTo(pad.l + pw + 14, l.y);
        ctx.stroke();
        ctx.fillStyle = colors.text;
        ctx.fillText(l.s.label, pad.l + pw + 18, l.y);
      }
    }

    this._drawHover(ctx, { x, y, pad, pw, ph, from, to, bucket, colors, width });
  }

  _drawHover(ctx, { x, y, pad, pw, ph, from, to, bucket, colors, width }) {
    if (this.hoverX == null || this.hoverX < pad.l || this.hoverX > pad.l + pw) {
      this.tooltip.hidden = true;
      return;
    }
    const t = from + ((this.hoverX - pad.l) / pw) * (to - from);
    const hits = [];
    for (const s of this.data.series) {
      const p = nearest(s.points, t);
      if (p && p[1] != null && Math.abs(p[0] - t) <= Math.max(bucket * 1.5, 30)) hits.push({ s, p });
    }
    if (!hits.length) {
      this.tooltip.hidden = true;
      return;
    }
    const tx = x(hits[0].p[0]);
    ctx.strokeStyle = colors.axis;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(Math.round(tx) + 0.5, pad.t);
    ctx.lineTo(Math.round(tx) + 0.5, pad.t + ph);
    ctx.stroke();
    for (const { s, p } of hits) {
      ctx.beginPath();
      ctx.arc(x(p[0]), y(p[1]), 4.5, 0, Math.PI * 2);
      ctx.fillStyle = s.color;
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = colors.surface;
      ctx.stroke();
    }

    this.tooltip.replaceChildren(
      h("div", { class: "tt-time", text: fmt.dateTime(hits[0].p[0]) }),
      ...hits.map(({ s, p }) =>
        h(
          "div",
          { class: "tt-row" },
          h("span", {}, h("i", { class: `swatch${s.dashed ? " swatch-dashed" : ""}`, vars: { "--swatch": s.color } }), s.label),
          h("span", {
            class: "tt-value",
            text: `${num(p[1], this.decimals)} ${this.unit}${p[2] != null && p[2] !== p[1] ? ` (max ${num(p[2], this.decimals)})` : ""}`,
          }),
        ),
      ),
    );
    this.tooltip.hidden = false;
    const tipWidth = this.tooltip.offsetWidth;
    const left = tx + 14 + tipWidth > width ? tx - 14 - tipWidth : tx + 14;
    this.tooltip.style.left = `${Math.max(0, left)}px`;
    this.tooltip.style.top = `${pad.t}px`;
  }
}
