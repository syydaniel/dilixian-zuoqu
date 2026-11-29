// 《北纬30°》MV: text opening → the profile through the playhead → peaks → the Pacific bends into the ring → end card.
// Film time ts = frame / 30; release-audio time t = ts − PRE.
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {AbsoluteFill, Audio, Sequence, continueRender, delayRender, staticFile, useCurrentFrame} from 'remotion';
import {useFonts, F} from '../lib/fonts';
import {E, clamp01, lerp, prog} from '../lib/ease';
import {MV, at, fmtInt, fmtLon, kickAt, noteAt, noteName, regionAt, useMV} from './data';
import {H, PLAY_X, PX_S, R0, RC, SEA_Y, STRIP, View, W, drawView, frameOf, place, stripY} from './draw';
import {nearPlace} from './places';
import {MiniGlobe, PolarGlobe} from './globe';
import {useImageTexture} from './tex';
import {TrackPanel} from './tracks';
import {drawAtmos, SKY} from './atmos';
import {Scene, useScene} from './scenery';

/** count a number from a to b starting at t0 over dur seconds (ease-out) */
const count = (t: number, t0: number, dur: number, a: number, b: number) => a + (b - a) * E.out3(clamp01((t - t0) / dur));
import * as THREE from 'three';

export const FPS = 30;
export const PRE = 7.8; // seconds of voiced text before the music; the line draws in under the last words
export const T_SUMMIT = 44.9875, T_LOW = 112.175, T_ABYSS = 231.55;
export const T_BEND0 = 212.8, T_BEND1 = 217.8; // two bars, on bar lines of the release clock
export const T_END = 244.3; // end card
export const FILM_SEC = PRE + 248.8 + 5.2;
export const FILM_FRAMES = Math.round(FILM_SEC * FPS);

const win = (t: number, a: number, b: number, c: number, d: number) =>
  t <= a || t >= d ? 0 : t < b ? E.inOut3((t - a) / (b - a)) : t <= c ? 1 : 1 - E.inOut3((t - c) / (d - c));


function useStrip() {
  const [imgs, setImgs] = useState<HTMLImageElement[] | null>(null);
  const [h] = useState(() => delayRender('strip'));
  useEffect(() => {
    Promise.all(
      [0, 1, 2, 3, 4, 5].map(
        (i) => new Promise<HTMLImageElement>((res) => {
          const im = new Image();
          im.onload = () => res(im);
          im.onerror = () => res(im);
          im.src = staticFile(`lat30/strip_${i}.jpg`);
        }),
      ),
    ).then((a) => { setImgs(a); continueRender(h); });
  }, [h]);
  return imgs;
}

// line-art tint: the region's glow colour, lifted toward white so the line work reads
const artTint = (key: string) => (SKY[key]?.glow ?? '200,210,230').split(',').map((c) => Math.round(+c + (255 - +c) * 0.45)).join(',');

const ViewCanvas: React.FC<{mv: MV; v: View; imgs: HTMLImageElement[] | null; maskK: number; scene: Scene | null; mode?: 'all' | 'base' | 'labels'}> = ({mv, v, imgs, maskK, scene, mode = 'all'}) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const dpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1;
  useLayoutEffect(() => {
    const c = ref.current;
    if (!c) return;
    drawView(c.getContext('2d')!, mv, v, dpr, imgs ? {strip: imgs, scene, glow: artTint} : null, mode);
  });
  // the played profile fades out behind the track panel (top-left), so the lanes stay readable
  const lo = (1 - 0.88 * maskK).toFixed(3);
  const mask = maskK > 0
    ? `linear-gradient(90deg, rgba(0,0,0,${lo}) 0px, rgba(0,0,0,${lo}) 430px, #000 600px) top left / 100% ${SEA_Y - 30}px no-repeat, linear-gradient(#000, #000) bottom left / 100% ${H - SEA_Y + 30}px no-repeat`
    : undefined;
  return <canvas ref={ref} width={W * dpr} height={H * dpr} style={{position: 'absolute', left: 0, top: 0, width: W, height: H, mask, WebkitMask: mask} as React.CSSProperties} />;
};

/** layer: 'all' = finished film with sound; for the layered DaVinci project (render muted):
 *  'base' = sky, atmosphere, globe, terrain, strip, figures (opaque); 'labels' = place names only (alpha);
 *  'hud' = opening text, HUD, big numbers, end card (alpha). base + labels + hud composited = 'all' */
export type Layer = 'all' | 'base' | 'labels' | 'hud';
export const Lat30Film: React.FC<{layer?: Layer}> = ({layer = 'all'}) => {
  useFonts();
  const mv = useMV();
  const imgs = useStrip();
  const scene = useScene();
  const tex = useImageTexture('lat30/earth_night_8k.jpg');
  const f = useCurrentFrame();
  if (!mv || !tex) return <AbsoluteFill style={{background: '#04060b'}} />;
  const ts = f / FPS;
  const t = ts - PRE;

  const m = t <= T_BEND0 ? 0 : t >= T_BEND1 ? 1 : E.inOut4((t - T_BEND0) / (T_BEND1 - T_BEND0));
  const v: View = {
    t: Math.max(t, 0.3),
    m,
    dark: win(t, 110.5, 111.25, 113.1, 114.3),
    vis: clamp01((t + 0.5) / 1.0),
    stripVis: clamp01((t - 0.2) / 1.5),
    zoom: 1 + 0.07 * win(t, 40.5, T_SUMMIT, T_SUMMIT + 0.4, 49),
    lineGain: 1,
  };
  const reg = regionAt(mv, Math.max(t, 0));

  const fadeOut = clamp01((ts - (FILM_SEC - 1.2)) / 1.2);
  const maskK = clamp01((t - 0.4) / 1) * (1 - clamp01(m * 3));
  const base = layer === 'all' || layer === 'base';
  const over = layer === 'all' || layer === 'hud';
  return (
    <AbsoluteFill style={{background: layer === 'labels' || layer === 'hud' ? 'transparent' : '#04060b', overflow: 'hidden'}}>
      {layer === 'all' && (
        <>
          <Sequence from={Math.round(VO0 * FPS)} layout="none">
            <Audio src={staticFile('lat30/vo_open.wav')} />
          </Sequence>
          <Sequence from={PRE * FPS} layout="none">
            <Audio src={staticFile('lat30/release.wav')} />
          </Sequence>
        </>
      )}
      {base && <Backdrop mv={mv} t={t} m={m} />}
      {base && m > 0 && (
        <PolarGlobe
          tex={tex}
          W={W} H={H} cx={RC[0]} cy={RC[1]} radiusPx={219}
          lonTop={123.005} lonStart={123.005} lonNow={at(mv, 'lon', v.t)}
          vis={clamp01((m - 0.35) / 0.65) * (1 - 0.55 * clamp01((t - T_END) / 1.5))}
          done={t > 238.6}
        />
      )}
      {base && <ViewCanvas mv={mv} v={v} imgs={imgs} scene={scene} maskK={maskK} mode={layer === 'all' ? 'all' : 'base'} />}
      {layer === 'labels' && <AbsoluteFill style={{opacity: 1 - fadeOut}}><ViewCanvas mv={mv} v={v} imgs={imgs} scene={scene} maskK={maskK} mode="labels" /></AbsoluteFill>}
      {over && (
        <AbsoluteFill style={{opacity: layer === 'hud' ? 1 - fadeOut : 1}}>
          <Opening ts={ts} />
          <Hud mv={mv} t={t} v={v} reg={reg} tex={tex} />
          <Moments mv={mv} t={t} v={v} />
          <EndCard mv={mv} t={t} />
        </AbsoluteFill>
      )}
      {base && <AbsoluteFill style={{background: '#000', opacity: fadeOut, pointerEvents: 'none'}} />}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- backdrop: per-region sky + atmosphere (atmos.ts)
const Backdrop: React.FC<{mv: MV; t: number; m: number}> = ({mv, t, m}) => {
  const ref = useRef<HTMLCanvasElement>(null);
  const dpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1;
  // crossfade over 2.5 s after each region start
  let cur = mv.regions[0], prev = mv.regions[0];
  for (const r of mv.regions) if (t >= r.t0) { prev = cur; cur = r; }
  const u = clamp01((t - cur.t0) / 2.5);
  const w: [string, number][] = u >= 1 || prev === cur ? [[cur.key, 1]] : [[prev.key, 1 - u], [cur.key, u]];
  const appear = clamp01((t + 1.2) / 2);
  const kick = kickAt(mv, Math.max(t, 0), 0.35);
  useLayoutEffect(() => {
    const c = ref.current;
    if (c) drawAtmos(c.getContext('2d')!, dpr, t, w, kick, m, appear);
  });
  return (
    <AbsoluteFill>
      <canvas ref={ref} width={W * dpr} height={H * dpr} style={{position: 'absolute', left: 0, top: 0, width: W, height: H}} />
      <AbsoluteFill style={{background: 'radial-gradient(120% 100% at 50% 50%, rgba(0,0,0,0) 58%, rgba(0,0,0,0.55) 100%)'}} />
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- opening text
// opening voice-over: generic female narrator (Qwen3-TTS preset 'serena', take serena_2, 配音/opening_tts.py), placed at VO0.
// at / dur are each line's spoken span from Whisper word times; characters reveal as they are spoken.
const VO0 = 1.0;
const LINES: {zh: string; en: string; at: number; dur: number}[] = [
  {zh: '我把北纬 30° 的海拔，变成了声音', en: 'I turned the elevation along 30°N into sound', at: VO0 + 0.0, dur: 2.06},
  {zh: '地势越高，音就越高', en: 'The higher the ground, the higher the note', at: VO0 + 2.4, dur: 1.16},
  {zh: '从东海出发，往西绕地球一圈', en: 'From the East China Sea, westward, once around the Earth', at: VO0 + 3.96, dur: 2.26},
];

const Opening: React.FC<{ts: number}> = ({ts}) => {
  if (ts > PRE + 1) return null;
  const vEnd = VO0 + LINES[2].at - VO0 + LINES[2].dur; // last word ends
  const out = 1 - prog(ts * FPS, (vEnd - 0.1) * FPS, 0.6 * FPS, E.inOut3);
  const line = prog(ts * FPS, (vEnd - 0.5) * FPS, 1.1 * FPS, E.inOut4); // the sea-level line draws across as she finishes
  const lineFade = 1 - clamp01((ts - (PRE - 0.1)) / 0.6);
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 0, right: 0, top: 360, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 34, opacity: out}}>
        {LINES.map((L, k) => {
          const age = ts - L.at;
          if (age < 0) return <div key={k} style={{height: 96}} />;
          const next = LINES[k + 1];
          const recede = next ? 1 - 0.55 * prog(ts * FPS, next.at * FPS, 0.6 * FPS) : 1;
          const chars = [...L.zh];
          return (
            <div key={k} style={{height: 96, textAlign: 'center', opacity: recede}}>
              <div style={{fontFamily: F.serif, fontWeight: 500, fontSize: 56, letterSpacing: 6, color: '#f3eee4'}}>
                {chars.map((c, i) => {
                  const a = prog(age * FPS, (i / chars.length) * L.dur * FPS - 2, 9, E.out3);
                  return <span key={i} style={{opacity: a, display: 'inline-block', transform: `translateY(${(1 - a) * 10}px)`, filter: `blur(${(1 - a) * 6}px)`}}>{c === ' ' ? ' ' : c}</span>;
                })}
              </div>
              <div style={{fontFamily: F.sans, fontSize: 21, letterSpacing: 1.5, color: 'rgba(200,210,230,0.5)', marginTop: 10, opacity: prog(age * FPS, 18, 20)}}>{L.en}</div>
            </div>
          );
        })}
      </div>
      {line > 0 && lineFade > 0 && (
        <div style={{position: 'absolute', top: SEA_Y - 0.5, left: 0, width: W * line, height: 1, background: 'linear-gradient(90deg, rgba(150,185,230,0.15), rgba(220,235,255,0.9))', opacity: lineFade, boxShadow: '0 0 12px rgba(160,200,255,0.8)'}} />
      )}
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- HUD: globe + region, progress, readout, rules, scale bar
const Hud: React.FC<{mv: MV; t: number; v: View; reg: MV['regions'][number]; tex: THREE.Texture}> = ({mv, t, v, reg, tex}) => {
  const vis = clamp01((t - 0.4) / 1.0) * (1 - clamp01((t - T_END + 0.5) / 1.0));
  if (vis <= 0) return null;
  const lon = at(mv, 'lon', v.t);
  const km = Math.min(mv.meta.km_total, at(mv, 'km', v.t));
  const nt = noteAt(mv, v.t);
  const elev = nt ? nt.elev : 0;
  const ring = v.m;
  const sy = stripY(mv, v.t);
  // region title: fade/slide in at each region start
  const age = t - reg.t0;
  const ra = clamp01(age / 0.9);
  void ra;
  return (
    <AbsoluteFill style={{opacity: vis, color: '#eef1f6'}}>
      <div style={{position: 'absolute', left: 64, top: 52}}>
        <div style={{fontFamily: F.serif, fontWeight: 600, fontSize: 46, letterSpacing: 4, whiteSpace: 'nowrap'}}>
          {[...reg.zh].map((c, i) => {
            const a = clamp01((age - i * 0.07) / 0.45);
            return <span key={reg.key + i} style={{display: 'inline-block', opacity: a, transform: `translateY(${(1 - E.out3(a)) * 18}px)`, filter: `blur(${(1 - a) * 8}px)`}}>{c}</span>;
          })}
        </div>
        <div style={{height: 1.5, width: 260 * E.inOut3(clamp01((age - 0.2) / 1.1)), background: `linear-gradient(90deg, rgba(${SKY[reg.key]?.glow ?? '255,210,122'},0.9), rgba(255,255,255,0))`, marginTop: 6}} />
        <div style={{fontFamily: F.cjk, fontSize: 22, letterSpacing: 2, color: 'rgba(225,215,195,0.78)', marginTop: 8, opacity: clamp01((age - 0.45) / 0.6)}}>
          {[reg.scale, reg.lead].filter(Boolean).join('  ·  ')}
        </div>
      </div>
      <TrackPanel t={t} vis={clamp01((t - 0.6) / 0.8) * (1 - clamp01((t - T_END + 1.5) / 1))} />
      {/* top right: the globe with the route so far as a gold arc around it — the ring the film ends on, in small */}
      <ProgressGlobe tex={tex} lon={lon} km={km} total={mv.meta.km_total} vis={1 - clamp01(ring * 2)} done={t > 238.6} />
      {/* live readout: on top of the playhead (straight), bottom centre (ring) */}
      <Readout lon={lon} elev={elev} name={nt ? noteName(nt.p) : 'G3'} near={nearPlace(null, mv, v.t)} x={PLAY_X + 22} y={176} align="left" vis={(1 - clamp01(ring * 3)) * (1 - win(t, T_SUMMIT - 0.3, T_SUMMIT, T_SUMMIT + 3.6, T_SUMMIT + 4.6))} />
      <Readout lon={lon} elev={elev} name={nt ? noteName(nt.p) : 'G3'} x={W / 2} y={986} align="center" vis={clamp01((ring - 0.6) / 0.4) * (1 - clamp01((t - T_END + 1.5) / 1))} />
      <Rule t={t} at={2.2} dur={4.8} text="线越高，音越高" sub="海拔 → 音高（平方根曲线，海平面 = G3）" y={268} />
      <Rule t={t} at={17.6} dur={5.4} text="地形越崎岖，音越密" sub="起伏 < 25 m 四分音符 · 25–150 m 八分 · > 150 m 十六分" y={268} />
      <Ticks vis={(1 - ring) * clamp01((t - 1) / 1) * (1 - 0.55 * clamp01((t - 32) / 3))} zoom={v.zoom} sy={sy} />
      <ScaleBar mv={mv} t={v.t} sy={sy} vis={(1 - ring) * clamp01((t - 1) / 1)} />
      {/* strip caption sits inside the strip's lower-left corner, so it travels with it */}
      <div style={{position: 'absolute', left: 64, top: sy + STRIP.h - 26, fontFamily: F.cjk, fontSize: 14, letterSpacing: 1, color: 'rgba(225,232,242,0.62)', textShadow: '0 1px 4px rgba(0,0,0,0.9)', opacity: (1 - ring) * v.stripVis}}>
        卫星实景 · 北纬 29.4°–30.6° · 南在上（面向南看这条线） · NASA Blue Marble
      </div>
    </AbsoluteFill>
  );
};

const ProgressGlobe: React.FC<{tex: THREE.Texture; lon: number; km: number; total: number; vis: number; done: boolean}> = ({tex, lon, km, total, vis, done}) => {
  if (vis <= 0) return null;
  const S = 128, R = 76, C = 2 * Math.PI * R, cx = 1920 - 64 - R, cy = 112;
  const f = clamp01(km / total);
  return (
    <div style={{opacity: vis}}>
      <div style={{position: 'absolute', left: cx - S / 2, top: cy - S / 2}}>
        <MiniGlobe tex={tex} lon={lon} lonStart={123.005} size={S} vis={1} done={done} />
      </div>
      <svg width={2 * R + 12} height={2 * R + 12} style={{position: 'absolute', left: cx - R - 6, top: cy - R - 6, overflow: 'visible'}}>
        <circle cx={R + 6} cy={R + 6} r={R} fill="none" stroke="rgba(200,215,240,0.16)" strokeWidth={1.5} />
        <circle cx={R + 6} cy={R + 6} r={R} fill="none" stroke="#ffd27a" strokeWidth={2.5} strokeLinecap="round"
          strokeDasharray={`${C * f} ${C}`} transform={`rotate(-90 ${R + 6} ${R + 6})`} style={{filter: 'drop-shadow(0 0 5px rgba(255,210,122,0.8))'}} />
        <circle cx={R + 6 + R * Math.sin(2 * Math.PI * f)} cy={R + 6 - R * Math.cos(2 * Math.PI * f)} r={3.5} fill="#fff" />
      </svg>
      <div style={{position: 'absolute', right: 64 + 2 * R + 26, top: cy - 30, textAlign: 'right', fontFamily: F.mono, whiteSpace: 'nowrap'}}>
        <div style={{fontSize: 26, color: 'rgba(240,243,250,0.95)'}}>{fmtInt(km)} <span style={{fontSize: 18, color: 'rgba(200,210,230,0.55)'}}>km</span></div>
        <div style={{fontFamily: F.cjk, fontSize: 14, letterSpacing: 2, marginTop: 6, color: 'rgba(200,210,230,0.55)'}}>绕北纬 30° 一圈 · {fmtInt(total)} km</div>
      </div>
    </div>
  );
};

const Readout: React.FC<{lon: number; elev: number; name: string; near?: {zh: string; off: string; k: number} | null; x: number; y: number; align: 'center' | 'left'; vis: number}> = ({lon, elev, name, near, x, y, align, vis}) => {
  if (vis <= 0) return null;
  const cell = (label: string, val: string) => (
    <div style={{display: 'flex', flexDirection: 'column', alignItems: align === 'center' ? 'center' : 'flex-start', minWidth: 138}}>
      <div style={{fontFamily: F.cjk, fontSize: 14, letterSpacing: 2, color: 'rgba(200,210,230,0.55)'}}>{label}</div>
      <div style={{fontFamily: F.mono, fontSize: 25, marginTop: 4, color: '#f4f1ea'}}>{val}</div>
    </div>
  );
  const lonTxt = fmtLon(lon).split(' ');
  return (
    <div style={{position: 'absolute', left: x, top: y, transform: align === 'center' ? 'translateX(-50%)' : undefined, display: 'flex', gap: 4, opacity: vis}}>
      {cell(lonTxt[0], lonTxt[1])}
      {cell('海拔', `${elev < 0 ? '−' : ''}${fmtInt(Math.abs(elev))} m`)}
      {cell('音', name)}
      {near !== undefined && (
        <div style={{display: 'flex', flexDirection: 'column', alignItems: 'flex-start', minWidth: 230, marginLeft: 6, opacity: near ? 0.35 + 0.65 * near.k : 0.35}}>
          <div style={{fontFamily: F.cjk, fontSize: 14, letterSpacing: 2, color: 'rgba(200,210,230,0.55)'}}>附近</div>
          <div style={{fontFamily: F.cjk, fontWeight: 600, fontSize: 24, marginTop: 4, color: '#ffe2b0', whiteSpace: 'nowrap'}}>{near ? near.zh : '—'}</div>
        </div>
      )}
    </div>
  );
};

const Rule: React.FC<{t: number; at: number; dur: number; text: string; sub: string; y: number}> = ({t, at: a, dur, text, sub, y}) => {
  const u = win(t, a, a + 0.6, a + dur - 0.6, a + dur);
  if (u <= 0) return null;
  return (
    <div style={{position: 'absolute', left: PLAY_X + 64, top: y, opacity: u, transform: `translateX(${(1 - u) * -12}px)`}}>
      <div style={{fontFamily: F.serif, fontWeight: 600, fontSize: 36, letterSpacing: 3, color: '#f6efe2'}}>{text}</div>
      <div style={{fontFamily: F.cjk, fontSize: 18, letterSpacing: 1, color: 'rgba(210,215,230,0.62)', marginTop: 10}}>{sub}</div>
    </div>
  );
};

/** 100 km at the current speed: land 50 km a beat, ocean 250 km a beat, so the bar shrinks 5× at sea */
const ScaleBar: React.FC<{mv: MV; t: number; sy: number; vis: number}> = ({mv, t, sy, vis}) => {
  if (vis <= 0) return null;
  const dkm = (at(mv, 'km', t + 0.25) - at(mv, 'km', t - 0.25)) / 0.5; // km per second here
  const px = (100 / Math.max(dkm, 1)) * PX_S;
  return (
    <div style={{position: 'absolute', right: 64, top: sy + STRIP.h - 28, display: 'flex', alignItems: 'center', gap: 12, opacity: vis, filter: 'drop-shadow(0 1px 3px rgba(0,0,0,0.9))'}}>
      <div style={{width: px, height: 6, borderLeft: '1.5px solid rgba(230,235,245,0.7)', borderRight: '1.5px solid rgba(230,235,245,0.7)', borderBottom: '1.5px solid rgba(230,235,245,0.7)'}} />
      <div style={{fontFamily: F.mono, fontSize: 16, color: 'rgba(225,230,240,0.7)'}}>100 km</div>
    </div>
  );
};

/** left edge: sea level and a few heights with the pitch they make (same √ curve as the melody) */
const Ticks: React.FC<{vis: number; zoom: number; sy: number}> = ({vis, zoom, sy}) => {
  if (vis <= 0) return null;
  const rows: [string, string, number][] = [
    ['海平面', 'G3', 0], ['1,000 m', '≈ F♯4', 30 * Math.sqrt(1000 / 7000)], ['3,000 m', '≈ D5', 30 * Math.sqrt(3000 / 7000)],
    ['5,000 m', '≈ G♯5', 30 * Math.sqrt(5000 / 7000)], ['−4,000 m', '', -18 * Math.sqrt(4000 / 9200)],
  ];
  return (
    <>
      {rows.map(([a, b, s]) => {
        const y = SEA_Y + (-s * 12) * zoom;
        const clear = s >= 0 ? 1 : clamp01((sy - y - 4) / 30); // a below-sea tick only while the strip has moved out of its way
        if (clear <= 0) return null;
        return (
          <div key={a} style={{position: 'absolute', right: 64, top: y - 22, textAlign: 'right', opacity: vis * clear * (s === 0 ? 0.75 : 0.42), fontFamily: F.mono, fontSize: 14, color: '#cfd8e8', whiteSpace: 'nowrap'}}>
            {a} <span style={{color: 'rgba(255,214,150,0.9)', marginLeft: 6}}>{b}</span>
            <div style={{position: 'absolute', right: 0, top: 21, width: 46, height: 1, background: 'rgba(200,215,240,0.45)'}} />
          </div>
        );
      })}
    </>
  );
};

// ---------------------------------------------------------------- the big moments
const Moments: React.FC<{mv: MV; t: number; v: View}> = ({mv, t, v}) => {
  const Fm = frameOf(mv, v);
  const out: React.ReactNode[] = [];
  // 1) summit: light pillar + the number
  const su = win(t, T_SUMMIT - 0.15, T_SUMMIT + 0.05, T_SUMMIT + 3.6, T_SUMMIT + 4.6);
  if (su > 0) {
    const [px, py] = place(Fm, v, T_SUMMIT, at(mv, 'km', T_SUMMIT), 27.55);
    void py;
    const flash = clamp01(1 - Math.abs(t - T_SUMMIT) / 0.5);
    out.push(
      <div key="pillar" style={{position: 'absolute', left: px - 60, top: 0, width: 120, height: py, opacity: su * 0.9, background: 'linear-gradient(90deg, rgba(255,230,190,0) 0%, rgba(255,236,205,0.22) 42%, rgba(255,250,240,0.75) 50%, rgba(255,236,205,0.22) 58%, rgba(255,230,190,0) 100%)', maskImage: 'linear-gradient(180deg, transparent 0%, black 60%)', WebkitMaskImage: 'linear-gradient(180deg, transparent 0%, black 60%)'}} />,
      <AbsoluteFill key="flash" style={{background: `radial-gradient(40% 40% at ${px}px ${py}px, rgba(255,240,215,${0.35 * flash}) 0%, rgba(255,240,215,0) 70%)`}} />,
      <div key="num" style={{position: 'absolute', left: PLAY_X + 74, top: 388, opacity: su, transform: `translateY(${(1 - su) * 16}px)`}}>
        <div style={{fontFamily: F.cjk, fontSize: 22, letterSpacing: 3, color: 'rgba(255,225,180,0.85)'}}>全曲最高音 · C6 · 东经 85.05°</div>
        <div style={{fontFamily: F.serif, fontWeight: 600, fontSize: 132, letterSpacing: 2, color: '#fff6e8', lineHeight: 1.1, textShadow: '0 0 40px rgba(255,210,150,0.55)'}}>
          {fmtInt(count(t, T_SUMMIT - 0.1, 0.7, 4600, 5904))}<span style={{fontSize: 56, marginLeft: 14}}>m</span>
        </div>
        <div style={{fontFamily: F.cjk, fontSize: 19, color: 'rgba(225,225,235,0.6)', marginTop: 4}}>这个音所在约 1 km 内的平均海拔</div>
      </div>,
    );
  }
  // 2) Qattara: −74 m, everything else goes dark
  const lo = win(t, T_LOW - 0.6, T_LOW - 0.1, T_LOW + 1.6, T_LOW + 2.4);
  if (lo > 0) {
    out.push(
      <div key="low" style={{position: 'absolute', left: PLAY_X + 70, top: SEA_Y - 300, opacity: lo, background: 'radial-gradient(closest-side, rgba(3,8,18,0.62), rgba(3,8,18,0))', padding: '40px 90px 40px 60px', margin: '-40px 0 0 -60px'}}>
        <div style={{fontFamily: F.serif, fontWeight: 600, fontSize: 92, color: '#bfe6ff', textShadow: '0 0 30px rgba(120,200,255,0.5)'}}>−{fmtInt(-count(t, T_LOW - 0.5, 0.8, 0, -74))}<span style={{fontSize: 44, marginLeft: 10}}>m</span></div>
        <div style={{fontFamily: F.cjk, fontSize: 22, letterSpacing: 3, color: 'rgba(200,225,245,0.8)'}}>卡塔拉洼地 · 低于海平面 · 节奏鼓停下</div>
      </div>,
    );
  }
  // 3) Atlantic: ×5
  const atl = mv.regions.find((r) => r.key === 'ocean_atl');
  if (atl) {
    const a = win(t, atl.t0 + 0.4, atl.t0 + 1.0, atl.t0 + 5.6, atl.t0 + 6.4);
    if (a > 0)
      out.push(
        <div key="atl" style={{position: 'absolute', left: PLAY_X + 74, top: 410, opacity: a, background: 'radial-gradient(closest-side, rgba(3,8,18,0.62), rgba(3,8,18,0))', padding: '40px 90px 40px 60px', margin: '-40px 0 0 -60px'}}>
          <div style={{fontFamily: F.serif, fontWeight: 600, fontSize: 120, color: '#cfe9ff', lineHeight: 1}}>×5</div>
          <div style={{fontFamily: F.cjk, fontSize: 23, letterSpacing: 2, color: 'rgba(205,225,245,0.85)', marginTop: 14}}>海上每拍走 250 km，陆地每拍 50 km</div>
          <div style={{fontFamily: F.cjk, fontSize: 19, color: 'rgba(200,215,235,0.6)', marginTop: 6}}>大西洋 {fmtInt(atl.km)} km，压缩成 {(atl.t1 - atl.t0).toFixed(1)} 秒</div>
        </div>,
      );
  }
  // 4) abyss on the ring
  const ab = win(t, T_ABYSS - 0.3, T_ABYSS + 0.1, T_ABYSS + 3.4, T_ABYSS + 4.4);
  if (ab > 0 && v.m > 0.9) {
    const kmA = at(mv, 'km', T_ABYSS);
    const ang = -Math.PI / 2 + (2 * Math.PI * kmA) / mv.meta.km_total;
    const rx = RC[0] + (R0 + 150) * Math.cos(ang), ry = RC[1] + (R0 + 150) * Math.sin(ang);
    out.push(
      <div key="abyss" style={{position: 'absolute', left: rx, top: ry, transform: 'translate(-50%,-50%)', textAlign: 'center', opacity: ab}}>
        <div style={{fontFamily: F.serif, fontWeight: 600, fontSize: 72, color: '#b9dcff', textShadow: '0 0 30px rgba(90,160,255,0.6)'}}>−{fmtInt(-count(t, T_ABYSS - 0.3, 0.8, -4200, -6091))}<span style={{fontSize: 34, marginLeft: 8}}>m</span></div>
        <div style={{fontFamily: F.cjk, fontSize: 20, letterSpacing: 3, color: 'rgba(200,220,245,0.8)'}}>这一圈最深的海 · 全曲最低的音</div>
      </div>,
    );
  }
  return <AbsoluteFill>{out}</AbsoluteFill>;
};

// ---------------------------------------------------------------- end card
const EndCard: React.FC<{mv: MV; t: number}> = ({mv, t}) => {
  const a = clamp01((t - T_END) / 1.6);
  if (a <= 0) return null;
  const b = clamp01((t - T_END - 1.4) / 1.4);
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 0, right: 0, top: RC[1] - 62, textAlign: 'center', opacity: a}}>
        <div style={{fontFamily: F.sans, fontWeight: 400, fontSize: 104, letterSpacing: 10, color: '#f6f2e8', textShadow: '0 0 40px rgba(0,0,0,0.9)'}}>30°N</div>
      </div>
      <div style={{position: 'absolute', left: 0, right: 0, top: 1000, textAlign: 'center', opacity: b, fontFamily: F.cjk, fontSize: 26, letterSpacing: 4, color: 'rgba(235,230,220,0.85)'}}>
        {fmtInt(mv.meta.km_total)} 公里 · {mv.meta.notes} 个音 · 每个音都来自真实海拔
      </div>
    </AbsoluteFill>
  );
};
