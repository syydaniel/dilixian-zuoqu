// Regional scenery: line-art panoramas behind the profile and line-art figures/landmarks standing on the terrain line
// at their longitude. Art is white line work on alpha (public/lat30/scene/*.png, made by 作曲/../区域插画/prep.py),
// tinted per region here. public/lat30/scene/manifest.json lists what goes where.
import {useEffect, useState} from 'react';
import {continueRender, delayRender, staticFile} from 'remotion';
import {MV, bsearch} from './data';
import type {Frame, View} from './draw';

const W = 1920, PLAY_X = 690, SEA_Y = 690;

export type SceneItem = {file: string; region: string; lon: number; h: number; dy?: number; flip?: boolean; at?: 'sea'};
/** a panorama shown while the route is in `region` (optionally only between lon0 and lon1) */
export type SkyItem = {file: string; region: string; lon0?: number; lon1?: number; y?: number; w?: number; a?: number};
export type Manifest = {skies: SkyItem[]; items: SceneItem[]};
export type Scene = {man: Manifest; img: Record<string, HTMLImageElement>};

let cache: Scene | null = null;
export function useScene() {
  const [d, setD] = useState<Scene | null>(cache);
  const [h] = useState(() => (cache ? null : delayRender('scene')));
  useEffect(() => {
    if (cache) return;
    (async () => {
      const man: Manifest = await fetch(staticFile('lat30/scene/manifest.json')).then((r) => r.json());
      const files = new Set([...man.skies.map((s) => s.file), ...man.items.map((i) => i.file)]);
      const img: Record<string, HTMLImageElement> = {};
      await Promise.all([...files].map((f) => new Promise<void>((res) => {
        const im = new Image();
        im.onload = () => res(); im.onerror = () => res();
        im.src = staticFile(`lat30/scene/${f}`);
        img[f] = im;
      })));
      cache = {man, img}; setD(cache);
      if (h !== null) continueRender(h);
    })();
  }, [h]);
  return d;
}

// tinted copies, cached per file + colour
const tinted = new Map<string, HTMLCanvasElement>();
function tint(im: HTMLImageElement, rgb: string, key: string) {
  const k = key + '|' + rgb;
  let c = tinted.get(k);
  if (c) return c;
  c = document.createElement('canvas');
  c.width = im.naturalWidth; c.height = im.naturalHeight;
  const g = c.getContext('2d')!;
  g.drawImage(im, 0, 0);
  g.globalCompositeOperation = 'source-in';
  g.fillStyle = `rgb(${rgb})`;
  g.fillRect(0, 0, c.width, c.height);
  tinted.set(k, c);
  return c;
}

const clamp01 = (x: number) => Math.max(0, Math.min(1, x));

/** release time at which the route crosses `lon` inside `region` (land runs westward, lon decreasing) */
const itemT = new Map<string, number>();
function timeOf(mv: MV, it: {file: string; region: string; lon: number}) {
  const k = it.file + it.region + it.lon;
  const hit = itemT.get(k);
  if (hit !== undefined) return hit;
  const r = mv.regions.find((x) => x.key === it.region)!;
  const P = mv.profile;
  let best = r.t0, bd = 1e9;
  for (let i = bsearch(P.t, r.t0); i < P.t.length && P.t[i] <= r.t1; i++) {
    const d = Math.abs(P.lon[i] - it.lon);
    if (d < bd) { bd = d; best = P.t[i]; }
  }
  itemT.set(k, best);
  return best;
}

/** panoramas behind everything: each has a time window (its region, or a lon range inside it), fades in/out over
 *  ~2.5 s at the edges so neighbours crossfade, and drifts slowly left across its window (parallax) */
export function drawSky(ctx: CanvasRenderingContext2D, mv: MV, v: View, sc: Scene, glow: (key: string) => string) {
  if (v.m >= 1) return;
  for (const s of sc.man.skies) {
    const r = mv.regions.find((x) => x.key === s.region);
    if (!r) continue;
    const t0 = s.lon0 !== undefined ? timeOf(mv, {file: s.file, region: s.region, lon: s.lon0}) : r.t0;
    const t1 = s.lon1 !== undefined ? timeOf(mv, {file: s.file, region: s.region, lon: s.lon1}) : r.t1;
    if (v.t < t0 - 1.5 || v.t > t1 + 1.5) continue;
    const im = sc.img[s.file];
    if (!im || !im.naturalWidth) continue;
    const w = s.w ?? 2200;
    const h = (w * im.naturalHeight) / im.naturalWidth;
    const p = clamp01((v.t - t0) / Math.max(1, t1 - t0));
    const x = -40 - (w - W + 40) * p;
    const yb = s.y ?? SEA_Y + 20;
    const win = clamp01((v.t - t0 + 1.25) / 2.5) * clamp01((t1 - v.t + 1.25) / 2.5);
    const a = (s.a ?? 0.24) * win * (1 - v.m) * v.vis * (1 - 0.8 * v.dark);
    if (a <= 0.002) continue;
    ctx.save();
    ctx.globalAlpha = a;
    ctx.globalCompositeOperation = 'lighter';
    ctx.drawImage(tint(im, glow(r.key), s.file), x, yb - h, w, h);
    ctx.restore();
  }
}

/** figures standing on the terrain line at their longitude: dim before, lit while passing, settle after */
export function drawFigures(main: CanvasRenderingContext2D, bloom: CanvasRenderingContext2D, mv: MV, v: View, F: Frame,
  sc: Scene, glow: (key: string) => string, lineY: (t: number, sea: boolean) => [number, number]) {
  if (v.m >= 0.6) return;
  const fade = clamp01(1 - v.m / 0.6) * v.vis * (1 - 0.8 * v.dark);
  for (const it of sc.man.items) {
    const im = sc.img[it.file];
    if (!im || !im.naturalWidth) continue;
    const tf = timeOf(mv, it);
    const dt = tf - v.t; // seconds until it reaches the playhead
    if (dt > (W - PLAY_X + 200) / 100 || dt < -(PLAY_X + 200) / 100) continue;
    const [x, y] = lineY(tf, it.at === 'sea');
    const h = it.h * v.zoom;
    const w = (h * im.naturalWidth) / im.naturalHeight;
    // rise in as it enters from the right, brighten at the playhead, then hold softer
    const enter = clamp01((W + 60 - x) / 260);
    const pass = Math.exp(-((dt / 0.9) ** 2));
    const a = fade * enter * (dt > 0 ? 0.5 : 0.7) + fade * 0.3 * pass;
    const lift = (1 - enter) * 24;
    const yb = y - 3 + (it.dy ?? 0) + lift;
    const c = tint(im, glow(it.region), it.file);
    for (const [g, k] of [[main, 1], [bloom, 0.12 + 0.3 * pass]] as const) {
      g.save();
      g.globalAlpha = a * k;
      if (it.flip) { g.translate(x, 0); g.scale(-1, 1); g.translate(-x, 0); }
      g.drawImage(c, x - w / 2, yb - h, w, h);
      g.restore();
    }
  }
}

