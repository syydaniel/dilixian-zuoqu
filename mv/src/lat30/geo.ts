// 地球坐标工具（本期 NightEarth / OrbitZoom 用）。
// three.js SphereGeometry 的 UV 和等距圆柱投影（equirectangular）贴图对齐方式：
//   u=0 → 经度 −180°，落在 −X；u=0.5 → 经度 0°，落在 +X；经度 −90° 落在 +Z；经度 +90° 落在 −Z。
import * as THREE from 'three';

export type V3 = [number, number, number];

/** 纬经度 → 球面上的点（半径 r，球心在原点，未旋转的地球）。 */
export const ll2v = (lat: number, lon: number, r = 1): V3 => {
  const phi = ((lon + 180) / 360) * Math.PI * 2;
  const theta = ((90 - lat) / 180) * Math.PI;
  return [-r * Math.cos(phi) * Math.sin(theta), r * Math.cos(theta), r * Math.sin(phi) * Math.sin(theta)];
};

/**
 * 让 (lat, lon) 正对 +Z（朝着相机）时地球需要的欧拉角，北方朝上。
 * 推导：经度 −90° 本来在 +Z，所以绕 Y 转 −(lon+90)°；再绕 X 转 +lat°。three 的 'XYZ' 顺序 = 先 Y 后 X。
 */
export const faceRot = (lat: number, lon: number): V3 => [
  THREE.MathUtils.degToRad(lat),
  -THREE.MathUtils.degToRad(lon + 90),
  0,
];

/** 两组经纬度之间按最短经度差插值（跨 180° 不绕远路）。 */
export const lerpLL = (a: [number, number], b: [number, number], t: number): [number, number] => {
  let dl = b[1] - a[1];
  if (dl > 180) dl -= 360;
  if (dl < -180) dl += 360;
  return [a[0] + (b[0] - a[0]) * t, a[1] + dl * t];
};

/** 确定性伪随机（渲染逐帧一致，不能用 Math.random）。 */
export const hash = (n: number) => {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
};

/** 斐波那契球面均匀分布的第 i 个点（共 n 个），单位向量。 */
export const fib = (i: number, n: number): V3 => {
  const y = 1 - (2 * (i + 0.5)) / n;
  const r = Math.sqrt(1 - y * y);
  const a = i * Math.PI * (3 - Math.sqrt(5));
  return [Math.cos(a) * r, y, Math.sin(a) * r];
};

// 本期用到的地点（坐标取城市中心，〔待核验〕：正式片前对照 WHO 通报里的卫生区）
export const PLACES = {
  bunia: {lat: 1.5594, lon: 30.2522, zh: '布尼亚', note: '刚果（金）伊图里省省会'},
  shanghai: {lat: 31.2304, lon: 121.4737, zh: '上海'},
  khartoum: {lat: 15.5007, lon: 32.5599, zh: '喀土穆'},
} as const;
