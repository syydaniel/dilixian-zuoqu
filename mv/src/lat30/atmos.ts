// Per-region sky and atmosphere, drawn behind the profile. Each region has its own palette and one or two moving
// effects (mist, snow, embers, heat haze, sand, stars, light shafts and bubbles, fireflies, a low sun). Regions
// crossfade over 2.5 s. Everything is a pure function of time (deterministic per frame).
import {SEA_Y, W, H} from './draw';

const hash = (n: number) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };

type Sky = {top: string; hor: string; bot: string; glow: string; gx: number};
export const SKY: Record<string, Sky> = {
  intro: {top: '#03060c', hor: '#07141f', bot: '#03050a', glow: '60,140,190', gx: 0.62},
  east_asia: {top: '#040a12', hor: '#0c222d', bot: '#03060b', glow: '90,170,190', gx: 0.62},
  south_asia: {top: '#06051a', hor: '#1f173b', bot: '#05050d', glow: '150,120,240', gx: 0.55},
  iran_plateau: {top: '#0a0710', hor: '#2b1c0e', bot: '#07050a', glow: '240,170,90', gx: 0.7},
  west_asia: {top: '#0c0807', hor: '#351e0d', bot: '#080504', glow: '255,170,80', gx: 0.66},
  nile_libya: {top: '#0b0706', hor: '#42260c', bot: '#080504', glow: '255,160,70', gx: 0.78},
  maghreb: {top: '#03040f', hor: '#2a1612', bot: '#050408', glow: '230,110,80', gx: 0.6},
  ocean_atl: {top: '#020a18', hor: '#07223f', bot: '#010612', glow: '70,160,255', gx: 0.5},
  gulf_coast: {top: '#050a08', hor: '#16261b', bot: '#040605', glow: '170,220,120', gx: 0.62},
  mexico: {top: '#0d0607', hor: '#431910', bot: '#080404', glow: '255,110,70', gx: 0.74},
  ocean_pac: {top: '#02040c', hor: '#07162e', bot: '#01030a', glow: '80,140,255', gx: 0.5},
  coda: {top: '#060a12', hor: '#1f2430', bot: '#04060b', glow: '255,200,170', gx: 0.7},
};
const FX: Record<string, string[]> = {
  intro: ['mist'], east_asia: ['mist'], south_asia: ['snow', 'curtain'], iran_plateau: ['embers'], west_asia: ['haze', 'sand'],
  nile_libya: ['sun', 'haze', 'sand'], maghreb: ['stars', 'embers'], ocean_atl: ['shafts', 'bubbles'], gulf_coast: ['fireflies', 'mist'],
  mexico: ['sun', 'dust'], ocean_pac: ['stars', 'shafts'], coda: ['mist', 'dawn'],
};

const hexRGB = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const mixHex = (a: string, b: string, u: number) => {
  const A = hexRGB(a), B = hexRGB(b);
  return `rgb(${A.map((x, i) => Math.round(x + (B[i] - x) * u)).join(',')})`;
};

export function drawAtmos(ctx: CanvasRenderingContext2D, dpr: number, t: number, w: [string, number][], kick: number, m: number, appear: number) {
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = 'source-over';
  ctx.fillStyle = '#04060b';
  ctx.fillRect(0, 0, W, H);
  if (appear <= 0) return;
  ctx.globalAlpha = appear;
  // sky: blend palettes of the regions in play
  const [k0, w0] = w[0];
  const s0 = SKY[k0] ?? SKY.east_asia;
  const s1 = w[1] ? SKY[w[1][0]] ?? s0 : s0;
  const u = w[1] ? w[1][1] : 0;
  const hy = SEA_Y + (540 - SEA_Y) * m; // horizon moves to centre for the ring
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, mixHex(s0.top, s1.top, u));
  g.addColorStop(Math.max(0.05, (hy - 40) / H), mixHex(s0.hor, s1.hor, u));
  g.addColorStop(Math.min(0.98, (hy + 160) / H), mixHex(s0.bot, s1.bot, u));
  g.addColorStop(1, '#030409');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  // horizon glow, breathing a little with the kicks
  for (const [k, wk] of w) {
    const s = SKY[k] ?? s0;
    const gx = (s.gx + (0.5 - s.gx) * m) * W;
    const r = 760 + 60 * Math.sin(t * 0.4);
    const rg = ctx.createRadialGradient(gx, hy, 0, gx, hy, r);
    rg.addColorStop(0, `rgba(${s.glow},${(0.15 + 0.07 * kick) * wk})`);
    rg.addColorStop(1, `rgba(${s.glow},0)`);
    ctx.save();
    ctx.translate(gx, hy); ctx.scale(1, 0.42); ctx.translate(-gx, -hy);
    ctx.fillStyle = rg;
    ctx.fillRect(gx - r, hy - r, 2 * r, 2 * r);
    ctx.restore();
  }
  // effects
  for (const [k, wk] of w) for (const fx of FX[k] ?? []) {
    ctx.save();
    ctx.globalAlpha = appear * wk;
    EFFECTS[fx]?.(ctx, t, kick, m, hy, SKY[k] ?? s0);
    ctx.restore();
  }
}

type Fx = (c: CanvasRenderingContext2D, t: number, kick: number, m: number, hy: number, s: Sky) => void;
const EFFECTS: Record<string, Fx> = {
  // drifting mist banks (ink-wash feel)
  mist: (c, t, kick, m, hy) => {
    for (let i = 0; i < 9; i++) {
      const sp = 8 + 14 * hash(i + 1);
      const x = ((hash(i) * (W + 1200) + t * sp) % (W + 1200)) - 600;
      const y = hy - 60 - 300 * hash(i + 7) + 20 * Math.sin(t * 0.2 + i);
      const rx = 380 + 260 * hash(i + 3), ry = 26 + 30 * hash(i + 4);
      const rg = c.createRadialGradient(x, y, 0, x, y, rx);
      rg.addColorStop(0, `rgba(190,220,230,${0.07 + 0.03 * kick})`);
      rg.addColorStop(1, 'rgba(190,220,230,0)');
      c.save(); c.translate(x, y); c.scale(1, ry / rx); c.translate(-x, -y);
      c.fillStyle = rg; c.fillRect(x - rx, y - rx, 2 * rx, 2 * rx); c.restore();
    }
  },
  // snow falling slantwise
  snow: (c, t) => {
    c.fillStyle = 'rgba(235,240,255,0.75)';
    for (let i = 0; i < 170; i++) {
      const sp = 30 + 50 * hash(i + 2);
      const y = ((hash(i + 5) * H + t * sp) % (H + 40)) - 20;
      const x = ((hash(i) * W - t * sp * 0.45 + 18 * Math.sin(t * 0.8 + i)) % W + W) % W;
      const r = 0.6 + 1.8 * hash(i + 9);
      c.globalAlpha *= 1; c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fill();
    }
  },
  // slow vertical light curtains high in the sky
  curtain: (c, t, kick) => {
    for (let i = 0; i < 5; i++) {
      const x = W * (0.15 + 0.18 * i) + 80 * Math.sin(t * 0.15 + i * 1.7);
      const wdt = 120 + 80 * hash(i);
      const lg = c.createLinearGradient(x - wdt, 0, x + wdt, 0);
      const a = 0.05 + 0.03 * Math.sin(t * 0.5 + i) + 0.03 * kick;
      lg.addColorStop(0, 'rgba(160,130,255,0)'); lg.addColorStop(0.5, `rgba(170,140,255,${a})`); lg.addColorStop(1, 'rgba(160,130,255,0)');
      c.fillStyle = lg; c.fillRect(x - wdt, 0, 2 * wdt, 420);
    }
  },
  // golden embers rising
  embers: (c, t, kick) => {
    for (let i = 0; i < 110; i++) {
      const sp = 12 + 26 * hash(i + 3);
      const y = H - ((hash(i + 1) * H + t * sp) % H);
      const x = hash(i) * W + 30 * Math.sin(t * 0.6 + i * 2.3);
      const fl = 0.4 + 0.6 * Math.abs(Math.sin(t * (1 + 2 * hash(i)) + i));
      c.fillStyle = `rgba(255,${180 + 40 * hash(i + 8)},110,${(0.35 + 0.3 * kick) * fl})`;
      c.beginPath(); c.arc(x, y, 0.8 + 1.6 * hash(i + 6), 0, Math.PI * 2); c.fill();
    }
  },
  // heat haze: thin wavering bright lines near the horizon
  haze: (c, t, _k, _m, hy) => {
    c.lineWidth = 1;
    for (let i = 0; i < 14; i++) {
      const y0 = hy - 20 - i * 9;
      c.strokeStyle = `rgba(255,220,170,${0.05 * (1 - i / 14)})`;
      c.beginPath();
      for (let x = 0; x <= W; x += 24) {
        const y = y0 + 3 * Math.sin(x * 0.012 + t * (1.5 + i * 0.2) + i);
        x ? c.lineTo(x, y) : c.moveTo(x, y);
      }
      c.stroke();
    }
  },
  // sand streaks blown to the left, gusting on kicks
  sand: (c, t, kick, _m, hy) => {
    for (let i = 0; i < 70; i++) {
      const sp = 220 + 420 * hash(i + 2);
      const x = W - (((hash(i) * (W + 400)) + t * sp) % (W + 400)) + 200;
      const y = hy - 260 * hash(i + 5) + 140;
      const len = 30 + 90 * hash(i + 7);
      c.strokeStyle = `rgba(240,200,150,${(0.08 + 0.12 * kick) * hash(i + 9)})`;
      c.lineWidth = 1;
      c.beginPath(); c.moveTo(x, y); c.lineTo(x + len, y + 2); c.stroke();
    }
  },
  // a low sun sitting on the horizon
  sun: (c, t, kick, m, hy, s) => {
    const x = W * (s.gx + (0.5 - s.gx) * m), y = hy - 30 + 6 * Math.sin(t * 0.1);
    const r = 95;
    const rg = c.createRadialGradient(x, y, 0, x, y, r * 4);
    rg.addColorStop(0, `rgba(255,220,170,${0.55 + 0.1 * kick})`);
    rg.addColorStop(0.22, `rgba(${s.glow},0.35)`);
    rg.addColorStop(1, `rgba(${s.glow},0)`);
    c.fillStyle = rg; c.fillRect(x - r * 4, y - r * 4, r * 8, r * 8);
    c.fillStyle = 'rgba(255,235,205,0.55)';
    c.beginPath(); c.arc(x, y, r * 0.55, Math.PI, 0); c.fill(); // half disc above the horizon line
  },
  // dust motes for the Mexican plateau
  dust: (c, t, kick) => {
    for (let i = 0; i < 120; i++) {
      const x = ((hash(i) * W - t * (10 + 30 * hash(i + 1))) % W + W) % W;
      const y = 120 + hash(i + 3) * 620 + 10 * Math.sin(t + i);
      c.fillStyle = `rgba(255,190,150,${(0.12 + 0.15 * kick) * (0.4 + 0.6 * hash(i + 4))})`;
      c.beginPath(); c.arc(x, y, 0.7 + 1.5 * hash(i + 5), 0, Math.PI * 2); c.fill();
    }
  },
  // twinkling stars
  stars: (c, t, _k, m, hy) => {
    for (let i = 0; i < 360; i++) {
      const x = hash(i) * W, y = hash(i + 11) * (m > 0.5 ? H : hy - 40);
      const tw = 0.5 + 0.5 * Math.sin(t * (0.8 + 2.5 * hash(i + 2)) + i * 3.1);
      const b = Math.pow(hash(i + 4), 3);
      c.fillStyle = `rgba(225,232,255,${(0.15 + 0.75 * b) * (0.45 + 0.55 * tw)})`;
      c.beginPath(); c.arc(x, y, 0.5 + 1.4 * b, 0, Math.PI * 2); c.fill();
    }
  },
  // light shafts from the surface, swaying
  shafts: (c, t, kick) => {
    for (let i = 0; i < 7; i++) {
      const x = W * (0.08 + 0.14 * i) + 60 * Math.sin(t * 0.25 + i);
      const lean = 260 + 80 * Math.sin(t * 0.18 + i * 2);
      const a = 0.05 + 0.03 * Math.sin(t * 0.7 + i * 1.3) + 0.03 * kick;
      const lg = c.createLinearGradient(0, 0, 0, H);
      lg.addColorStop(0, `rgba(140,200,255,${a})`); lg.addColorStop(0.8, 'rgba(140,200,255,0)');
      c.fillStyle = lg;
      c.beginPath(); c.moveTo(x - 30, 0); c.lineTo(x + 40, 0); c.lineTo(x + lean + 120, H); c.lineTo(x + lean - 60, H); c.closePath(); c.fill();
    }
  },
  // bubbles rising
  bubbles: (c, t) => {
    c.lineWidth = 1;
    for (let i = 0; i < 60; i++) {
      const sp = 30 + 60 * hash(i + 2);
      const y = H - ((hash(i + 1) * H + t * sp) % H);
      const x = hash(i) * W + 12 * Math.sin(t * 2 + i);
      c.strokeStyle = `rgba(170,215,255,${0.18 + 0.2 * hash(i + 3)})`;
      c.beginPath(); c.arc(x, y, 1.5 + 3 * hash(i + 4), 0, Math.PI * 2); c.stroke();
    }
  },
  // fireflies wandering and blinking
  fireflies: (c, t, kick) => {
    for (let i = 0; i < 46; i++) {
      const x = hash(i) * W + 60 * Math.sin(t * (0.3 + 0.4 * hash(i + 1)) + i);
      const y = 200 + hash(i + 2) * 560 + 40 * Math.sin(t * (0.25 + 0.3 * hash(i + 3)) + i * 2);
      const bl = Math.max(0, Math.sin(t * (1.2 + hash(i + 4)) + i * 5)) ** 3 + 0.4 * kick;
      const rg = c.createRadialGradient(x, y, 0, x, y, 14);
      rg.addColorStop(0, `rgba(220,255,140,${0.8 * bl})`); rg.addColorStop(1, 'rgba(220,255,140,0)');
      c.fillStyle = rg; c.fillRect(x - 14, y - 14, 28, 28);
    }
  },
  // dawn: a warm band rising behind the coast
  dawn: (c, t, _k, _m, hy) => {
    const lg = c.createLinearGradient(0, hy - 380, 0, hy);
    lg.addColorStop(0, 'rgba(255,190,150,0)'); lg.addColorStop(1, `rgba(255,200,160,${0.10 + 0.04 * Math.sin(t)})`);
    c.fillStyle = lg; c.fillRect(0, hy - 380, W, 380);
  },
};
