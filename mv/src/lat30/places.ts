// Place names along the line: cities, rivers and landforms the route passes through or near.
// A point place gets a dot on the satellite strip at its real latitude (the strip spans 29.6°–30.4°, south up),
// a thin leader up to its label, and its distance north/south of 30°N. Areas (landforms) get a label only.
// Coordinates: city centres / sites, rounded to 0.01° (standard gazetteer values).
import {MV} from './data';
import type {View} from './draw';

type Place = {zh: string; lat?: number; lon: number; sea?: boolean};
export const PLACES: Place[] = [
  // 东亚
  {zh: '舟山', lat: 29.99, lon: 122.21}, {zh: '宁波', lat: 29.87, lon: 121.55}, {zh: '绍兴', lat: 30.0, lon: 120.58},
  {zh: '杭州 · 西湖', lat: 30.25, lon: 120.15}, {zh: '千岛湖', lat: 29.6, lon: 119.0}, {zh: '黄山', lat: 30.13, lon: 118.17},
  {zh: '庐山', lat: 29.56, lon: 115.98}, {zh: '武汉', lat: 30.59, lon: 114.3}, {zh: '荆州', lat: 30.33, lon: 112.24},
  {zh: '恩施', lat: 30.27, lon: 109.49}, {zh: '重庆', lat: 29.56, lon: 106.55}, {zh: '成都', lat: 30.66, lon: 104.07},
  {zh: '雅安', lat: 29.98, lon: 103.0}, {zh: '贡嘎山', lat: 29.6, lon: 101.88}, {zh: '理塘', lat: 30.0, lon: 100.27},
  {zh: '巴塘 · 金沙江', lat: 30.0, lon: 99.11}, {zh: '雅鲁藏布大峡谷', lon: 95.0}, {zh: '林芝', lat: 29.65, lon: 94.36},
  {zh: '拉萨', lat: 29.65, lon: 91.13},
  // 喜马拉雅—南亚
  {zh: '瑞诗凯诗', lat: 30.09, lon: 78.27}, {zh: '哈里德瓦尔 · 恒河', lat: 29.95, lon: 78.16}, {zh: '旁遮普平原', lon: 75.6},
  {zh: '巴廷达', lat: 30.21, lon: 74.95}, {zh: '木尔坦', lat: 30.2, lon: 71.47}, {zh: '印度河', lon: 70.85},
  {zh: '苏莱曼山脉', lon: 69.6}, {zh: '奎达', lat: 30.18, lon: 67.0},
  // 伊朗高原
  {zh: '雷吉斯坦沙漠', lon: 65.0}, {zh: '扎黑丹', lat: 29.5, lon: 60.86}, {zh: '卢特沙漠', lon: 58.7},
  {zh: '克尔曼', lat: 30.28, lon: 57.08}, {zh: '波斯波利斯', lat: 29.93, lon: 52.89}, {zh: '设拉子', lat: 29.61, lon: 52.54},
  {zh: '扎格罗斯山脉', lon: 51.0},
  // 西亚
  {zh: '阿巴丹 · 阿拉伯河', lat: 30.34, lon: 48.3}, {zh: '巴士拉', lat: 30.51, lon: 47.81}, {zh: '塞卡凯', lat: 29.97, lon: 40.21},
  {zh: '佩特拉', lat: 30.33, lon: 35.44},
  // 尼罗河—撒哈拉
  {zh: '西奈半岛', lon: 33.8}, {zh: '苏伊士', lat: 29.97, lon: 32.55}, {zh: '开罗 · 尼罗河', lat: 30.04, lon: 31.24},
  {zh: '吉萨金字塔', lat: 29.98, lon: 31.13}, {zh: '锡瓦绿洲', lat: 29.2, lon: 25.52}, {zh: '利比亚沙漠', lon: 21.0},
  {zh: '加达梅斯', lat: 30.13, lon: 9.5},
  // 马格里布
  {zh: '大东方沙海', lon: 7.0}, {zh: '大西方沙海', lon: 0.0}, {zh: '扎古拉 · 德拉河谷', lat: 30.33, lon: -5.84},
  {zh: '小阿特拉斯山', lon: -7.5}, {zh: '塔鲁丹特', lat: 30.47, lon: -8.88}, {zh: '阿加迪尔', lat: 30.42, lon: -9.6},
  // 大西洋
  {zh: '大西洋中脊', lon: -42.0, sea: true},
  // 墨西哥湾沿岸
  {zh: '圣奥古斯丁', lat: 29.9, lon: -81.31}, {zh: '塔拉哈西', lat: 30.44, lon: -84.28}, {zh: '彭萨科拉', lat: 30.42, lon: -87.22},
  {zh: '新奥尔良 · 密西西比河', lat: 29.95, lon: -90.07}, {zh: '巴吞鲁日', lat: 30.45, lon: -91.19},
  {zh: '休斯顿', lat: 29.76, lon: -95.37}, {zh: '奥斯汀', lat: 30.27, lon: -97.74}, {zh: '爱德华兹高原', lon: -100.5},
  // 墨西哥高原
  {zh: '帕基梅遗址', lat: 30.37, lon: -107.95}, {zh: '西马德雷山脉', lon: -108.9}, {zh: '索诺拉沙漠', lon: -112.0},
  {zh: '加利福尼亚湾', lon: -113.8, sea: true}, {zh: '下加利福尼亚半岛', lon: -115.2},
];

const W = 1920, PLAY_X = 690, PX_S = 100, SEA_Y = 690;
const STRIP_H = 172, LAT0 = 29.4, LAT1 = 30.6; // must match draw.ts STRIP
const ROW_DY = [34, 64]; // label baselines below the strip's bottom edge
const HI = 1.22; // label scale while it passes the playhead
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));

const offText = (lat?: number) => {
  if (lat === undefined) return '';
  const d = Math.round(((lat - 30) * 111.2) / 5) * 5;
  return Math.abs(d) < 8 ? '线上' : `${d > 0 ? '北' : '南'} ${Math.abs(d)} km`;
};

type Laid = Place & {t: number; row: number; w: number; off: string};
let laid: Laid[] | null = null;
const NAME_FONT = (k: number) => `600 ${Math.round(19 * k)}px NotoSansSC, sans-serif`;
const AREA_FONT = (k: number) => `500 ${Math.round(17 * k)}px NotoSerifSC, serif`;
const OFF_FONT = (k: number) => `400 ${Math.round(13 * k)}px NotoSansSC, sans-serif`;

/** time each place reaches the playhead (route runs west, lon decreasing, until the Pacific), and a label row
 *  chosen so neighbours do not overlap even when enlarged; a label that fits neither row is left out */
function layout(ctx: CanvasRenderingContext2D, mv: MV): Laid[] {
  if (laid) return laid;
  const P = mv.profile;
  const tEnd = mv.regions.find((r) => r.key === 'ocean_pac')!.t0;
  const out: Laid[] = [];
  const ends = [-1e9, -1e9];
  const items = PLACES.map((p) => {
    let t = 0;
    for (let i = 0; i < P.t.length && P.t[i] < tEnd; i++) if (P.lon[i] >= p.lon) t = P.t[i];
    return {...p, t};
  }).sort((a, b) => a.t - b.t);
  for (const p of items) {
    const off = offText(p.lat);
    ctx.font = p.lat !== undefined ? NAME_FONT(1) : AREA_FONT(1);
    let w = ctx.measureText(p.zh).width;
    ctx.font = OFF_FONT(1);
    w += off ? 8 + ctx.measureText(off).width : 0;
    const x0 = p.t * PX_S - 6;
    const row = x0 > ends[0] + 18 ? 0 : x0 > ends[1] + 18 ? 1 : -1;
    if (row < 0) continue;
    ends[row] = x0 + w * HI + 14;
    out.push({...p, row, w, off});
  }
  laid = out;
  return laid;
}

/** the place nearest the playhead right now (within ±2.5 s of music), for the HUD readout */
export function nearPlace(ctx: CanvasRenderingContext2D | null, mv: MV, t: number) {
  // layered renders draw the HUD without the label canvas: lay the labels out on a scratch canvas then
  if (!laid && typeof document !== 'undefined') layout(ctx ?? document.createElement('canvas').getContext('2d')!, mv);
  if (!laid) return null;
  let best: Laid | null = null, bd = 2.5;
  for (const p of laid) {
    const d = Math.abs(p.t - t);
    if (d < bd) { bd = d; best = p; }
  }
  return best ? {zh: best.zh, off: best.off, k: clamp01(1 - bd / 2.5)} : null;
}

/** x is the music-time position with no push-in zoom, exactly like the satellite strip, so dots stay locked to it */
export function drawPlaces(ctx: CanvasRenderingContext2D, mv: MV, v: View, sy: number, lineAt: (t: number) => [number, number]) {
  if (v.m >= 0.5) return;
  const L = layout(ctx, mv);
  const fade = clamp01(1 - v.m / 0.5) * v.vis * v.stripVis * (1 - 0.75 * v.dark);
  if (fade <= 0) return;
  const bottom = sy + STRIP_H;
  ctx.save();
  ctx.textBaseline = 'alphabetic';
  ctx.textAlign = 'left';
  for (const p of L) {
    const dt = p.t - v.t;
    const x = PLAY_X + dt * PX_S;
    if (x < -300 || x > W + 20) continue;
    const near = Math.exp(-((dt / 1.1) ** 2)); // lit while it passes the playhead
    const a = (fade * clamp01((W + 20 - x) / 160) * clamp01((x + 30) / 150) * (dt > 0 ? 0.55 : 0.72) + fade * 0.28 * near);
    const k = 1 + (HI - 1) * near;
    const ty = bottom + ROW_DY[p.row];
    if (p.lat !== undefined) {
      const u = (p.lat - LAT0) / (LAT1 - LAT0);
      const inside = u >= 0 && u <= 1;
      const dy = sy + 2 + clamp01(u) * STRIP_H; // south up: north is lower
      // tick from the label up into the strip
      ctx.globalAlpha = a;
      ctx.strokeStyle = `rgba(235,240,250,${0.45 + 0.4 * near})`;
      ctx.lineWidth = 1 + 0.6 * near;
      ctx.beginPath(); ctx.moveTo(x, ty - 22 * k); ctx.lineTo(x, inside ? dy + 5 : dy); ctx.stroke();
      if (inside) {
        ctx.beginPath(); ctx.arc(x, dy, 3.2 + 2 * near, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(255,242,220,0.95)'; ctx.fill();
        ctx.beginPath(); ctx.arc(x, dy, 7 + 10 * near, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(255,228,185,${0.25 + 0.6 * near})`; ctx.stroke();
      } else {
        const s = u > 1 ? 1 : -1; // beyond the strip's edge: an arrow pointing out of it
        ctx.beginPath(); ctx.moveTo(x - 5, dy - 6 * s); ctx.lineTo(x, dy); ctx.lineTo(x + 5, dy - 6 * s);
        ctx.strokeStyle = 'rgba(255,240,215,0.9)'; ctx.stroke();
      }
      // while passing: a dotted leader from the strip up to where the place sits on the terrain line
      if (near > 0.05) {
        const [, ly] = lineAt(p.t);
        ctx.globalAlpha = a * near * 0.7;
        ctx.setLineDash([2, 4]);
        ctx.beginPath(); ctx.moveTo(x, sy - 2); ctx.lineTo(x, ly + 8); ctx.stroke();
        ctx.setLineDash([]);
      }
    } else {
      ctx.globalAlpha = a * 0.8;
      ctx.fillStyle = 'rgba(235,240,250,0.7)';
      ctx.fillRect(x - 0.5, ty - 30, 1, 10);
    }
    // label: grows a little and brightens at the playhead, with a warm underline
    ctx.globalAlpha = a;
    ctx.font = p.lat !== undefined ? NAME_FONT(k) : AREA_FONT(k);
    const nw = ctx.measureText(p.zh).width;
    ctx.shadowColor = 'rgba(0,0,0,0.9)'; ctx.shadowBlur = 8;
    ctx.fillStyle = p.lat !== undefined ? `rgba(246,242,232,${0.82 + 0.18 * near})` : `rgba(215,225,240,${0.72 + 0.2 * near})`;
    ctx.fillText(p.zh, x + 7, ty);
    let tw = nw;
    if (p.off) {
      ctx.font = OFF_FONT(k);
      ctx.fillStyle = `rgba(200,210,225,${0.7 + 0.25 * near})`;
      ctx.fillText(p.off, x + 7 + nw + 9, ty);
      tw += 9 + ctx.measureText(p.off).width;
    }
    ctx.shadowBlur = 0;
    if (near > 0.05) {
      const gr = ctx.createLinearGradient(x + 7, 0, x + 7 + tw, 0);
      gr.addColorStop(0, `rgba(255,214,150,${0.95 * near})`);
      gr.addColorStop(1, 'rgba(255,214,150,0)');
      ctx.fillStyle = gr;
      ctx.globalAlpha = fade;
      ctx.fillRect(x + 7, ty + 7, tw * (0.4 + 0.6 * near), 2);
    }
  }
  ctx.restore();
}
