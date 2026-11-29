// 夜光地球：NASA Black Marble（公有领域）贴在球上，加内缘辉光和外圈大气光晕、星空、地点标记。
// 只放 three 对象，要放进 <ThreeCanvas> 里用。相机由调用方的 CamRig 控制。
import React, {useMemo} from 'react';
import {useThree} from '@react-three/fiber';
import * as THREE from 'three';
import {V3, faceRot, hash, ll2v} from './geo';

const RIM_VS = /* glsl */ `
varying vec3 vN; varying vec3 vP;
void main(){
  vN = normalize(normalMatrix * normal);
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vP = mv.xyz;
  gl_Position = projectionMatrix * mv;
}`;

// 内缘：贴着地表的一圈蓝光，越靠边越亮（菲涅尔）
const RIM_FS = /* glsl */ `
uniform vec3 uColor; uniform float uGain; uniform float uPow;
varying vec3 vN; varying vec3 vP;
void main(){
  vec3 V = normalize(-vP);
  float f = 1.0 - max(dot(vN, V), 0.0);
  float a = pow(f, uPow) * uGain;
  gl_FragColor = vec4(uColor * a, a);
}`;

// 外圈：大一号的球只画背面。投影边缘处 dot=0（透明），往地球边缘 dot→−0.45 时最亮。
const HALO_FS = /* glsl */ `
uniform vec3 uColor; uniform float uGain; uniform float uEdge;
varying vec3 vN; varying vec3 vP;
void main(){
  vec3 V = normalize(-vP);
  float d = clamp(-dot(vN, V) / uEdge, 0.0, 1.0);
  float a = pow(d, 3.0) * uGain;
  gl_FragColor = vec4(uColor * a, a);
}`;

const shader = (fs: string, u: Record<string, THREE.IUniform>, side: THREE.Side) =>
  new THREE.ShaderMaterial({
    vertexShader: RIM_VS,
    fragmentShader: fs,
    uniforms: u,
    side,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });

export type Pin = {lat: number; lon: number; p: number; pulse?: number; color?: string};

export const NightEarth: React.FC<{
  tex: THREE.Texture | null;
  center: [number, number]; // 正对相机的 (lat, lon)
  pos?: V3; // 球心
  radius?: number;
  gain?: number; // 灯光亮度倍数
  vis?: number; // 0–1 整体可见度
  atmo?: string;
  pins?: Pin[];
}> = ({tex, center, pos = [0, 0, 0], radius = 1, gain = 1.25, vis = 1, atmo = '#5aa2ff', pins = []}) => {
  const rot = faceRot(center[0], center[1]);
  const earthMat = useMemo(() => new THREE.MeshBasicMaterial({color: '#ffffff', transparent: true}), []);
  if (earthMat.map !== tex) {
    earthMat.map = tex;
    earthMat.needsUpdate = true;
  }
  earthMat.color.setScalar(gain);
  earthMat.opacity = vis;
  const rim = useMemo(
    () =>
      shader(
        RIM_FS,
        {uColor: {value: new THREE.Color(atmo)}, uGain: {value: 1.1}, uPow: {value: 4.0}},
        THREE.FrontSide,
      ),
    [atmo],
  );
  const halo = useMemo(
    () =>
      shader(
        HALO_FS,
        {uColor: {value: new THREE.Color(atmo)}, uGain: {value: 0.9}, uEdge: {value: 0.42}},
        THREE.BackSide,
      ),
    [atmo],
  );
  rim.uniforms.uGain.value = 1.1 * vis;
  halo.uniforms.uGain.value = 0.9 * vis;
  return (
    <group position={pos} scale={radius}>
      <group rotation={rot}>
        <mesh material={earthMat}>
          <sphereGeometry args={[1, 192, 96]} />
        </mesh>
        {pins.map((pin, i) => (
          <PinRing key={i} {...pin} />
        ))}
      </group>
      <mesh material={rim}>
        <sphereGeometry args={[1.003, 128, 64]} />
      </mesh>
      <mesh material={halo}>
        <sphereGeometry args={[1.11, 128, 64]} />
      </mesh>
    </group>
  );
};

/** 地表上的脉冲圆环 + 中心亮点（随地球一起转）。p: 0→1 出现。 */
const PinRing: React.FC<Pin> = ({lat, lon, p, pulse = 0, color = '#ffb347'}) => {
  const at = ll2v(lat, lon, 1.004);
  const q = useMemo(() => {
    const m = new THREE.Object3D();
    m.position.set(...at);
    m.lookAt(at[0] * 2, at[1] * 2, at[2] * 2);
    return m.quaternion.clone();
  }, [at[0], at[1], at[2]]);
  if (p <= 0) return null;
  const ph = (pulse % 45) / 45; // 1.5 s 一次脉冲
  return (
    <group position={at} quaternion={q}>
      <mesh scale={0.012 + 0.006 * p}>
        <circleGeometry args={[1, 32]} />
        <meshBasicMaterial color={color} transparent opacity={p} depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
      <mesh scale={(0.02 + 0.07 * ph) * p}>
        <ringGeometry args={[0.82, 1, 64]} />
        <meshBasicMaterial color={color} transparent opacity={(1 - ph) * p} depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
      <mesh scale={0.03 * p}>
        <ringGeometry args={[0.9, 1, 64]} />
        <meshBasicMaterial color={color} transparent opacity={0.8 * p} depthWrite={false} />
      </mesh>
    </group>
  );
};

/** 远处星空：固定在相机周围的大球面上，亮度有差别。 */
export const Stars: React.FC<{n?: number; r?: number; vis?: number}> = ({n = 2400, r = 300, vis = 1}) => {
  const geo = useMemo(() => {
    const p = new Float32Array(n * 3);
    const c = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const u = hash(i * 3.1) * 2 - 1;
      const a = hash(i * 7.7) * Math.PI * 2;
      const s = Math.sqrt(1 - u * u);
      p.set([Math.cos(a) * s * r, u * r, Math.sin(a) * s * r], i * 3);
      const b = 0.25 + 0.75 * Math.pow(hash(i * 13.3), 3);
      c.set([b, b, b * (0.9 + 0.1 * hash(i))], i * 3);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    g.setAttribute('color', new THREE.BufferAttribute(c, 3));
    return g;
  }, [n, r]);
  return (
    <points geometry={geo}>
      <pointsMaterial size={1.6} sizeAttenuation={false} vertexColors transparent opacity={vis} depthWrite={false} />
    </points>
  );
};

/** 相机：位置 + 注视点 + 视角。每帧由合成算好传进来。 */
export const CamRig: React.FC<{pos: V3; look: V3; fov: number; roll?: number; bg?: string | null}> = ({pos, look, fov, roll = 0, bg = '#000000'}) => {
  const {camera, scene} = useThree();
  scene.background = bg ? new THREE.Color(bg) : null;
  const c = camera as THREE.PerspectiveCamera;
  c.fov = fov;
  c.near = 0.01;
  c.far = 1000;
  c.position.set(...pos);
  c.up.set(Math.sin(roll), Math.cos(roll), 0);
  c.lookAt(...look);
  c.updateProjectionMatrix();
  return null;
};
