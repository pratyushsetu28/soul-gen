/**
 * {kind, params} -> ordered pen strokes.
 *
 * DEF-0001: every primitive computes ALL its own pixels from semantic params.
 * Nothing here reads a coordinate an LLM had to invent for a sub-part --
 * `arrow`'s from/to is the single deliberate exception. That is what makes the
 * "tangle" (arcs landing in empty canvas) structurally unrepresentable rather
 * than merely discouraged.
 *
 * Output is a flat, ordered list of Strokes. Order IS draw order: the pen
 * follows this list, so a box is drawn before the label inside it.
 */
import rough from "roughjs/bin/rough";
import type { ColorRole } from "../theme/types";
import { makeRng, seedFor } from "./rng";

export interface Stroke {
  d: string;
  role: ColorRole;
  width: number;
  /** filled shapes render in a pre-pass beneath all strokes */
  fill?: boolean;
  /** group index -- labels fade in with their own sub-shape, not the scene */
  group: number;
}

export interface Label {
  text: string;
  x: number;
  y: number;
  size: number;
  role: ColorRole;
  group: number;
  anchor?: "start" | "middle" | "end";
  mono?: boolean;
}

export interface Built {
  strokes: Stroke[];
  labels: Label[];
}

export interface BuildOpts {
  roughness: number;
  bowing: number;
  seed: number;
  role: ColorRole;
  widthScale: number;
}

const gen = rough.generator();

/** rough.js op-set -> SVG path data. */
function toPath(drawable: ReturnType<typeof gen.rectangle>): string[] {
  const out: string[] = [];
  for (const set of drawable.sets) {
    if (set.type !== "path" && set.type !== "fillSketch") continue;
    let d = "";
    for (const op of set.ops) {
      const [a, b, c, e, f, g] = op.data;
      if (op.op === "move") d += `M${a} ${b}`;
      else if (op.op === "bcurveTo") d += `C${a} ${b} ${c} ${e} ${f} ${g}`;
      else if (op.op === "lineTo") d += `L${a} ${b}`;
    }
    if (d) out.push(d);
  }
  return out;
}

function opts(o: BuildOpts, extra: Record<string, unknown> = {}) {
  return {
    roughness: o.roughness,
    bowing: o.bowing,
    seed: o.seed,
    stroke: "#000",
    strokeWidth: 1,
    ...extra,
  };
}

class B {
  strokes: Stroke[] = [];
  labels: Label[] = [];
  private g = 0;
  constructor(private o: BuildOpts) {}

  group(): number {
    return this.g++;
  }

  rect(x: number, y: number, w: number, h: number, role = this.o.role, g = this.g, fill = false) {
    for (const d of toPath(gen.rectangle(x, y, w, h, opts(this.o))))
      this.strokes.push({ d, role, width: 2.4 * this.o.widthScale, group: g });
    if (fill) this.fillRect(x, y, w, h, role, g);
    return this;
  }

  fillRect(x: number, y: number, w: number, h: number, role: ColorRole, g: number) {
    this.strokes.push({
      d: `M${x} ${y}L${x + w} ${y}L${x + w} ${y + h}L${x} ${y + h}Z`,
      role, width: 0, fill: true, group: g,
    });
    return this;
  }

  circle(cx: number, cy: number, r: number, role = this.o.role, g = this.g) {
    for (const d of toPath(gen.circle(cx, cy, r * 2, opts(this.o))))
      this.strokes.push({ d, role, width: 2.4 * this.o.widthScale, group: g });
    return this;
  }

  line(x1: number, y1: number, x2: number, y2: number, role = this.o.role, g = this.g, w = 2.4) {
    for (const d of toPath(gen.line(x1, y1, x2, y2, opts(this.o))))
      this.strokes.push({ d, role, width: w * this.o.widthScale, group: g });
    return this;
  }

  curve(pts: [number, number][], role = this.o.role, g = this.g, w = 2) {
    for (const d of toPath(gen.curve(pts, opts(this.o))))
      this.strokes.push({ d, role, width: w * this.o.widthScale, group: g });
    return this;
  }

  poly(pts: [number, number][], role = this.o.role, g = this.g, w = 2.4) {
    for (const d of toPath(gen.linearPath(pts, opts(this.o))))
      this.strokes.push({ d, role, width: w * this.o.widthScale, group: g });
    return this;
  }

  /** Arrowhead computed from the shaft's own direction -- never authored. */
  head(x1: number, y1: number, x2: number, y2: number, role = this.o.role, g = this.g) {
    const a = Math.atan2(y2 - y1, x2 - x1);
    const L = 16, S = 0.42;
    this.line(x2, y2, x2 - L * Math.cos(a - S), y2 - L * Math.sin(a - S), role, g, 2.2);
    this.line(x2, y2, x2 - L * Math.cos(a + S), y2 - L * Math.sin(a + S), role, g, 2.2);
    return this;
  }

  text(text: string, x: number, y: number, size: number, role = this.o.role, g = this.g,
       anchor: Label["anchor"] = "middle", mono = false) {
    this.labels.push({ text, x, y, size, role, group: g, anchor, mono });
    return this;
  }
}

// --- helpers --------------------------------------------------------------
const CELL_W = 92, CELL_H = 60, GAP = 12;

/** Human-readable magnitudes. A bar labelled "2100000" forces the reader to
 * count digits, which is exactly the work a chart exists to remove. */
function fmtNum(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e9) return (v / 1e9).toFixed(a >= 1e10 ? 0 : 1) + "bn";
  if (a >= 1e6) return (v / 1e6).toFixed(a >= 1e7 ? 0 : 2) + "m";
  if (a >= 1e3) return (v / 1e3).toFixed(a >= 1e4 ? 0 : 1) + "k";
  return String(v);
}
const textW = (s: string, size: number) => s.length * size * 0.55;

export function buildPrimitive(p: any, o: BuildOpts): Built {
  const b = new B(o);
  const R = o.role;
  const rng = makeRng(o.seed);

  switch (p.kind) {
    // ---- ML diagram primitives -------------------------------------------
    case "tokenRow": {
      const g = b.group();
      p.tokens.forEach((t: string, i: number) => {
        const x = p.x + i * (CELL_W + GAP);
        const hot = p.highlightIdx === i;
        const role = hot ? (p.highlightRole ?? "emphasis") : R;
        b.rect(x, p.y, CELL_W, CELL_H, role, g, hot);
        b.text(t, x + CELL_W / 2, p.y + CELL_H / 2 + 7, 22, role, g);
        if (hot) b.circle(x + CELL_W / 2, p.y + CELL_H / 2, CELL_W * 0.62, role, g);
      });
      break;
    }
    case "labeledBox": {
      const g = b.group();
      b.rect(p.x, p.y, p.w, p.h, R, g);
      if (p.label) b.text(p.label, p.x + p.w / 2, p.y + p.h / 2 + 8, 26, R, g);
      if (p.dimTag) b.text(p.dimTag, p.x + p.w - 8, p.y + 22, 18, "muted", g, "end", true);
      break;
    }
    case "arrow": {
      const g = b.group();
      const [x1, y1] = p.from, [x2, y2] = p.to;
      b.line(x1, y1, x2, y2, R, g);
      b.head(x1, y1, x2, y2, R, g);
      if (p.style === "crossed") {
        const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
        b.line(mx - 12, my - 12, mx + 12, my + 12, R, g, 2.6);
        b.line(mx + 12, my - 12, mx - 12, my + 12, R, g, 2.6);
      }
      if (p.label) {
        // offset perpendicular to the shaft so the label never sits on the line
        const a = Math.atan2(y2 - y1, x2 - x1);
        b.text(p.label, (x1 + x2) / 2 - Math.sin(a) * 22,
               (y1 + y2) / 2 + Math.cos(a) * 22 + 6, 20, R, g);
      }
      break;
    }
    case "dimStack": {
      const g = b.group();
      const w = 74, h = 30;
      for (let i = 0; i < p.cells; i++) b.rect(p.x, p.y + i * (h + 3), w, h, R, g);
      if (p.badge) b.text(p.badge, p.x + w + 14, p.y + (p.cells * (h + 3)) / 2, 20, "muted", g, "start", true);
      break;
    }
    case "weightedFan": {
      const g = b.group();
      const n = p.tokens.length;
      const ws = p.weights ?? p.tokens.map(() => 1 / n);
      const cx = (i: number) => p.x + i * (CELL_W + GAP) + CELL_W / 2;
      // Arcs are computed from the token row this primitive itself lays out.
      // This is the fix for the original tangle: the fan cannot miss the words.
      p.tokens.forEach((t: string, i: number) => {
        const role = i === p.focusIdx ? (p.focusRole ?? "subject") : R;
        b.rect(p.x + i * (CELL_W + GAP), p.y, CELL_W, CELL_H, role, g, i === p.focusIdx);
        b.text(t, cx(i), p.y + CELL_H / 2 + 7, 20, role, g);
      });
      const fx = cx(p.focusIdx), fy = p.y;
      p.tokens.forEach((_: string, i: number) => {
        if (i === p.focusIdx) return;
        const tx = cx(i), lift = 70 + Math.abs(i - p.focusIdx) * 26;
        b.curve([[fx, fy], [(fx + tx) / 2, fy - lift], [tx, fy]],
                p.arcRole ?? "muted", g, 1 + ws[i] * 8);
      });
      break;
    }
    case "heatGrid": {
      const g = b.group();
      const c = 40;
      for (let r = 0; r < p.rows; r++)
        for (let q = 0; q < p.cols; q++) {
          const masked = p.mask === "causal" && q > r;
          const role = masked ? (p.maskRole ?? "muted") : (p.scaleRole ?? "quantity");
          const x = p.x + q * c, y = p.y + r * c;
          b.rect(x, y, c - 3, c - 3, role, g);
          if (!masked && p.values[r][q] > 0.45) b.fillRect(x, y, c - 3, c - 3, role, g);
        }
      break;
    }
    case "parallelHeads": {
      const g = b.group();
      const w = 62, h = 46, gap = 16;
      const total = p.count * (w + gap) - gap;
      const mx = p.x + total / 2;
      for (let i = 0; i < p.count; i++) {
        const x = p.x + i * (w + gap);
        b.rect(x, p.y, w, h, R, g);
        b.line(x + w / 2, p.y + h, mx, p.y + h + 90, R, g, 1.6);
      }
      b.rect(mx - 90, p.y + h + 90, 180, 54, R, g);
      if (p.mergeLabel) b.text(p.mergeLabel, mx, p.y + h + 124, 22, R, g);
      break;
    }
    case "stack": {
      const g = b.group();
      const w = 190, h = 70, off = 11;
      for (let i = p.count - 1; i >= 0; i--)
        b.rect(p.x + i * off, p.y + i * off, w, h, i === 0 ? R : "muted", g);
      if (p.label) b.text(p.label, p.x + w / 2, p.y + h / 2 + 8, 24, R, g);
      if (p.badge) b.text(p.badge, p.x + w + 24, p.y + h / 2, 26, "muted", g, "start", true);
      break;
    }
    case "barCompare": {
      const g = b.group();
      const max = Math.max(...p.items.map((i: any) => i.value)) || 1;
      const bh = 78, gap = 74, maxW = 820;
      p.items.forEach((it: any, i: number) => {
        const hot = i === p.highlightIdx;
        const role = hot ? (p.highlightRole ?? "hero") : (p.baseRole ?? "muted");
        const w = Math.max(8, (it.value / max) * maxW);
        const y = p.y + i * (bh + gap);
        b.rect(p.x, y, w, bh, role, g, hot);
        b.text(it.label, p.x, y - 20, 30, role, g, "start");
        b.text(fmtNum(it.value), p.x + w + 20, y + bh / 2 + 10, 34, role, g, "start", true);
      });
      if (p.deltaLabel)
        b.text(p.deltaLabel, p.x, p.y + p.items.length * (bh + gap) + 24, 36,
               p.highlightRole ?? "hero", g, "start");
      break;
    }

    // ---- storytelling props ----------------------------------------------
    case "figure": {
      const g = b.group();
      const hx = p.x, hy = p.y;
      b.circle(hx, hy, 26, R, g);
      b.line(hx, hy + 26, hx, hy + 108, R, g);           // torso
      b.line(hx, hy + 108, hx - 32, hy + 172, R, g);      // legs
      b.line(hx, hy + 108, hx + 32, hy + 172, R, g);
      if (p.pose === "point") {
        b.line(hx, hy + 52, hx - 34, hy + 84, R, g);
        b.line(hx, hy + 52, hx + 62, hy + 30, R, g);      // pointing arm
      } else if (p.pose === "think") {
        b.line(hx, hy + 52, hx - 34, hy + 84, R, g);
        b.line(hx, hy + 52, hx + 26, hy + 16, R, g);      // hand to chin
        b.circle(hx + 44, hy - 26, 7, "muted", g);
        b.circle(hx + 60, hy - 48, 11, "muted", g);
      } else {
        b.line(hx, hy + 52, hx - 38, hy + 96, R, g);
        b.line(hx, hy + 52, hx + 38, hy + 96, R, g);
      }
      if (p.label) b.text(p.label, hx, hy + 206, 22, R, g);
      break;
    }
    case "spotlight": {
      const g = b.group();
      b.circle(p.x, p.y, p.r, R, g);
      b.circle(p.x, p.y, p.r * 0.66, R, g);
      for (let i = 0; i < 12; i++) {
        const a = (i / 12) * Math.PI * 2 + rng() * 0.12;
        b.line(p.x + Math.cos(a) * p.r * 1.2, p.y + Math.sin(a) * p.r * 1.2,
               p.x + Math.cos(a) * p.r * 1.5, p.y + Math.sin(a) * p.r * 1.5, R, g, 1.8);
      }
      if (p.label) b.text(p.label, p.x, p.y + p.r * 1.9, 24, R, g);
      break;
    }
    case "connector": {
      const g = b.group();
      const bw = 190, bh = 78, gapPx = 150;
      const horiz = p.dir !== "v";
      const ax = p.x, ay = p.y;
      const bx = horiz ? p.x + bw + gapPx : p.x;
      const by = horiz ? p.y : p.y + bh + gapPx;
      const node = (nx: number, ny: number, shape: string, label: string) => {
        if (shape === "circle") b.circle(nx + bw / 2, ny + bh / 2, bh / 2 + 6, R, g);
        else b.rect(nx, ny, bw, bh, R, g);
        b.text(label, nx + bw / 2, ny + bh / 2 + 8, 22, R, g);
      };
      node(ax, ay, p.fromShape, p.fromLabel);
      node(bx, by, p.toShape, p.toLabel);
      // attach to computed EDGES, not authored points
      const [x1, y1, x2, y2] = horiz
        ? [ax + bw, ay + bh / 2, bx, by + bh / 2]
        : [ax + bw / 2, ay + bh, bx + bw / 2, by];
      // inset both ends so the shaft starts and ends clear of the node edges
      const ux = x2 - x1, uy = y2 - y1, ul = Math.hypot(ux, uy) || 1;
      const pad = 14;
      const sx2 = x1 + (ux / ul) * pad, sy2 = y1 + (uy / ul) * pad;
      const ex2 = x2 - (ux / ul) * pad, ey2 = y2 - (uy / ul) * pad;
      b.line(sx2, sy2, ex2, ey2, R, g);
      b.head(sx2, sy2, ex2, ey2, R, g);
      if (p.relLabel)
        b.text(p.relLabel, (x1 + x2) / 2, horiz ? y1 - 18 : (y1 + y2) / 2, 20, R, g);
      break;
    }
    case "beforeAfter": {
      const g = b.group();
      const pw = 250, ph = 150, gapPx = 130;
      const bR = p.beforeRole ?? "villain", aR = p.afterRole ?? "hero";
      b.rect(p.x, p.y, pw, ph, bR, g);
      b.text(p.beforeLabel, p.x + pw / 2, p.y + ph / 2 + 8, 24, bR, g);
      if (p.struck) b.line(p.x + 14, p.y + ph - 14, p.x + pw - 14, p.y + 14, bR, g, 3.2);
      const ax = p.x + pw + gapPx;
      b.rect(ax, p.y, pw, ph, aR, g, true);
      b.text(p.afterLabel, ax + pw / 2, p.y + ph / 2 + 8, 24, aR, g);
      b.line(p.x + pw + 22, p.y + ph / 2, ax - 22, p.y + ph / 2, R, g);
      b.head(p.x + pw + 22, p.y + ph / 2, ax - 22, p.y + ph / 2, R, g);
      break;
    }
    case "enclosure": {
      const g = b.group();
      if (p.shape === "brace") {
        const mx = p.x, y0 = p.y, y1 = p.y + p.h;
        b.curve([[mx + 24, y0], [mx, y0 + p.h * 0.25], [mx + 14, p.y + p.h / 2],
                 [mx, y0 + p.h * 0.75], [mx + 24, y1]], R, g);
      } else {
        const rr = 26;
        b.poly([[p.x + rr, p.y], [p.x + p.w - rr, p.y], [p.x + p.w, p.y + rr],
                [p.x + p.w, p.y + p.h - rr], [p.x + p.w - rr, p.y + p.h],
                [p.x + rr, p.y + p.h], [p.x, p.y + p.h - rr], [p.x, p.y + rr],
                [p.x + rr, p.y]], R, g, 2.2);
      }
      if (p.label) b.text(p.label, p.x + p.w / 2, p.y - 14, 22, R, g);
      break;
    }
    case "iconKit": {
      const g = b.group();
      const s = 60;
      if (p.icon === "scale") {
        b.line(p.x, p.y - s, p.x, p.y + s * 0.6, R, g);
        b.line(p.x - s, p.y - s * 0.5, p.x + s, p.y - s * 0.5, R, g);
        b.curve([[p.x - s, p.y - s * 0.5], [p.x - s * 0.6, p.y + 14], [p.x - s * 0.2, p.y - s * 0.5]], R, g);
        b.curve([[p.x + s * 0.2, p.y - s * 0.5], [p.x + s * 0.6, p.y + 30], [p.x + s, p.y - s * 0.5]], R, g);
      } else if (p.icon === "lock") {
        b.rect(p.x - s * 0.7, p.y - s * 0.2, s * 1.4, s * 1.1, R, g);
        b.curve([[p.x - s * 0.42, p.y - s * 0.2], [p.x - s * 0.42, p.y - s * 0.8],
                 [p.x, p.y - s * 0.95], [p.x + s * 0.42, p.y - s * 0.8],
                 [p.x + s * 0.42, p.y - s * 0.2]], R, g);
      } else {
        b.poly([[p.x - s, p.y - s * 0.7], [p.x + s, p.y - s * 0.7],
                [p.x + s * 0.2, p.y + s * 0.1], [p.x + s * 0.2, p.y + s],
                [p.x - s * 0.2, p.y + s * 0.7], [p.x - s * 0.2, p.y + s * 0.1],
                [p.x - s, p.y - s * 0.7]], R, g);
      }
      if (p.label) b.text(p.label, p.x, p.y + s * 1.7, 22, R, g);
      break;
    }
    case "icon": {
      const g = b.group();
      const s = p.size ?? 120;
      // paths are normalized 0..1 and inlined by the storyboard stage, so the
      // geometry travels with the element (DEF-0001).
      for (const poly of p.paths ?? []) {
        const pts = poly.map(([nx, ny]: [number, number]) =>
          [p.x + nx * s, p.y + ny * s] as [number, number]);
        if (pts.length > 1) b.poly(pts, R, g, 2.2);
      }
      if (p.label) b.text(p.label, p.x + s / 2, p.y + s + 30, 22, R, g);
      break;
    }
    case "quantityDots": {
      const g = b.group();
      const r = 9, step = 26;
      const cols = p.cols ?? Math.min(14, Math.ceil(Math.sqrt(p.count * 1.6)));
      const draw = (n: number, ox: number, role: ColorRole) => {
        for (let i = 0; i < n; i++)
          b.circle(ox + (i % cols) * step, p.y + Math.floor(i / cols) * step, r, role, g);
      };
      draw(p.count, p.x, R);
      if (p.groupLabel)
        b.text(p.groupLabel, p.x - r, p.y - 34, 22, R, g, "start");
      if (p.compareCount) {
        const ox = p.x + cols * step + 70;
        draw(p.compareCount, ox, "muted");
        if (p.compareLabel) b.text(p.compareLabel, ox - r, p.y - 34, 22, "muted", g, "start");
      }
      break;
    }

    // ---- v2 additions ----------------------------------------------------
    case "timelineTrack": {
      const g = b.group();
      b.line(p.x, p.y, p.x + p.w, p.y, R, g);
      p.points.forEach((pt: any) => {
        const px = p.x + pt.atFrac * p.w;
        b.line(px, p.y - 14, px, p.y + 14, R, g, 2);
        b.text(pt.label, px, p.y + 42, 20, R, g);
      });
      if (p.nowFrac != null) {
        const nx = p.x + p.nowFrac * p.w;
        b.circle(nx, p.y, 13, "emphasis", g);
      }
      break;
    }
    // photo / illustration / counter / kineticText draw no ink here: they are
    // rendered by their own React layers (AssetLayer, TypographyLayer). Their
    // frames and annotations are built separately so the photo can appear
    // beneath the ink while its frame is drawn on.
    default:
      break;
  }

  return { strokes: b.strokes, labels: b.labels };
}

export const INK_PRIMITIVES = new Set([
  "tokenRow", "labeledBox", "arrow", "dimStack", "weightedFan", "heatGrid",
  "parallelHeads", "stack", "barCompare", "figure", "spotlight", "connector",
  "beforeAfter", "enclosure", "iconKit", "icon", "quantityDots", "timelineTrack",
]);
export const ASSET_PRIMITIVES = new Set(["photo", "illustration"]);
export const TYPO_PRIMITIVES = new Set(["counter", "kineticText"]);
