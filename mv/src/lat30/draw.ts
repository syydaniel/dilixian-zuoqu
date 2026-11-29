// The profile view, drawn on a 2D canvas: terrain line, water, far ridge, notes (piano roll on the terrain),
// heterophony threads, kick glow, satellite strip, playhead — and the bend into the ring over the Pacific.
// Everything is placed by place(t, km, s): t = release time of that cell, km = route km, s = semitones above sea level.
import {MV, at, bsearch, kickAt} from './data';
import {Scene, drawFigures, drawSky} from './scenery';
import {drawPlaces} from './places';

export const W = 1920, H = 1080;
export const PLAY_X = 690, SEA_Y = 690, K = 12, PX_S = 100; // px per semitone, px per second of music
export const RC: [number, number] = [960, 540];
export const R0 = 262, KR = 5.0; // ring: sea-level radius, px per semitone
export const STRIP = {y: 736, h: 172, lat0: 29.4, lat1: 30.6}; // y = resting position on land (see stripY)

/** where the satellite strip sits: just under sea level on land; when deep water is anywhere on screen (or about to
 *  enter from the right) it slides down to stay clear of the sea floor. Box-smoothed over ±2 s so it eases. */
const SY_MAX = 800;
const syCache = new Map<number, number>();
export function stripY(mv: MV, t: number) {
  const key = Math.round(t * 60);
  const hit = syCache.get(key);
  if (hit !== undefined) return hit;
  const P = mv.profile;
  const target = (tt: number) => {
    let mn = 0;
    for (let i = Math.max(0, bsearch(P.t, tt - 4.5)); i < P.t.length && P.t[i] <= tt + 13.5; i++) if (P.s[i] < mn) mn = P.s[i];
    return Math.min(SY_MAX, Math.max(STRIP.y, SEA_Y - mn * K + 30));
  };
  let acc = 0;
  for (let k = -8; k <= 8; k++) acc += target(t + k * 0.25);
  const y = acc / 17;
  syCache.set(key, y);
  return y;
}

export type View = {
  t: number; // release time now
  m: number; // 0 = straight profile, 1 = ring
  dark: number; // 0..1 (Qattara): everything but the line and playhead dims
  vis: number; // global fade of the whole view
  stripVis: number;
  zoom: number; // push-in around the playhead (summit)
  lineGain: number;
};

const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const mix = (a: number, b: number, u: number) => a + (b - a) * u;

const landRGB = (s: number): [number, number, number] => {
  const u = clamp01(s / 28);
  return [255, mix(176, 232, u), mix(64, 196, u)];
};
const seaRGB = (s: number): [number, number, number] => {
  const u = clamp01(-s / 18);
  return [mix(70, 30, u), mix(214, 70, u), mix(255, 200, u)];
};
export const colOf = (s: number) => (s >= 0 ? landRGB(s) : seaRGB(s));
const rgba = (c: [number, number, number], a: number) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a.toFixed(3)})`;

/** the frame of the bend: anchor, rotation, curvature, elevation scale, arc-length mapping */
export function frameOf(mv: MV, v: View) {
  const kmT = mv.meta.km_total;
  const kmNow = at(mv, 'km', v.t);
  const a = -Math.PI / 2 + (2 * Math.PI * kmNow) / kmT; // ring angle of the playhead
  const e = v.m;
  const eu = clamp01(e * 1.25); // arc-length mapping switches a bit earlier than the curl
  let beta = a + Math.PI / 2; // rotation that takes (1,0) to the ring tangent
  beta = ((beta + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
  const rot = beta * e;
  const ring: [number, number] = [RC[0] + R0 * Math.cos(a), RC[1] + R0 * Math.sin(a)];
  const A: [number, number] = [mix(PLAY_X, ring[0], e), mix(SEA_Y, ring[1], e)];
  const kappa = e / R0;
  const hs = mix(K, KR, e);
  const T: [number, number] = [Math.cos(rot), Math.sin(rot)];
  const N: [number, number] = [Math.sin(rot), -Math.cos(rot)]; // "up" (outward)
  const C = (2 * Math.PI * R0) / kmT; // px per km on the ring
  return {kmNow, a, eu, kappa, hs, T, N, A, C, kmT};
}

export type Frame = ReturnType<typeof frameOf>;

/** screen position of (t, km, s) */
export function place(F: Frame, v: View, t: number, km: number, s: number): [number, number] {
  let dk = km - F.kmNow;
  if (F.eu > 0) { // on the ring the far side wraps: keep the arc within one turn around the playhead
    if (dk > F.kmT / 2 && t < v.t) dk -= F.kmT;
  }
  const u = mix((t - v.t) * PX_S, dk * F.C, F.eu);
  const h = s * F.hs;
  let px: number, py: number, nx: number, ny: number;
  if (F.kappa < 1e-7) {
    px = u; py = 0; nx = 0; ny = 1;
  } else {
    const th = F.kappa * u;
    px = Math.sin(th) / F.kappa; py = (1 - Math.cos(th)) / F.kappa;
    nx = Math.sin(th); ny = Math.cos(th);
  }
  // local frame: x along T, "py" towards -N (inward), normal n = N*ny + T*nx
  const X = F.A[0] + F.T[0] * px - F.N[0] * py + h * (F.N[0] * ny + F.T[0] * nx);
  const Y = F.A[1] + F.T[1] * px - F.N[1] * py + h * (F.N[1] * ny + F.T[1] * nx);
  if (v.zoom !== 1) return [PLAY_X + (X - PLAY_X) * v.zoom, SEA_Y + (Y - SEA_Y) * v.zoom];
  return [X, Y];
}

type Imgs = {strip: HTMLImageElement[]; scene?: Scene | null; glow?: (key: string) => string} | null;

let off: HTMLCanvasElement | null = null;
let smooth: number[] | null = null;
let stripOff: HTMLCanvasElement | null = null;
const smoothOf = (a: number[]) => {
  if (smooth && smooth.length === a.length) return smooth;
  const w = [1, 4, 6, 4, 1];
  smooth = a.map((_, i) => {
    let s = 0, n = 0;
    for (let k = -2; k <= 2; k++) { const j = i + k; if (j >= 0 && j < a.length) { s += a[j] * w[k + 2]; n += w[k + 2]; } }
    return s / n;
  });
  return smooth;
};

/** mode: 'all' = the finished picture; 'base' = everything but the place names; 'labels' = only the place names
 *  (on transparent, for the layered DaVinci project) */
export function drawView(ctx: CanvasRenderingContext2D, mv: MV, v: View, dpr: number, imgs: Imgs, mode: 'all' | 'base' | 'labels' = 'all') {
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  if (v.vis <= 0) return;
  const F = frameOf(mv, v);
  const P = mv.profile;
  const n = P.t.length;
  if (mode === 'labels') {
    if (v.m < 0.5) {
      const SS = smoothOf(P.s);
      drawPlaces(ctx, mv, v, stripY(mv, v.t), (tt: number) => {
        const i = Math.max(0, Math.min(n - 1, bsearch(P.t, tt)));
        return place(F, v, tt, at(mv, 'km', tt), SS[i]);
      });
    }
    return;
  }
  const kick = kickAt(mv, v.t);
  const dim = 1 - 0.82 * v.dark;

  // which points to draw
  let i0 = 0, i1 = n - 1, stride = 1;
  if (v.m <= 0.001) {
    i0 = Math.max(0, bsearch(P.t, v.t - (PLAY_X + 60) / PX_S / v.zoom) - 1);
    i1 = Math.min(n - 1, bsearch(P.t, v.t + (W - PLAY_X + 60) / PX_S / v.zoom) + 1);
  } else stride = 2;

  // ---- regional line-art panorama, far behind everything
  if (imgs?.scene && imgs.glow) drawSky(ctx, mv, v, imgs.scene, imgs.glow);

  // ---- satellite strip (main canvas, not bloomed), straight mode only
  if (imgs && v.stripVis > 0 && v.m < 1) {
    drawStrip(ctx, mv, v, F, imgs.strip, i0, i1);
  }

  // ---- everything that glows goes to an offscreen layer first
  if (!off) off = document.createElement('canvas');
  if (off.width !== W * dpr) { off.width = W * dpr; off.height = H * dpr; }
  const g = off.getContext('2d')!;
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, W, H);
  g.lineJoin = 'round'; g.lineCap = 'round';

  const pts: [number, number][] = [];
  const sea: [number, number][] = [];
  const idx: number[] = [];
  const SS = smoothOf(P.s);
  for (let i = i0; i <= i1; i += stride) {
    pts.push(place(F, v, P.t[i], P.km[i], SS[i]));
    sea.push(place(F, v, P.t[i], P.km[i], 0));
    idx.push(i);
  }

  // fills go straight to the main canvas (no bloom): far ridge, land (warm), water (cool)
  const straight = v.m < 0.001;
  ctx.save();
  ctx.globalAlpha = v.vis;
  ctx.beginPath();
  for (let j = 0; j < idx.length; j++) {
    const i = idx[j];
    const [x, y] = place(F, v, P.t[i], P.km[i], Math.max(P.band[i], 0));
    j ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
  }
  for (let j = idx.length - 1; j >= 0; j--) ctx.lineTo(sea[j][0], sea[j][1]);
  ctx.closePath();
  ctx.fillStyle = `rgba(120,150,200,${(0.06 * dim).toFixed(3)})`;
  ctx.fill();
  const landFill = (played: boolean) => {
    const a = ((played ? 1 : 0.55) + 0.5 * kick) * dim;
    if (!straight) return `rgba(255,196,120,${(0.11 * a).toFixed(3)})`;
    const gr = ctx.createLinearGradient(0, SEA_Y - 380 * v.zoom, 0, SEA_Y);
    gr.addColorStop(0, `rgba(255,214,150,${(0.15 * a).toFixed(3)})`);
    gr.addColorStop(0.5, `rgba(255,170,90,${(0.05 * a).toFixed(3)})`);
    gr.addColorStop(1, `rgba(255,150,70,${(0.01 * a).toFixed(3)})`);
    return gr;
  };
  const seaFill = () => {
    if (!straight) return `rgba(40,110,220,${(0.16 * dim).toFixed(3)})`;
    const gr = ctx.createLinearGradient(0, SEA_Y, 0, SEA_Y + 200);
    gr.addColorStop(0, `rgba(60,150,240,${(0.05 * dim).toFixed(3)})`);
    gr.addColorStop(1, `rgba(30,80,210,${(0.30 * dim).toFixed(3)})`);
    return gr;
  };
  let j = 0;
  while (j < idx.length - 1) {
    const land = P.s[idx[j]] >= 0;
    let k = j;
    while (k < idx.length - 1 && (P.s[idx[k + 1]] >= 0) === land) k++;
    // split long land runs at the playhead so played / coming get their own brightness
    const cut = land ? idx.slice(j, k + 1).findIndex((i) => P.t[i] > v.t) : -1;
    const parts: [number, number, boolean][] = cut > 0 ? [[j, j + cut, true], [j + cut, k, false]] : [[j, k, land && P.t[idx[k]] <= v.t]];
    for (const [a0, a1, played] of parts) {
      ctx.beginPath();
      ctx.moveTo(pts[a0][0], pts[a0][1]);
      for (let q = a0 + 1; q <= a1; q++) ctx.lineTo(pts[q][0], pts[q][1]);
      for (let q = a1; q >= a0; q--) ctx.lineTo(sea[q][0], sea[q][1]); // back along the sea line, never a chord
      ctx.closePath();
      ctx.fillStyle = land ? landFill(played) : seaFill();
      ctx.fill();
    }
    j = k + 1;
  }
  ctx.restore();

  // regional figures and landmarks standing on the line (main + a touch of bloom while they pass)
  if (imgs?.scene && imgs.glow) {
    const lineY = (tt: number, onSea: boolean): [number, number] => {
      const i = Math.max(0, Math.min(n - 1, bsearch(P.t, tt)));
      return place(F, v, tt, at(mv, 'km', tt), onSea ? 0 : SS[i]);
    };
    drawFigures(ctx, g, mv, v, F, imgs.scene, imgs.glow, lineY);
  }

  // sea-level line: full width, faint
  g.beginPath();
  sea.forEach(([x, y], q) => (q ? g.lineTo(x, y) : g.moveTo(x, y)));
  g.strokeStyle = `rgba(150,185,230,${0.35 * dim})`;
  g.lineWidth = 1;
  g.stroke();

  // the terrain line, coloured by height; played part bright, coming part dimmer
  const CH = 6;
  for (let q = 0; q < idx.length - 1; q += CH) {
    const e = Math.min(idx.length - 1, q + CH);
    const s = P.s[idx[Math.min(idx.length - 1, q + (CH >> 1))]];
    const played = P.t[idx[e]] <= v.t;
    g.beginPath();
    g.moveTo(pts[q][0], pts[q][1]);
    for (let r = q + 1; r <= e; r++) g.lineTo(pts[r][0], pts[r][1]);
    g.strokeStyle = rgba(colOf(s), (played ? 0.95 : 0.42) * v.lineGain);
    g.lineWidth = played ? 2.4 : 1.6;
    g.stroke();
  }

  // ground glow on each kick, around the playhead
  if (kick > 0.02 && v.m < 0.95) {
    const [px, py] = place(F, v, v.t, F.kmNow, 0);
    const gr = g.createRadialGradient(px, py, 0, px, py, 420);
    gr.addColorStop(0, `rgba(255,200,140,${0.34 * kick * dim})`);
    gr.addColorStop(1, 'rgba(255,200,140,0)');
    g.save();
    g.translate(px, py); g.scale(1, 0.12); g.translate(-px, -py);
    g.fillStyle = gr;
    g.fillRect(px - 420, py - 420, 840, 840);
    g.restore();
  }

  // kick ripples spreading along the sea line from the playhead
  if (v.m < 0.95) {
    const [rx0, ry0] = place(F, v, v.t, F.kmNow, 0);
    for (const k of mv.audio.kicks) {
      const dk = v.t - k.t;
      if (dk < 0) break;
      if (dk > 0.9 || k.v < 0.4) continue;
      const rx = 24 + 520 * Math.pow(dk / 0.9, 0.6);
      g.beginPath();
      g.ellipse(rx0, ry0, rx, rx * 0.07, 0, 0, Math.PI * 2);
      g.strokeStyle = `rgba(255,225,190,${(0.5 * k.v * (1 - dk / 0.9) * (1 - v.m) * dim).toFixed(3)})`;
      g.lineWidth = 1.4;
      g.stroke();
    }
  }
  drawBorders(g, mv, v, F);
  drawNotes(g, mv, v, F, dim);

  // ---- bloom: two blurred copies added, then the sharp layer
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = v.vis;
  ctx.globalCompositeOperation = 'lighter';
  ctx.filter = `blur(${16 * dpr}px)`;
  ctx.drawImage(off, 0, 0);
  ctx.filter = `blur(${4 * dpr}px)`;
  ctx.globalAlpha = v.vis * 0.8;
  ctx.drawImage(off, 0, 0);
  ctx.filter = 'none';
  ctx.globalCompositeOperation = 'source-over';
  ctx.globalAlpha = v.vis;
  ctx.drawImage(off, 0, 0);
  ctx.restore();

  // place names along the line, dots on the satellite strip
  if (v.m < 0.5 && mode === 'all') {
    drawPlaces(ctx, mv, v, stripY(mv, v.t), (tt: number) => {
      const i = Math.max(0, Math.min(n - 1, bsearch(P.t, tt)));
      return place(F, v, tt, at(mv, 'km', tt), SS[i]);
    });
  }

  drawPlayhead(ctx, mv, v, F, kick);
}

function drawNotes(g: CanvasRenderingContext2D, mv: MV, v: View, F: Frame, dim: number) {
  const lo = v.m < 0.001 ? v.t - (PLAY_X + 40) / PX_S / v.zoom : -1e9;
  const hi = v.m < 0.001 ? v.t + (W - PLAY_X + 40) / PX_S / v.zoom : 1e9;
  const bar = v.m < 0.5;
  // heterophony threads
  for (const h of mv.het) {
    if (h.t + h.d < lo || h.t > hi) continue;
    const kmA = at(mv, 'km', h.t), kmB = at(mv, 'km', h.t + h.d);
    const [x0, y0] = place(F, v, h.t, kmA, h.semi);
    const [x1, y1] = place(F, v, h.t + h.d, kmB, h.semi);
    const act = v.t >= h.t && v.t < h.t + h.d;
    g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1);
    g.strokeStyle = `rgba(120,225,235,${(act ? 0.75 : h.t < v.t ? 0.32 : 0.16) * dim})`;
    g.lineWidth = act ? 1.8 : 1.1;
    g.stroke();
  }
  for (let ni = 0; ni < mv.notes.length; ni++) {
    const nt = mv.notes[ni];
    if (nt.t + nt.d < lo - 2 || nt.t > hi) continue;
    const kmA = at(mv, 'km', nt.t), kmB = at(mv, 'km', nt.t + nt.d);
    const [x0, y0] = place(F, v, nt.t, kmA, nt.semi);
    const [x1, y1] = place(F, v, nt.t + nt.d, kmB, nt.semi);
    const dt = v.t - nt.t;
    const act = dt >= 0 && dt < nt.d;
    const played = dt >= nt.d;
    const c = colOf(nt.semi - 5 >= -5 && nt.elev >= 0 ? nt.semi : -6);
    let a: number;
    if (act) a = 1;
    else if (played) a = (0.35 + 0.45 * Math.exp(-(dt - nt.d) / 6)) * dim;
    else a = 0.26 * dim;
    g.strokeStyle = act ? 'rgba(255,255,255,1)' : played ? rgba(c, a) : `rgba(235,240,255,${a})`;
    g.lineWidth = act ? 6 : bar ? 4 : 3.2;
    g.beginPath();
    if (bar) { g.moveTo(x0 + 1.5, y0); g.lineTo(Math.max(x0 + 1.6, x1 - 1.5), y1); }
    else { g.moveTo(x0, y0); g.lineTo(x0 + 0.1, y0 + 0.1); }
    g.stroke();
    // a few sparks fly off when a note starts (gravity pulls them back down)
    if (dt >= 0 && dt < 1.1 && v.m < 0.6) {
      const pc = colOf(nt.elev >= 0 ? Math.max(nt.semi, 2) : -8);
      for (let k = 0; k < 7; k++) {
        const h1 = Math.sin((ni * 7 + k) * 91.7) * 4375.85, r1 = h1 - Math.floor(h1);
        const h2 = Math.sin((ni * 7 + k) * 37.3) * 2375.17, r2 = h2 - Math.floor(h2);
        const ang = -Math.PI / 2 + (r1 - 0.5) * 2.2;
        const sp = 70 + 150 * r2;
        const px = x0 + Math.cos(ang) * sp * dt, py = y0 + Math.sin(ang) * sp * dt + 0.5 * 190 * dt * dt;
        const fa = Math.pow(1 - dt / 1.1, 2) * (1 - v.m / 0.6);
        g.fillStyle = rgba(pc, fa);
        g.beginPath(); g.arc(px, py, 1.1 + 1.4 * (1 - dt), 0, Math.PI * 2); g.fill();
      }
    }
    // ring when a note starts
    if (dt >= 0 && dt < 0.6) {
      const u = dt / 0.6;
      g.beginPath();
      g.arc(x0, y0, 6 + 46 * Math.pow(u, 0.6), 0, Math.PI * 2);
      g.strokeStyle = `rgba(255,245,225,${0.8 * (1 - u) * (1 - u)})`;
      g.lineWidth = 1.6;
      g.stroke();
      g.beginPath();
      g.arc(x0, y0, 4.5 * (1 - u) + 1.5, 0, Math.PI * 2);
      g.fillStyle = `rgba(255,255,255,${1 - u})`;
      g.fill();
    }
  }
}

function drawPlayhead(ctx: CanvasRenderingContext2D, mv: MV, v: View, F: Frame, kick: number) {
  const s = at(mv, 's', v.t);
  const [px, py] = place(F, v, v.t, F.kmNow, s);
  ctx.save();
  ctx.globalAlpha = v.vis;
  if (v.m < 0.98) {
    const a = 1 - v.m;
    // beam
    const top = 250, bot = stripY(mv, v.t) + STRIP.h + 14;
    const gx = ctx.createLinearGradient(PLAY_X - 26, 0, PLAY_X + 26, 0);
    gx.addColorStop(0, 'rgba(180,210,255,0)');
    gx.addColorStop(0.5, `rgba(190,215,255,${(0.07 + 0.05 * kick) * a})`);
    gx.addColorStop(1, 'rgba(180,210,255,0)');
    ctx.fillStyle = gx;
    ctx.fillRect(PLAY_X - 26, top, 52, bot - top);
    const gy = ctx.createLinearGradient(0, top, 0, bot);
    gy.addColorStop(0, 'rgba(230,240,255,0)');
    gy.addColorStop(0.15, `rgba(230,240,255,${0.55 * a})`);
    gy.addColorStop(0.85, `rgba(230,240,255,${0.55 * a})`);
    gy.addColorStop(1, 'rgba(230,240,255,0)');
    ctx.fillStyle = gy;
    ctx.fillRect(PLAY_X - 0.75, top, 1.5, bot - top);
  }
  // the point where the line meets the playhead
  const gr = ctx.createRadialGradient(px, py, 0, px, py, 34);
  gr.addColorStop(0, `rgba(255,250,235,${0.9})`);
  gr.addColorStop(0.25, `rgba(255,220,170,${0.45 + 0.3 * kick})`);
  gr.addColorStop(1, 'rgba(255,220,170,0)');
  ctx.fillStyle = gr;
  ctx.beginPath(); ctx.arc(px, py, 34, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#fff';
  ctx.beginPath(); ctx.arc(px, py, 3.6, 0, Math.PI * 2); ctx.fill();
  ctx.restore();
}

/** satellite strip: south-up so that west is to the right, like the profile (we look south at the line) */
function drawStrip(ctx: CanvasRenderingContext2D, mv: MV, v: View, F: Frame, pieces: HTMLImageElement[], i0: number, i1: number) {
  const P = mv.profile;
  const PPD = 240, PW = 14400; // source px per degree, piece width
  const a = v.stripVis * (1 - v.m) * (1 - 0.7 * v.dark);
  if (a <= 0 || !pieces.length) return;
  const ph = pieces[0].naturalHeight;
  // draw the chunks at full opacity on their own layer (no seams), then put the layer down at alpha a
  const dpr = ctx.getTransform().a;
  if (!stripOff) stripOff = document.createElement('canvas');
  if (stripOff.width !== W * dpr) { stripOff.width = W * dpr; stripOff.height = (STRIP.h + 4) * dpr; }
  const sc = stripOff.getContext('2d')!;
  sc.setTransform(dpr, 0, 0, dpr, 0, 0);
  sc.clearRect(0, 0, W, STRIP.h + 4);
  const y = stripY(mv, v.t), h = STRIP.h;
  const step = 5;
  for (let i = i0; i < i1; i += step) {
    const e = Math.min(i1, i + step);
    const xa = PLAY_X + (P.t[i] - v.t) * PX_S, xb = PLAY_X + (P.t[e] - v.t) * PX_S;
    const sxA = (180 - P.lon[i]) * PPD, sxB = (180 - P.lon[e]) * PPD;
    const s0 = ((sxA % 86400) + 86400) % 86400;
    let sw = sxB - sxA;
    if (sw < -43200) sw += 86400;
    const pi = Math.min(5, Math.floor(s0 / PW));
    const lx = s0 - pi * PW;
    const w = Math.min(sw, PW - lx);
    if (w <= 0) continue;
    sc.drawImage(pieces[pi], lx, 0, w, ph, xa, 2, xb - xa + 0.6, h);
  }
  // the part still to come is dimmer
  sc.globalAlpha = 0.5;
  sc.fillStyle = 'rgb(4,6,11)';
  sc.fillRect(PLAY_X, 0, W - PLAY_X, h + 4);
  sc.globalAlpha = 1;
  ctx.save();
  ctx.globalAlpha = a;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.drawImage(stripOff, 0, (y - 2) * dpr);
  ctx.restore();
  ctx.save();
  // soft edges
  ctx.globalAlpha = 1;
  const fade = (x0: number, x1: number, rev: boolean) => {
    const gr = ctx.createLinearGradient(x0, 0, x1, 0);
    gr.addColorStop(rev ? 1 : 0, 'rgba(5,8,15,1)');
    gr.addColorStop(rev ? 0 : 1, 'rgba(5,8,15,0)');
    ctx.fillStyle = gr;
    ctx.fillRect(x0, y - 1, x1 - x0, h + 2);
  };
  ctx.globalAlpha = a;
  fade(0, 220, false);
  fade(W - 260, W, true);
  ctx.restore();
}

/** at each border the land motif (6 notes) lights up as a small constellation above the crossing, then drifts away */
function drawBorders(g: CanvasRenderingContext2D, mv: MV, v: View, F: Frame) {
  if (v.m > 0.5) return;
  const fade = 1 - v.m * 2;
  const sem = mv.motif.semis;
  const smin = Math.min(...sem), smax = Math.max(...sem);
  for (const b of mv.borders) {
    const age = v.t - b.t;
    if (age < 0 || age > 9) continue;
    const a = Math.min(1, age / 0.4) * (age > 5 ? Math.max(0, 1 - (age - 5) / 4) : 1) * fade;
    const [bx, by] = place(F, v, b.t, at(mv, 'km', b.t), 0);
    if (bx < -200 || bx > W + 200) continue;
    // light curtain at the crossing
    const lg = g.createLinearGradient(0, 300, 0, by);
    lg.addColorStop(0, 'rgba(200,220,255,0)');
    lg.addColorStop(1, `rgba(220,230,255,${0.22 * a})`);
    g.fillStyle = lg;
    g.fillRect(bx - 1, 300, 2, by - 300);
    // the six motif notes as stars, drawn one by one with connecting lines
    const drift = Math.min(age, 5) * 6; // stays by the playhead, drifting slightly
    const pts = sem.map((s, i) => [PLAY_X + 80 + i * 52 - drift, 372 - ((s - smin) / Math.max(1, smax - smin)) * 96] as [number, number]);
    g.strokeStyle = `rgba(220,230,255,${0.45 * a})`;
    g.lineWidth = 1;
    g.beginPath();
    pts.forEach(([x, y], i) => {
      const ai = Math.min(1, Math.max(0, (age - i * 0.16) / 0.25));
      if (ai <= 0) return;
      if (i === 0) g.moveTo(x, y);
      else { const [px, py] = pts[i - 1]; g.lineTo(px + (x - px) * ai, py + (y - py) * ai); }
    });
    g.stroke();
    pts.forEach(([x, y], i) => {
      const ai = Math.min(1, Math.max(0, (age - i * 0.16) / 0.2)) * a;
      if (ai <= 0) return;
      const tw = 0.75 + 0.25 * Math.sin(v.t * 3 + i * 2);
      g.fillStyle = `rgba(255,250,235,${ai * tw})`;
      g.beginPath(); g.arc(x, y, 2.6, 0, Math.PI * 2); g.fill();
      g.fillStyle = `rgba(200,220,255,${0.25 * ai})`;
      g.beginPath(); g.arc(x, y, 7, 0, Math.PI * 2); g.fill();
    });
  }
}
