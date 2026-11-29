// 贴图加载：渲染前必须等图片解码完，否则第一批帧会是空白球。
import {useEffect, useState} from 'react';
import {continueRender, delayRender, staticFile} from 'remotion';
import * as THREE from 'three';

const cache = new Map<string, Promise<THREE.Texture>>();

const load = (src: string) => {
  let p = cache.get(src);
  if (!p) {
    p = new Promise<THREE.Texture>((res, rej) => {
      new THREE.TextureLoader().load(
        staticFile(src),
        (t) => {
          t.colorSpace = THREE.SRGBColorSpace;
          t.anisotropy = 8;
          t.generateMipmaps = true;
          t.minFilter = THREE.LinearMipmapLinearFilter;
          res(t);
        },
        undefined,
        rej,
      );
    });
    cache.set(src, p);
  }
  return p;
};

/** 读 public/ 下的图片做贴图；src 为 null 时返回 null（便于先占位）。 */
export function useImageTexture(src: string | null) {
  const [tex, setTex] = useState<THREE.Texture | null>(null);
  const [h] = useState(() => (src ? delayRender('texture ' + src) : null));
  useEffect(() => {
    if (!src || h === null) return;
    load(src)
      .then((t) => {
        setTex(t);
        // 等 React 和 three 都用新贴图画过一帧再放行截图
        requestAnimationFrame(() => requestAnimationFrame(() => continueRender(h)));
      })
      .catch((e) => {
        console.error('texture failed', src, e);
        continueRender(h);
      });
  }, [src, h]);
  return tex;
}

/** 等某个字体真正可用再画 canvas 贴图（canvas 不会自动等 @font-face）。 */
export function useCanvasFont(spec = '700 40px NotoSansSC') {
  const [ready, setReady] = useState(false);
  const [h] = useState(() => delayRender('canvas font ' + spec));
  useEffect(() => {
    // useFonts() 负责注册字体；这里等它加载完再放行
    const tick = () =>
      document.fonts
        .load(spec)
        .then((list) => {
          if (list.length === 0) {
            setTimeout(tick, 50);
            return;
          }
          setReady(true);
          requestAnimationFrame(() => requestAnimationFrame(() => continueRender(h)));
        })
        .catch(() => {
          setReady(true);
          continueRender(h);
        });
    tick();
  }, [spec, h]);
  return ready;
}
