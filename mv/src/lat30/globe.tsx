// Night Earth (NASA Black Marble) with the 30°N parallel drawn on it: a small orientation globe for the HUD,
// and the big polar view for the ring (seen from above the North Pole the 30°N ring is a circle, angle = longitude).
import React, {useMemo} from 'react';
import {ThreeCanvas} from '@remotion/three';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {CamRig, NightEarth} from './NightEarth';
import {faceRot, ll2v} from './geo';

const parallel = (lat: number, lon0: number, lon1: number, r: number) => {
  // west-going arc from lon0 to lon1 (lon decreasing, wraps through ±180)
  let span = lon0 - lon1;
  if (span < 0) span += 360;
  const n = Math.max(2, Math.ceil(span * 2));
  const p: number[] = [];
  for (let i = 0; i <= n; i++) {
    const lon = lon0 - (span * i) / n;
    p.push(...ll2v(lat, lon, r));
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  return g;
};

const Ring: React.FC<{lonStart: number; lonNow: number; r?: number; dim?: number; done?: boolean}> = ({lonStart, lonNow, r = 1.004, dim = 1, done}) => {
  const full = useMemo(() => parallel(30, 180, -180, r), [r]);
  const passed = useMemo(() => (done ? parallel(30, 180, -180, r) : parallel(30, lonStart, lonNow, r)), [lonStart, lonNow, r, done]);
  return (
    <>
      <line>
        <primitive object={full} attach="geometry" />
        <lineBasicMaterial color="#8fb6ff" transparent opacity={0.35 * dim} depthWrite={false} />
      </line>
      <line>
        <primitive object={passed} attach="geometry" />
        <lineBasicMaterial color="#ffd27a" transparent opacity={0.95 * dim} depthWrite={false} />
      </line>
    </>
  );
};

/** HUD globe: faces the current position, ring + dot */
export const MiniGlobe: React.FC<{tex: THREE.Texture; lon: number; lonStart: number; size: number; vis: number; done?: boolean}> = ({tex, lon, lonStart, size, vis, done}) => {
  const center: [number, number] = [22, lon];
  const rot = faceRot(center[0], center[1]);
  const dot = ll2v(30, lon, 1.01);
  if (vis <= 0) return null;
  return (
    <ThreeCanvas width={size} height={size} style={{opacity: vis}} gl={{antialias: true, alpha: true, preserveDrawingBuffer: true}}>
      <CamRig pos={[0, 0, 3.35]} look={[0, 0, 0]} fov={40} bg={null} />
      <NightEarth tex={tex} center={center} gain={1.5} />
      <group rotation={rot}>
        <Ring lonStart={lonStart} lonNow={lon} done={done} />
        <mesh position={dot}>
          <sphereGeometry args={[0.032, 16, 16]} />
          <meshBasicMaterial color="#ffffff" />
        </mesh>
        <mesh position={dot}>
          <sphereGeometry args={[0.07, 16, 16]} />
          <meshBasicMaterial color="#ffd9a0" transparent opacity={0.35} depthWrite={false} blending={THREE.AdditiveBlending} />
        </mesh>
      </group>
    </ThreeCanvas>
  );
};

/**
 * Polar view for the ring scene. Camera straight above the North Pole; the globe is turned so that lonTop is at the top
 * of the screen, so going west = clockwise, exactly like the 2D ring drawn on top of it.
 * radiusPx: on-screen radius of the globe (orthographic-like long lens).
 */
export const PolarGlobe: React.FC<{tex: THREE.Texture; lonTop: number; lonNow: number; lonStart: number; radiusPx: number; vis: number; cx: number; cy: number; W: number; H: number; done?: boolean}> = ({
  tex, lonTop, lonNow, lonStart, radiusPx, vis, cx, cy, W, H, done,
}) => {
  const mat = useMemo(() => new THREE.MeshBasicMaterial({color: '#ffffff', transparent: true}), []);
  if (mat.map !== tex) { mat.map = tex; mat.needsUpdate = true; }
  mat.color.setScalar(1.45);
  mat.opacity = vis;
  if (vis <= 0) return null;
  // long lens: fov 8°, distance so that a unit sphere spans radiusPx
  const fov = 8;
  const dist = (H / 2) / radiusPx / Math.tan(((fov / 2) * Math.PI) / 180);
  // screen offset of the globe centre (shift the camera's look target)
  const k = 1 / radiusPx;
  const ox = (cx - W / 2) * k, oz = (cy - H / 2) * k;
  const dot = ll2v(30, lonNow, 1.01);
  return (
    <ThreeCanvas width={W} height={H} style={{position: 'absolute', left: 0, top: 0}} gl={{antialias: true, alpha: true, preserveDrawingBuffer: true}}>
      <PolarCam pos={[-ox, dist, -oz]} look={[-ox, 0, -oz]} fov={fov} />
      <group rotation={[0, -((lonTop - 90) * Math.PI) / 180, 0]}>
        <mesh material={mat}>
          <sphereGeometry args={[1, 192, 96]} />
        </mesh>
        <Ring lonStart={lonStart} lonNow={lonNow} r={1.006} dim={vis} done={done} />
        <mesh position={dot}>
          <sphereGeometry args={[0.018, 16, 16]} />
          <meshBasicMaterial color="#ffffff" transparent opacity={vis} />
        </mesh>
      </group>
    </ThreeCanvas>
  );
};

/** CamRig assumes +Y up; a camera looking straight down needs up = -Z (lon +90 at the top before rotation). */
const PolarCam: React.FC<{pos: [number, number, number]; look: [number, number, number]; fov: number}> = ({pos, look, fov}) => {
  const {camera, scene} = useThree();
  scene.background = null;
  const c = camera as THREE.PerspectiveCamera;
  c.fov = fov; c.near = 0.1; c.far = 1000;
  c.position.set(...pos);
  c.up.set(0, 0, -1);
  c.lookAt(...look);
  c.updateProjectionMatrix();
  return null;
};
export {faceRot};
