// mv_data.json (written by 作曲/export_mv.py) + helpers on the release-audio clock.
import {useEffect, useState} from 'react';
import {continueRender, delayRender, staticFile} from 'remotion';

export type Note = {t: number; d: number; p: number; semi: number; elev: number; lon: number; region: string; het: number; rough: number};
export type Region = {key: string; zh: string; scale: string; lead: string; t0: number; t1: number; lon0: number; lon1: number; km: number};
export type MV = {
  meta: {km_total: number; notes: number; up_semis: number; down_semis: number};
  profile: {t: number[]; lon: number[]; km: number[]; elev: number[]; s: number[]; band: number[]; rough: number[]; land: number[]};
  notes: Note[];
  het: {t: number; d: number; semi: number}[];
  horizon: {t: number; d: number; semi: number; elev: number}[];
  events: {kind: 'summit' | 'lowland' | 'abyss'; t: number; elev: number; lon: number}[];
  borders: {t: number; frm: string; to: string; coast: string | null}[];
  islands: {t: number; elev: number; lon: number}[];
  motif: {semis: number[]; elev: number[]};
  below: [number, number][];
  regions: Region[];
  audio: {fps: number; rms: number[]; low: number[]; high: number[]; kicks: {t: number; v: number}[]; dur: number};
};

let cache: MV | null = null;
let pending: Promise<MV> | null = null;

export function useMV(): MV | null {
  const [d, setD] = useState<MV | null>(cache);
  const [h] = useState(() => (cache ? null : delayRender('mv_data')));
  useEffect(() => {
    if (cache) return;
    pending ??= fetch(staticFile('lat30/mv_data.json')).then((r) => r.json());
    pending.then((j) => {
      cache = j;
      setD(j);
      if (h !== null) continueRender(h);
    });
  }, [h]);
  return d;
}

/** index of the last element <= x in a sorted array (or -1) */
export const bsearch = (a: number[], x: number) => {
  let lo = 0, hi = a.length - 1, r = -1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (a[m] <= x) { r = m; lo = m + 1; } else hi = m - 1;
  }
  return r;
};

/** linear interpolation of a profile column at release time t */
export const at = (mv: MV, col: keyof MV['profile'], t: number) => {
  const T = mv.profile.t, A = mv.profile[col];
  const i = bsearch(T, t);
  if (i < 0) return A[0];
  if (i >= T.length - 1) return A[T.length - 1];
  const u = (t - T[i]) / (T[i + 1] - T[i]);
  return A[i] + (A[i + 1] - A[i]) * u;
};

export const regionAt = (mv: MV, t: number) => {
  let r = mv.regions[0];
  for (const x of mv.regions) if (t >= x.t0) r = x;
  return r;
};

/** the note sounding at t, or the last one before it */
export const noteAt = (mv: MV, t: number) => {
  let lo = 0, hi = mv.notes.length - 1, r = -1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (mv.notes[m].t <= t) { r = m; lo = m + 1; } else hi = m - 1;
  }
  return r < 0 ? null : mv.notes[r];
};

export const audioAt = (mv: MV, key: 'rms' | 'low' | 'high', t: number) => {
  const a = mv.audio[key];
  const x = t * mv.audio.fps;
  const i = Math.floor(x);
  if (i < 0 || i >= a.length - 1) return 0;
  return a[i] + (a[i + 1] - a[i]) * (x - i);
};

/** sum of decaying kick pulses at t (0..~1) */
export const kickAt = (mv: MV, t: number, decay = 0.22) => {
  let s = 0;
  for (const k of mv.audio.kicks) {
    if (k.t > t) break;
    const dt = t - k.t;
    if (dt < decay * 5) s = Math.max(s, k.v * Math.exp(-dt / decay));
  }
  return s;
};

const NAMES = ['C', 'C♯', 'D', 'D♯', 'E', 'F', 'F♯', 'G', 'G♯', 'A', 'A♯', 'B'];
export const noteName = (p: number) => {
  const q = Math.floor(p + 1e-6), c = Math.round((p - q) * 100);
  return NAMES[q % 12] + (Math.floor(q / 12) - 1) + (c ? ` +${c}¢` : '');
};

export const fmtInt = (x: number) => Math.round(x).toLocaleString('en-US');
export const fmtLon = (lon: number) => (lon >= 0 ? `东经 ${lon.toFixed(2)}°` : `西经 ${(-lon).toFixed(2)}°`);
