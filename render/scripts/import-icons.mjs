/**
 * Build the icon corpus: ~7.4k open-licensed glyphs -> normalized 0..1 polylines.
 *
 * Why polylines and not raw SVG: every glyph must be *drawable* by the same
 * pen machinery as every other stroke (DrawnStroke + evolvePath), so the icon
 * reveals itself with the same hand-drawn character as the rest of the scene.
 * Raw <svg> markup would render instantly and read as pasted clip-art.
 *
 * Output is a build artifact, kept out of git. Regenerate with:
 *   cd render && npm run import-icons
 *
 * Licenses: Tabler (MIT), Lucide (ISC), Feather (MIT).
 */
import { readFileSync, writeFileSync, readdirSync, existsSync, mkdirSync } from "node:fs";
import { join, basename } from "node:path";

const SOURCES = [
  { name: "tabler",  dir: "node_modules/@tabler/icons/icons/outline", license: "MIT" },
  { name: "lucide",  dir: "node_modules/lucide-static/icons",         license: "ISC" },
  { name: "feather", dir: "node_modules/feather-icons/dist/icons",    license: "MIT" },
];

const SAMPLES_PER_CURVE = 14;

/** Minimal SVG path -> polylines. Handles M m L l H h V v C c S s Q q T t A a Z z. */
function pathToPolylines(d) {
  const toks = d.match(/[a-zA-Z]|-?\d*\.?\d+(?:e[-+]?\d+)?/gi) || [];
  const polys = [];
  let cur = [];
  let x = 0, y = 0, sx = 0, sy = 0;
  let px = 0, py = 0; // previous control point reflection
  let cmd = "", i = 0;

  const num = () => parseFloat(toks[i++]);
  const push = (nx, ny) => { cur.push([nx, ny]); x = nx; y = ny; };
  const flush = () => { if (cur.length > 1) polys.push(cur); cur = []; };

  const cubic = (x1, y1, x2, y2, ex, ey) => {
    const x0 = x, y0 = y;
    for (let s = 1; s <= SAMPLES_PER_CURVE; s++) {
      const t = s / SAMPLES_PER_CURVE, u = 1 - t;
      cur.push([
        u*u*u*x0 + 3*u*u*t*x1 + 3*u*t*t*x2 + t*t*t*ex,
        u*u*u*y0 + 3*u*u*t*y1 + 3*u*t*t*y2 + t*t*t*ey,
      ]);
    }
    px = x2; py = y2; x = ex; y = ey;
  };
  const quad = (x1, y1, ex, ey) => {
    const x0 = x, y0 = y;
    for (let s = 1; s <= SAMPLES_PER_CURVE; s++) {
      const t = s / SAMPLES_PER_CURVE, u = 1 - t;
      cur.push([u*u*x0 + 2*u*t*x1 + t*t*ex, u*u*y0 + 2*u*t*y1 + t*t*ey]);
    }
    px = x1; py = y1; x = ex; y = ey;
  };
  // Endpoint-parameterization arc -> center form, then sampled.
  const arc = (rx, ry, rot, laf, sf, ex, ey) => {
    const x0 = x, y0 = y;
    if (rx === 0 || ry === 0) { push(ex, ey); return; }
    rx = Math.abs(rx); ry = Math.abs(ry);
    const phi = (rot * Math.PI) / 180, cp = Math.cos(phi), sp = Math.sin(phi);
    const dx2 = (x0 - ex) / 2, dy2 = (y0 - ey) / 2;
    const x1p = cp * dx2 + sp * dy2, y1p = -sp * dx2 + cp * dy2;
    let lam = (x1p*x1p)/(rx*rx) + (y1p*y1p)/(ry*ry);
    if (lam > 1) { const s = Math.sqrt(lam); rx *= s; ry *= s; }
    const sign = laf === sf ? -1 : 1;
    const numr = rx*rx*ry*ry - rx*rx*y1p*y1p - ry*ry*x1p*x1p;
    const den = rx*rx*y1p*y1p + ry*ry*x1p*x1p;
    const co = sign * Math.sqrt(Math.max(0, numr / den));
    const cxp = (co * rx * y1p) / ry, cyp = (-co * ry * x1p) / rx;
    const cx = cp*cxp - sp*cyp + (x0+ex)/2, cy = sp*cxp + cp*cyp + (y0+ey)/2;
    const ang = (ux, uy, vx, vy) => {
      const dot = ux*vx + uy*vy, len = Math.hypot(ux,uy)*Math.hypot(vx,vy);
      let a = Math.acos(Math.max(-1, Math.min(1, dot/len)));
      if (ux*vy - uy*vx < 0) a = -a;
      return a;
    };
    const th1 = ang(1, 0, (x1p-cxp)/rx, (y1p-cyp)/ry);
    let dth = ang((x1p-cxp)/rx, (y1p-cyp)/ry, (-x1p-cxp)/rx, (-y1p-cyp)/ry);
    if (!sf && dth > 0) dth -= 2*Math.PI;
    if (sf && dth < 0) dth += 2*Math.PI;
    const steps = Math.max(4, Math.ceil(Math.abs(dth) / (Math.PI/8)));
    for (let s = 1; s <= steps; s++) {
      const th = th1 + (dth*s)/steps;
      cur.push([
        cp*rx*Math.cos(th) - sp*ry*Math.sin(th) + cx,
        sp*rx*Math.cos(th) + cp*ry*Math.sin(th) + cy,
      ]);
    }
    x = ex; y = ey;
  };

  while (i < toks.length) {
    if (/[a-zA-Z]/.test(toks[i])) cmd = toks[i++];
    const rel = cmd === cmd.toLowerCase();
    const C = cmd.toUpperCase();
    if (C === "M") {
      const nx = num() + (rel ? x : 0), ny = num() + (rel ? y : 0);
      flush(); cur = [[nx, ny]]; x = nx; y = ny; sx = nx; sy = ny;
      cmd = rel ? "l" : "L";
    } else if (C === "L") { push(num() + (rel?x:0), num() + (rel?y:0)); }
    else if (C === "H") { push(num() + (rel?x:0), y); }
    else if (C === "V") { push(x, num() + (rel?y:0)); }
    else if (C === "C") {
      const a=num()+(rel?x:0), b=num()+(rel?y:0), c=num()+(rel?x:0),
            e=num()+(rel?y:0), f=num()+(rel?x:0), g=num()+(rel?y:0);
      cubic(a,b,c,e,f,g);
    } else if (C === "S") {
      const rx2 = 2*x - px, ry2 = 2*y - py;
      const c=num()+(rel?x:0), e=num()+(rel?y:0), f=num()+(rel?x:0), g=num()+(rel?y:0);
      cubic(rx2, ry2, c, e, f, g);
    } else if (C === "Q") {
      const a=num()+(rel?x:0), b=num()+(rel?y:0), f=num()+(rel?x:0), g=num()+(rel?y:0);
      quad(a,b,f,g);
    } else if (C === "T") {
      const rx2 = 2*x - px, ry2 = 2*y - py;
      quad(rx2, ry2, num()+(rel?x:0), num()+(rel?y:0));
    } else if (C === "A") {
      const rx=num(), ry=num(), rot=num(), laf=num(), sf=num(),
            ex=num()+(rel?x:0), ey=num()+(rel?y:0);
      arc(rx,ry,rot,laf,sf,ex,ey);
    } else if (C === "Z") {
      if (cur.length) { cur.push([sx, sy]); flush(); }
      x = sx; y = sy;
    } else { i++; }
  }
  flush();
  return polys;
}

/** Primitive shapes -> polylines, so circle/rect/line icons aren't dropped. */
function shapesToPolylines(svg) {
  const out = [];
  const attr = (tag, name) => {
    const m = tag.match(new RegExp(`${name}="([^"]+)"`));
    return m ? parseFloat(m[1]) : NaN;
  };
  for (const m of svg.matchAll(/<circle\b[^>]*>/g)) {
    const cx=attr(m[0],"cx"), cy=attr(m[0],"cy"), r=attr(m[0],"r");
    if ([cx,cy,r].some(Number.isNaN)) continue;
    const p=[]; for (let s=0;s<=32;s++){const t=(s/32)*2*Math.PI; p.push([cx+r*Math.cos(t), cy+r*Math.sin(t)]);}
    out.push(p);
  }
  for (const m of svg.matchAll(/<rect\b[^>]*>/g)) {
    const X=attr(m[0],"x"), Y=attr(m[0],"y"), w=attr(m[0],"width"), h=attr(m[0],"height");
    if ([X,Y,w,h].some(Number.isNaN)) continue;
    out.push([[X,Y],[X+w,Y],[X+w,Y+h],[X,Y+h],[X,Y]]);
  }
  for (const m of svg.matchAll(/<line\b[^>]*>/g)) {
    const a=attr(m[0],"x1"), b=attr(m[0],"y1"), c=attr(m[0],"x2"), d=attr(m[0],"y2");
    if ([a,b,c,d].some(Number.isNaN)) continue;
    out.push([[a,b],[c,d]]);
  }
  for (const re of [/<polyline\b[^>]*points="([^"]+)"/g, /<polygon\b[^>]*points="([^"]+)"/g]) {
    for (const m of svg.matchAll(re)) {
      const nums = (m[1].match(/-?\d*\.?\d+/g)||[]).map(Number);
      const p=[]; for (let k=0;k+1<nums.length;k+=2) p.push([nums[k],nums[k+1]]);
      if (p.length>1) { if (re.source.includes("polygon")) p.push(p[0]); out.push(p); }
    }
  }
  return out;
}

function normalize(polys) {
  let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
  for (const p of polys) for (const [X,Y] of p) {
    if (X<minX)minX=X; if (Y<minY)minY=Y; if (X>maxX)maxX=X; if (Y>maxY)maxY=Y;
  }
  const w = maxX-minX, h = maxY-minY;
  const scale = Math.max(w, h) || 1;
  // preserve aspect ratio; center the short axis in 0..1
  const ox = (1 - w/scale)/2, oy = (1 - h/scale)/2;
  return polys.map(p => p.map(([X,Y]) => [
    +((X-minX)/scale + ox).toFixed(4),
    +((Y-minY)/scale + oy).toFixed(4),
  ]));
}

const corpus = {};
let skipped = 0;
for (const src of SOURCES) {
  if (!existsSync(src.dir)) { console.warn(`missing ${src.dir}, skipping`); continue; }
  for (const f of readdirSync(src.dir).filter(f => f.endsWith(".svg"))) {
    const slug = basename(f, ".svg").toLowerCase();
    if (corpus[slug]) continue; // first source wins: tabler > lucide > feather
    const svg = readFileSync(join(src.dir, f), "utf8");
    let polys = [];
    // Only paths that actually render. Tabler ships a full-viewBox spacer
    // (<path stroke="none" ... fill="none"/>) in ~80% of its glyphs; importing
    // it would draw a box around every icon.
    for (const tag of svg.matchAll(/<path\b[^>]*>/g)) {
      const t = tag[0];
      const strokeNone = /stroke="none"/.test(t);
      const fillNone = /fill="none"/.test(t);
      if (strokeNone && fillNone) continue;
      const d = t.match(/\bd="([^"]+)"/);
      if (d) polys.push(...pathToPolylines(d[1]));
    }
    polys.push(...shapesToPolylines(svg));
    polys = polys.filter(p => p.length > 1);
    if (!polys.length) { skipped++; continue; }
    corpus[slug] = { source: src.name, license: src.license, paths: normalize(polys) };
  }
}

mkdirSync("src/generated", { recursive: true });
writeFileSync("src/generated/icon-corpus.json", JSON.stringify(corpus));
const strokes = Object.values(corpus).reduce((a, g) => a + g.paths.length, 0);
console.log(`corpus: ${Object.keys(corpus).length} glyphs, ${strokes} strokes, ${skipped} skipped`);
console.log(`size: ${(readFileSync("src/generated/icon-corpus.json").length/1e6).toFixed(1)} MB`);
