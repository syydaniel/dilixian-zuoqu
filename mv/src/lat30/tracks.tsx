// Track panel: the instruments of the current region as DAW-like lanes. Each lane is that stem's real level
// (tracks.json from 作曲/export_tracks.py), scrolling under a small playhead like the main view: past bright, coming dim.
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {continueRender, delayRender, staticFile} from 'remotion';
import {F} from '../lib/fonts';

type Track = {id: string; zh: string; role: 'lead' | 'mel' | 'pad' | 'low' | 'color' | 'perc'; env: number[]};
type TReg = {key: string; t0: number; t1: number; hz: number; tracks: Track[]};
let cache: TReg[] | null = null;

export function useTracks() {
  const [d, setD] = useState<TReg[] | null>(cache);
  const [h] = useState(() => (cache ? null : delayRender('tracks')));
  useEffect(() => {
    if (cache) return;
    fetch(staticFile('lat30/tracks.json')).then((r) => r.json()).then((j) => {
      cache = j.regions; setD(cache);
      if (h !== null) continueRender(h);
    });
  }, [h]);
  return d;
}

export const ROLE: Record<Track['role'], [string, string]> = {
  lead: ['255,210,122', '领奏'], mel: ['120,225,235', '旋律'], pad: ['170,160,255', '铺底'],
  low: ['90,150,255', '低音'], color: ['235,240,255', '点缀'], perc: ['255,140,100', '打击'],
};

export const PANEL = {x: 52, y: 262, nameW: 118, laneW: 236, rowH: 23, past: 2.6, ahead: 1.4};

const level = (tr: Track, r: TReg, t: number) => {
  const x = (t - r.t0) * r.hz;
  const i = Math.floor(x);
  if (i < 0 || i >= tr.env.length - 1) return 0;
  return (tr.env[i] + (tr.env[i + 1] - tr.env[i]) * (x - i)) / 99;
};

/** which region's lanes are up at t (switch at each region start), and how far into the switch we are */
const pick = (regs: TReg[], t: number) => {
  let k = 0;
  for (let i = 0; i < regs.length; i++) if (t >= regs[i].t0) k = i;
  return {cur: regs[k], prev: k > 0 ? regs[k - 1] : null, age: t - regs[k].t0};
};

export const TrackPanel: React.FC<{t: number; vis: number}> = ({t, vis}) => {
  const regs = useTracks();
  const ref = useRef<HTMLCanvasElement>(null);
  const dpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1;
  const {x: X0, nameW, laneW, rowH, past, ahead} = PANEL;
  const Wc = nameW + laneW + 60, Hc = 16 * rowH + 40;
  useLayoutEffect(() => {
    const c = ref.current;
    if (!c || !regs) return;
    const g = c.getContext('2d')!;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, Wc, Hc);
    const {cur, prev, age} = pick(regs, t);
    // previous region's rows fade out over 0.5 s, new rows come in one by one
    const draw = (r: TReg, a: number, stagger: boolean) => {
      r.tracks.forEach((tr, i) => {
        const ai = stagger ? a * Math.max(0, Math.min(1, (age - i * 0.045) / 0.35)) : a;
        if (ai <= 0) return;
        const y = 22 + i * rowH;
        const [rgb] = ROLE[tr.role];
        const now = level(tr, r, t);
        const lx = nameW + 12;
        // lane background
        g.globalAlpha = ai;
        g.fillStyle = 'rgba(255,255,255,0.035)';
        g.fillRect(lx, y - rowH / 2 + 3, laneW, rowH - 6);
        // envelope: mirrored, past bright, ahead dim
        const n = 90;
        const hMax = rowH / 2 - 3.5;
        const ph = lx + laneW * (past / (past + ahead));
        for (const side of [0, 1]) {
          g.beginPath();
          let first = true;
          for (let k = 0; k <= n; k++) {
            const u = k / n;
            const tt = side === 0 ? t - past + u * past : t + u * ahead;
            const xx = side === 0 ? lx + u * (ph - lx) : ph + u * (lx + laneW - ph);
            const v = level(tr, r, tt);
            const yy = y - Math.pow(v, 1.6) * hMax;
            first ? g.moveTo(xx, yy) : g.lineTo(xx, yy);
            first = false;
          }
          for (let k = n; k >= 0; k--) {
            const u = k / n;
            const tt = side === 0 ? t - past + u * past : t + u * ahead;
            const xx = side === 0 ? lx + u * (ph - lx) : ph + u * (lx + laneW - ph);
            g.lineTo(xx, y + Math.pow(level(tr, r, tt), 1.6) * hMax);
          }
          g.closePath();
          g.fillStyle = `rgba(${rgb},${side === 0 ? 0.85 : 0.28})`;
          g.fill();
        }
        // name, brighter while the track is sounding
        const on = Math.min(1, Math.max(0, (now - 0.28) / 0.25));
        g.font = `${tr.role === 'lead' ? 600 : 400} 15px NotoSansSC, sans-serif`;
        g.textAlign = 'right';
        g.textBaseline = 'middle';
        g.fillStyle = tr.role === 'lead' ? `rgba(255,214,140,${0.75 + 0.25 * on})` : `rgba(225,230,242,${0.38 + 0.55 * on})`;
        g.fillText(tr.zh, nameW, y + 1);
        // level dot
        g.beginPath();
        g.arc(lx + laneW + 12, y, 2 + 3 * now, 0, Math.PI * 2);
        g.fillStyle = `rgba(${rgb},${0.25 + 0.75 * now})`;
        g.fill();
        if (tr.role === 'lead') {
          g.font = '500 11px NotoSansSC, sans-serif';
          g.textAlign = 'left';
          g.fillStyle = 'rgba(255,214,140,0.8)';
          g.fillText('领奏', lx + laneW + 24, y + 1);
        }
        g.globalAlpha = 1;
      });
      // small playhead across the lanes
      const ph = nameW + 12 + laneW * (past / (past + ahead));
      g.globalAlpha = a;
      g.fillStyle = 'rgba(235,240,255,0.55)';
      g.fillRect(ph - 0.5, 10, 1, r.tracks.length * rowH + 4);
      g.globalAlpha = 1;
    };
    if (prev && age < 0.5) draw(prev, 1 - age / 0.5, false);
    draw(cur, 1, true);
  });
  if (!regs || vis <= 0) return null;
  const {cur} = pick(regs, t);
  return (
    <>
      {/* soft dark backing so the lanes read over the profile behind them */}
      <div style={{position: 'absolute', left: 0, top: PANEL.y - 30, width: 620, height: cur.tracks.length * rowH + 70, opacity: vis,
        background: 'linear-gradient(90deg, rgba(4,6,11,0.8) 0%, rgba(4,6,11,0.6) 55%, rgba(4,6,11,0) 100%)',
        maskImage: 'linear-gradient(180deg, transparent 0%, #000 18%, #000 78%, transparent 100%)', WebkitMaskImage: 'linear-gradient(180deg, transparent 0%, #000 18%, #000 78%, transparent 100%)'}} />
      <div style={{position: 'absolute', left: X0 + nameW + 12, top: PANEL.y - 22, opacity: vis * 0.6, fontFamily: F.cjk, fontSize: 13, letterSpacing: 2, color: '#cfd8e8'}}>
        {cur.tracks.length} 条分轨 · 实际电平
      </div>
      <canvas ref={ref} width={Wc * dpr} height={Hc * dpr} style={{position: 'absolute', left: X0, top: PANEL.y - 12, width: Wc, height: Hc, opacity: vis}} />
    </>
  );
};
