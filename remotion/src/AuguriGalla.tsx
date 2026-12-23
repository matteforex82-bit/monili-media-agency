import {AbsoluteFill, Audio, Easing, Img, Sequence, interpolate, random, staticFile, useCurrentFrame} from 'remotion';
import {useLayoutEffect, useMemo, useRef} from 'react';
import {Video} from '@remotion/media';
import {rise, sans, serif, fadeOut, SHADOW} from './common';

// Reel di auguri: dalla pietra in primo piano si arretra fino a scoprire che è il centro
// di un cielo di mosaico, blu e oro come quello di Galla Placidia a Ravenna.
export type AuguriProps = {
  frase1: string;
  frase2: string;
  auguri: string;
  firma: string;
  grazie: string;
  musica?: string;
};

export const AUGURI_FRAMES = 372; // 12,4 s a 30 fps
const W = 1080;
const H = 1920;
const CX = 540;
const CY = 690;
const MED = 158; // raggio della pietra a camera ferma
const TILE = 19;
const PULL = 118; // fotogramma in cui la camera comincia ad arretrare (ancora coperta dallo zaffiro)
const PULL_END = 236;

const BLUES = ['#0f2a6b', '#12327d', '#0c2259', '#173f8f', '#0a1d4d', '#1a4a9a', '#10306f', '#1d5aa0'];
const GOLDS = ['#d9a441', '#c98f2c', '#e6bb5e', '#b97e24', '#efcd7c', '#d2993a'];

type T = {x: number; y: number; a: number; w: number; h: number; s: number; r: number; seed: number; star: number};

const sprite = (color: string, seed: number) => {
  const c = document.createElement('canvas');
  c.width = c.height = 96;
  const g = c.getContext('2d')!;
  // bordo irregolare, come una tessera tagliata a mano
  const j = (i: number) => 3 + random(`j${seed}-${i}`) * 9;
  g.beginPath();
  g.moveTo(j(0), j(1));
  g.lineTo(96 - j(2), j(3));
  g.lineTo(96 - j(4), 96 - j(5));
  g.lineTo(j(6), 96 - j(7));
  g.closePath();
  g.clip();
  g.fillStyle = color;
  g.fillRect(0, 0, 96, 96);
  for (let i = 0; i < 70; i++) {
    g.fillStyle = random(`k${seed}-${i}`) > 0.5 ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.07)';
    g.beginPath();
    g.ellipse(random(`x${seed}-${i}`) * 96, random(`y${seed}-${i}`) * 96, 4 + random(`w${seed}-${i}`) * 18, 2 + random(`h${seed}-${i}`) * 7, random(`r${seed}-${i}`) * 3, 0, 7);
    g.fill();
  }
  const l = g.createLinearGradient(0, 0, 96, 96);
  l.addColorStop(0, 'rgba(255,255,255,0.30)');
  l.addColorStop(0.35, 'rgba(255,255,255,0.03)');
  l.addColorStop(1, 'rgba(0,0,0,0.34)');
  g.fillStyle = l;
  g.fillRect(0, 0, 96, 96);
  return c;
};

const build = () => {
  const stars: {x: number; y: number; r: number; d: number; rot: number}[] = [];
  // cerchi di stelle che crescono verso l'esterno, come nella cupola
  const rings: [number, number, number][] = [[285, 9, 44], [415, 11, 58], [575, 13, 74], [765, 15, 92], [990, 17, 112], [1250, 19, 132]];
  rings.forEach(([rad, n, r], k) => {
    for (let i = 0; i < n; i++) {
      const a = ((i + (k % 2) * 0.5) / n) * Math.PI * 2 - Math.PI / 2;
      stars.push({x: Math.cos(a) * rad, y: Math.sin(a) * rad, r, d: rad, rot: a});
    }
  });
  const tiles: T[] = [];
  // cornice d'oro attorno alla pietra
  for (let k = 0; k < 2; k++) {
    const rad = MED + 9 + k * 17;
    const n = Math.round((2 * Math.PI * rad) / 17);
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      tiles.push({x: Math.cos(a) * rad, y: Math.sin(a) * rad, a, w: 17, h: 17, s: 100 + Math.floor(random(`o${k}${i}`) * GOLDS.length), r: rad, seed: random(`os${k}${i}`), star: 1});
    }
  }
  for (let rad = MED + 44; rad < 1420; rad += TILE) {
    const n = Math.round((2 * Math.PI * rad) / TILE);
    const off = random(`off${rad}`) * 6;
    for (let i = 0; i < n; i++) {
      const a = ((i + off) / n) * Math.PI * 2;
      const x = Math.cos(a) * rad;
      const y = Math.sin(a) * rad;
      if (Math.abs(x) > 700 || y < -860 || y > 1400) continue;
      tiles.push({x, y, a, w: TILE * (0.94 + 0.12 * random(`w${rad}${i}`)), h: TILE, s: Math.floor(random(`c${rad}${i}`) * BLUES.length), r: rad, seed: random(`s${rad}${i}`), star: 0});
    }
  }
  // ogni stella: un cuore e otto raggi di tessere che si assottigliano
  stars.forEach((st, si) => {
    if (Math.abs(st.x) > 720 || st.y < -880 || st.y > 1400) return;
    const q = st.r;
    for (let p = 0; p < 8; p++) {
      const a = st.rot + (p / 8) * Math.PI * 2;
      const long = p % 2 === 0 ? 1 : 0.76;
      [[0.32, 0.25], [0.56, 0.2], [0.77, 0.14], [0.94, 0.085]].forEach(([d, w], i) => {
        tiles.push({x: st.x + Math.cos(a) * q * d * long, y: st.y + Math.sin(a) * q * d * long, a, w: q * w, h: q * 0.225 * long, s: 100 + Math.floor(random(`g${si}${p}${i}`) * GOLDS.length), r: st.d, seed: random(`gs${si}${p}${i}`), star: 2});
      });
    }
    tiles.push({x: st.x, y: st.y, a: st.rot, w: q * 0.36, h: q * 0.36, s: 104, r: st.d, seed: random(`h${si}`), star: 2});
  });
  return tiles;
};

const camera = (frame: number) => {
  const t = interpolate(frame, [PULL, PULL_END], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.bezier(0.5, 0, 0.12, 1)});
  const z = Math.exp(Math.log(7.4) * (1 - t)) * interpolate(frame, [PULL_END - 30, AUGURI_FRAMES], [1.05, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return {z, t, cy: 960 + (CY - 960) * t, rot: 0.1 * (1 - t) - frame * 0.00022};
};

const Cielo = () => {
  const frame = useCurrentFrame();
  const ref = useRef<HTMLCanvasElement>(null);
  const tiles = useMemo(build, []);
  const sprites = useMemo(() => {
    const m: Record<number, HTMLCanvasElement> = {};
    BLUES.forEach((c, i) => (m[i] = sprite(c, i)));
    GOLDS.forEach((c, i) => (m[100 + i] = sprite(c, 100 + i)));
    return m;
  }, []);
  const {z, cy, rot} = camera(frame);

  useLayoutEffect(() => {
    const g = ref.current!.getContext('2d')!;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
    g.fillStyle = '#050b20'; // la malta tra le tessere
    g.fillRect(0, 0, W, H);
    const cr = Math.cos(rot);
    const sr = Math.sin(rot);
    // la luce parte dalla pietra e accende il cielo verso l'esterno
    const wave = interpolate(frame, [PULL + 14, PULL_END + 34], [120, 1650], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    for (const t of tiles) {
      const x = CX + (t.x * cr - t.y * sr) * z;
      const y = cy + (t.x * sr + t.y * cr) * z;
      const m = 26 * z;
      if (x < -m || x > W + m || y < -m || y > H + m) continue;
      const lit = Math.min(1, Math.max(0, (wave - t.r - t.seed * 130) / 150));
      const e = lit * lit * (3 - 2 * lit);
      // ogni tessera è inclinata un po' a caso: prende luce in momenti diversi, senza scintille
      const facet = 0.5 + 0.5 * Math.sin(t.seed * 40 + frame * 0.045 + t.a * 2);
      const glow = t.star ? 0.12 + e * (0.68 + 0.2 * facet) : 0.3 + e * (0.32 + 0.34 * facet);
      const pop = t.star === 2 ? 0.8 + 0.2 * e : 1;
      const a = t.a + rot;
      const c = Math.cos(a) * z;
      const s = Math.sin(a) * z;
      g.globalAlpha = Math.min(1, glow);
      g.setTransform(c, s, -s, c, x, y);
      g.drawImage(sprites[t.s], (-t.h * pop) / 2, (-t.w * pop) / 2, t.h * pop, t.w * pop);
    }
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
  }, [frame, tiles, sprites, z, cy, rot]);

  return <canvas ref={ref} width={W} height={H} style={{position: 'absolute', inset: 0}} />;
};

const Pietra = () => {
  const frame = useCurrentFrame();
  const {z, cy, rot} = camera(frame);
  const d = MED * 2 * z;
  return (
    <div style={{position: 'absolute', left: CX - d / 2, top: cy - d / 2, width: d, height: d, borderRadius: '50%', overflow: 'hidden', transform: `rotate(${rot}rad)`, boxShadow: `inset 0 0 ${26 * z}px rgba(0,0,0,0.8)`}}>
      <Video name="Ametista" src={staticFile('auguri/ametista.mp4')} muted style={{width: '100%', height: '100%', objectFit: 'cover'}} />
      <div style={{position: 'absolute', inset: 0, borderRadius: '50%', boxShadow: `inset 0 0 ${20 * z}px ${3 * z}px rgba(5,11,32,0.75)`}} />
    </div>
  );
};

const Frase = ({text, until}: {text: string; until: number}) => {
  const frame = useCurrentFrame();
  return (
    <div style={{position: 'absolute', left: 0, right: 0, top: 960, height: 960, opacity: fadeOut(frame, until)}}>
      <div style={{position: 'absolute', inset: 0, background: 'linear-gradient(rgba(8,4,20,0), rgba(8,4,20,0.72) 45%, rgba(8,4,20,0.72) 65%, rgba(8,4,20,0.4))'}} />
      <div style={{position: 'absolute', left: 80, right: 180, bottom: 440, whiteSpace: 'pre-line', fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 124, lineHeight: 1.02, color: '#fbf7ed', textShadow: SHADOW}}>
        {text.split(/(\n)| /).filter(Boolean).map((w, i) => {
          if (w === '\n') return <br key={i} />;
          const t = rise(frame, 2 + i * 3, 14);
          return <span key={i} style={{display: 'inline-block', marginRight: '0.26em', opacity: t, transform: `translateY(${(1 - t) * 24}px)`}}>{w}</span>;
        })}
      </div>
    </div>
  );
};

const Ripresa = ({src, from, to}: {src: string; from: number; to: number}) => {
  const frame = useCurrentFrame();
  const style = {width: '100%', height: '100%', objectFit: 'cover' as const, transform: `scale(${interpolate(frame, [0, 50], [from, to])})`};
  return src.endsWith('.mp4') ? <Video src={staticFile(src)} muted style={style} /> : <Img src={staticFile(src)} style={style} />;
};

const Auguri = ({auguri, firma, grazie}: AuguriProps) => {
  const frame = useCurrentFrame();
  const a = rise(frame, 0, 30);
  const l = rise(frame, 16, 26);
  const b = rise(frame, 24, 24);
  const c = rise(frame, 40, 24);
  return (
    <AbsoluteFill>
      <div style={{position: 'absolute', left: 0, right: 0, top: 960, bottom: 0, opacity: a, background: 'linear-gradient(rgba(4,9,28,0), rgba(4,9,28,0.86) 24%, rgba(4,9,28,0.86) 60%, rgba(4,9,28,0.35))'}} />
      <div style={{position: 'absolute', left: 60, right: 60, top: 1110, textAlign: 'center', color: '#fbf7ed'}}>
        <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 172, lineHeight: 1, opacity: a, transform: `translateY(${(1 - a) * 30}px)`}}>{auguri}</div>
        <div style={{width: 200 * l, height: 4, background: '#d9a441', margin: '34px auto 30px'}} />
        <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 56, lineHeight: 1.15, opacity: b}}>{grazie}</div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 32, letterSpacing: 5, textTransform: 'uppercase', marginTop: 34, color: '#e6bb5e', opacity: c}}>{firma}</div>
      </div>
    </AbsoluteFill>
  );
};

export const AuguriGalla = (p: AuguriProps) => (
  <AbsoluteFill style={{background: '#050b20'}}>
    <Cielo />
    <Pietra />
    <Sequence name="Topazio" from={62} durationInFrames={38}>
      <Ripresa src="auguri/topazio.jpg" from={1.12} to={1} />
    </Sequence>
    <Sequence name="Zaffiro" from={100} durationInFrames={38}>
      <Ripresa src="auguri/zaffiro.mp4" from={1} to={1.12} />
    </Sequence>
    <Sequence name="Frase 1" durationInFrames={62}><Frase text={p.frase1} until={62} /></Sequence>
    <Sequence name="Frase 2" from={64} durationInFrames={74}><Frase text={p.frase2} until={74} /></Sequence>
    <Sequence name="Auguri" from={PULL_END - 14}><Auguri {...p} /></Sequence>
    {p.musica ? (
      <Audio src={staticFile(p.musica)} volume={(f) => interpolate(f, [0, 8, AUGURI_FRAMES - 40, AUGURI_FRAMES - 1], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})} />
    ) : null}
  </AbsoluteFill>
);
