import {AbsoluteFill, Easing, Freeze, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {CSSProperties, ReactNode} from 'react';
import {Video} from '@remotion/media';
import {loadFont as loadHand} from '@remotion/google-fonts/Caveat';
import {loadFont as loadRoman} from '@remotion/google-fonts/Cinzel';
import {LAYOUTS, SHADOW, fadeOut, rise, sans, serif} from './common';
import type {Motion, Pal} from './common';

const hand = loadHand('normal', {weights: ['600'], subsets: ['latin']});
const roman = loadRoman('normal', {weights: ['500', '600'], subsets: ['latin']});

// Composizioni: ognuna decide dove stanno i testi, che forma hanno e come si muovono, non solo i colori.
export type SceneProps = {
  video: string;
  bodyFrames: number;
  hook: string;
  title: string;
  detail: string;
  price: string;
  place: string;
  closing: boolean;
  plateFrom: number;
  plateEnd: number;
  hookEnd: number;
  zoom: number;
  L: (typeof LAYOUTS)['reel'];
  pal: Pal;
  motion: Motion;
};

const ease = Easing.bezier(0.16, 1, 0.3, 1);
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

const Clip = ({video, bodyFrames, zoom, style}: {video: string; bodyFrames: number; zoom: number; style?: CSSProperties}) => {
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, bodyFrames], [1, zoom], clamp);
  return <Video src={staticFile(video)} objectFit="cover" style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${scale})`, transformOrigin: '50% 58%', ...style}} />;
};

// L'ultimo fotogramma del video, fermo: la chiusura resta "dentro" il video invece di cambiare pagina.
const FrozenEnd = ({video, bodyFrames, style}: {video: string; bodyFrames: number; style?: CSSProperties}) => (
  <Freeze frame={0}>
    <Video src={staticFile(video)} trimBefore={Math.max(0, bodyFrames - 3)} volume={0} objectFit="cover" style={{width: '100%', height: '100%', objectFit: 'cover', ...style}} />
  </Freeze>
);

const useSpring = (delay = 0, damping = 12) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return spring({frame: frame - delay, fps, config: {damping, stiffness: 120}});
};

const Scrim = ({children, style}: {children?: ReactNode; style: CSSProperties}) => <div style={{position: 'absolute', pointerEvents: 'none', ...style}}>{children}</div>;

// Una scritta che si disegna a mano sotto un testo.
const HandLine = ({width, t, color, wobble = 8}: {width: number; t: number; color: string; wobble?: number}) => (
  <svg width={width} height={30} viewBox={`0 0 ${width} 30`} style={{display: 'block', overflow: 'visible'}}>
    <path d={`M4 18 C ${width * 0.25} ${18 - wobble}, ${width * 0.6} ${18 + wobble}, ${width - 4} 12`} stroke={color} strokeWidth={6} strokeLinecap="round" fill="none" strokeDasharray={width * 1.1} strokeDashoffset={width * 1.1 * (1 - t)} />
  </svg>
);

// ════════════════════════════════════════════════════════════════════════════
// CORNICE: il video entra in una cornice crema, come una stampa in galleria. Didascalia sotto, titolo sopra.
// Chiusura: una polaroid inclinata col video fermo e la frase scritta a mano.
// ════════════════════════════════════════════════════════════════════════════
const frameBox = (L: SceneProps['L']) => {
  const top = L.topSafe + 62;
  const bottom = 1920 - L.bottomSafe - 236;
  const height = bottom - top;
  const width = Math.min(900, Math.round(height * 0.92));
  return {top, bottom, height, width, left: Math.round((1080 - width) / 2)};
};

const CorniceBody = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const box = frameBox(p.L);
  const t = interpolate(frame, [0, 22], [0, 1], {...clamp, easing: ease});
  const top = interpolate(t, [0, 1], [0, box.top]);
  const left = interpolate(t, [0, 1], [0, box.left]);
  const width = interpolate(t, [0, 1], [1080, box.width]);
  const height = interpolate(t, [0, 1], [1920, box.height]);
  const label = rise(frame, Math.max(22, p.plateFrom), 18);
  const hookOpacity = rise(frame, 18, 14) * fadeOut(frame, p.hookEnd);
  const fontSize = Math.max(20, Math.min(30, Math.floor(880 / Math.max(1, p.hook.length * 0.78))));
  return (
    <AbsoluteFill style={{background: p.pal.paper}}>
      <div style={{position: 'absolute', top, left, width, height, overflow: 'hidden', borderRadius: interpolate(t, [0, 1], [0, 8]), boxShadow: '0 14px 40px rgba(60,40,20,0.28)'}}>
        <Clip video={p.video} bodyFrames={p.bodyFrames} zoom={p.zoom} />
      </div>
      {p.hook.trim() && (
        <div style={{position: 'absolute', top: box.top - 56, left: 0, right: 0, textAlign: 'center', opacity: hookOpacity, fontFamily: sans.fontFamily, fontWeight: 500, fontSize, letterSpacing: 5, textTransform: 'uppercase', color: p.pal.muted, whiteSpace: 'nowrap'}}>
          {p.hook}
        </div>
      )}
      {p.title.trim() && (
        <div style={{position: 'absolute', top: box.bottom + 26, left: box.left, width: box.width, opacity: label, transform: `translateY(${(1 - label) * 24}px)`}}>
          <div style={{height: 3, background: p.pal.ink, width: `${label * 100}%`, marginBottom: 16}} />
          <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 24}}>
            <div>
              <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 52, lineHeight: 1.04, color: p.pal.ink}}>{p.title}</div>
              {p.detail && <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 31, lineHeight: 1.2, color: p.pal.muted, marginTop: 6}}>{p.detail}</div>}
            </div>
            {p.price && <div style={{fontFamily: sans.fontFamily, fontWeight: 500, fontSize: 56, color: p.pal.accent, whiteSpace: 'nowrap'}}>{p.price}</div>}
          </div>
          <div style={{fontFamily: sans.fontFamily, fontSize: 22, letterSpacing: 4, textTransform: 'uppercase', color: p.pal.muted, marginTop: 10}}>{p.place}</div>
        </div>
      )}
    </AbsoluteFill>
  );
};

const CorniceClosing = (p: SceneProps) => {
  const pop = useSpring(2, 14);
  const frame = useCurrentFrame();
  const text = rise(frame, 12, 16);
  return (
    <AbsoluteFill style={{background: p.pal.paper, alignItems: 'center'}}>
      <div style={{position: 'absolute', top: p.L.topSafe + 70, width: 640, height: 800, background: '#fff', padding: '28px 28px 120px', boxShadow: '0 20px 50px rgba(60,40,20,0.3)', transform: `translateY(${(1 - pop) * 500}px) rotate(${-4 + (1 - pop) * 10}deg)`}}>
        <div style={{width: '100%', height: '100%', overflow: 'hidden'}}>
          <FrozenEnd video={p.video} bodyFrames={p.bodyFrames} />
        </div>
        <div style={{position: 'absolute', left: 0, right: 0, bottom: 26, textAlign: 'center', fontFamily: hand.fontFamily, fontWeight: 600, fontSize: 58, color: p.pal.ink}}>{p.title}</div>
      </div>
      <div style={{position: 'absolute', top: p.L.topSafe + 70 + 860, left: 70, right: 70, textAlign: 'center', opacity: text, transform: `translateY(${(1 - text) * 20}px)`}}>
        <div style={{fontFamily: hand.fontFamily, fontWeight: 600, fontSize: 118, lineHeight: 1, color: p.pal.accent}}>Scrivici!</div>
        <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 62, lineHeight: 1.12, color: p.pal.ink, marginTop: 6}}>ti diciamo se è disponibile.</div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 4, textTransform: 'uppercase', color: p.pal.muted, marginTop: 24}}>I Monili Ravenna · {p.place}</div>
      </div>
    </AbsoluteFill>
  );
};

// ════════════════════════════════════════════════════════════════════════════
// COPERTINA: il nome del pezzo enorme, impilato come in una copertina di rivista; dati in verticale sul bordo.
// Chiusura: resta sul video fermo e scuro, con "Scrivici." gigante in basso a sinistra.
// ════════════════════════════════════════════════════════════════════════════
const CopertinaBody = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const words = p.title.toUpperCase().split(/\s+/).filter(Boolean);
  while (words.length > 4) words.splice(words.length - 2, 2, `${words[words.length - 2]} ${words[words.length - 1]}`); // titoli lunghi: si uniscono le ultime parole
  const longest = Math.max(4, ...words.map((w) => w.length));
  const size = Math.min(210, Math.floor(900 / (longest * 0.66)));
  const mastOut = fadeOut(frame, p.hookEnd + 6);
  const vertical = rise(frame, p.plateFrom, 20);
  const data = [p.detail, p.price].filter(Boolean).join('   ·   ');
  return (
    <AbsoluteFill>
      <Clip video={p.video} bodyFrames={p.bodyFrames} zoom={p.zoom} />
      <Scrim style={{inset: 0, background: 'linear-gradient(180deg, rgba(0,0,0,0.55), rgba(0,0,0,0.38) 34%, rgba(0,0,0,0) 56%)', opacity: mastOut}} />
      <div style={{position: 'absolute', left: 64, top: p.L.topSafe + 10, right: 150, opacity: mastOut}}>
        {words.map((w, i) => {
          const t = rise(frame, 3 + i * 5, 16);
          return (
            <div key={i} style={{overflow: 'hidden', lineHeight: 0.9}}>
              <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: size, letterSpacing: 2, color: p.pal.paper, textShadow: SHADOW, transform: `translateY(${(1 - t) * 105}%)`}}>{w}</div>
            </div>
          );
        })}
        {p.hook.trim() && (
          <div style={{marginTop: 22, fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 54, lineHeight: 1.1, color: p.pal.paper, textShadow: SHADOW, opacity: rise(frame, 22, 16)}}>{p.hook}</div>
        )}
      </div>
      {data && (
        <div style={{position: 'absolute', left: 46, top: p.L.topSafe + 300, bottom: p.L.bottomSafe + 40, display: 'flex', alignItems: 'flex-end'}}>
          <div style={{writingMode: 'vertical-rl', transform: 'rotate(180deg)', fontFamily: sans.fontFamily, fontWeight: 500, fontSize: 30, letterSpacing: 7, textTransform: 'uppercase', color: p.pal.paper, textShadow: SHADOW, opacity: vertical * fadeOut(frame, p.plateEnd), whiteSpace: 'nowrap', borderRight: `${6 * vertical}px solid ${p.pal.accent === '#1a1a1a' ? p.pal.paper : p.pal.accent}`, paddingRight: 22}}>
            {data}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

const CopertinaClosing = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const a = rise(frame, 3, 18);
  const b = rise(frame, 12, 18);
  return (
    <AbsoluteFill>
      <FrozenEnd video={p.video} bodyFrames={p.bodyFrames} />
      <Scrim style={{inset: 0, background: 'rgba(8,6,4,0.62)', opacity: interpolate(frame, [0, 10], [0, 1], clamp)}} />
      <div style={{position: 'absolute', left: 64, right: 120, bottom: p.L.bottomSafe + 90}}>
        <div style={{width: 40 + 240 * a, height: 8, background: p.pal.accent === '#1a1a1a' ? p.pal.paper : p.pal.accent, marginBottom: 30}} />
        <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 250, lineHeight: 0.88, color: p.pal.paper, opacity: a, transform: `translateX(${(1 - a) * -80}px)`}}>Scrivici.</div>
        <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 70, color: p.pal.paper, marginTop: 20, opacity: b}}>ti diciamo se è disponibile.</div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 28, letterSpacing: 5, textTransform: 'uppercase', color: 'rgba(251,247,237,0.8)', marginTop: 30, opacity: b}}>I Monili Ravenna · {p.place}</div>
      </div>
    </AbsoluteFill>
  );
};

// ════════════════════════════════════════════════════════════════════════════
// CARTELLINO: frase scritta a mano in alto, un cartellino del prezzo appeso a un filo che dondola.
// Chiusura: il video sfocato e uno scontrino che sale dal basso.
// ════════════════════════════════════════════════════════════════════════════
const CartellinoBody = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const local = Math.max(0, frame - p.plateFrom);
  const drop = spring({frame: local, fps: 30, config: {damping: 9, stiffness: 90}});
  const swing = 9 * Math.exp(-local / 38) * Math.cos(local / 6);
  const tagH = 470;
  const tagW = 470;
  const tagBottom = 1920 - p.L.bottomSafe - 30;
  const tagTop = tagBottom - tagH;
  const holeY = tagTop + 44;
  const tagLeft = 80;
  const cx = tagLeft + tagW / 2;
  const out = fadeOut(frame, p.plateEnd);
  const under = rise(frame, 14, 24);
  return (
    <AbsoluteFill>
      <Clip video={p.video} bodyFrames={p.bodyFrames} zoom={p.zoom} />
      {p.hook.trim() && (
        <div style={{position: 'absolute', left: 80, right: 170, top: p.L.topSafe + 10, opacity: fadeOut(frame, p.hookEnd) * rise(frame, 4, 12), transform: 'rotate(-2.5deg)'}}>
          <div style={{fontFamily: hand.fontFamily, fontWeight: 600, fontSize: 104, lineHeight: 0.98, color: p.pal.paper, textShadow: SHADOW}}>{p.hook}</div>
          <HandLine width={420} t={under} color={p.pal.accent === '#1a1a1a' ? p.pal.paper : p.pal.accent} />
        </div>
      )}
      {p.title.trim() && frame >= p.plateFrom && (
        <div style={{position: 'absolute', left: 0, top: 0, width: 1080, height: 1920, opacity: out, pointerEvents: 'none'}}>
          <div style={{position: 'absolute', left: 0, top: 0, width: 1080, height: 1920, transformOrigin: `${cx}px ${holeY}px`, transform: `translateY(${(drop - 1) * (holeY + 120)}px) rotate(${swing}deg)`}}>
            <div style={{position: 'absolute', left: cx - 2, top: -1200, width: 4, height: holeY + 1200, background: p.pal.paper, boxShadow: '0 0 6px rgba(0,0,0,0.5)'}} />
            <div style={{position: 'absolute', left: tagLeft, top: tagTop, width: tagW, height: tagH, background: p.pal.paper, clipPath: 'polygon(13% 0, 87% 0, 100% 9%, 100% 100%, 0 100%, 0 9%)', boxShadow: '0 12px 30px rgba(0,0,0,0.4)'}} />
            <div style={{position: 'absolute', left: cx - 19, top: holeY - 19, width: 38, height: 38, borderRadius: 19, background: '#1c1612', border: `5px solid ${p.pal.muted}`}} />
            <div style={{position: 'absolute', left: tagLeft + 36, top: tagTop + 92, width: tagW - 72, textAlign: 'center'}}>
              <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 50, lineHeight: 1.04, color: p.pal.ink}}>{p.title}</div>
              <div style={{borderTop: `3px dotted ${p.pal.muted}`, margin: '16px 0 14px'}} />
              {p.detail && <div style={{fontFamily: sans.fontFamily, fontSize: 25, lineHeight: 1.25, color: p.pal.muted}}>{p.detail}</div>}
              {p.price && <div style={{fontFamily: sans.fontFamily, fontWeight: 500, fontSize: 84, lineHeight: 1.1, color: p.pal.accent, marginTop: 8}}>{p.price}</div>}
              <div style={{fontFamily: sans.fontFamily, fontSize: 21, letterSpacing: 3, textTransform: 'uppercase', color: p.pal.muted, marginTop: 6}}>{p.place}</div>
            </div>
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

const CartellinoClosing = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const slide = interpolate(frame, [0, 18], [0, 1], {...clamp, easing: ease});
  const zigzag = `polygon(${Array.from({length: 17}).map((_, i) => `${(i * 100) / 16}% ${i % 2 === 0 ? 100 : 97.5}%`).join(',')}, 100% 0, 0 0)`;
  const dashed = {borderTop: `3px dashed ${p.pal.muted}`, margin: '30px 0'};
  return (
    <AbsoluteFill>
      <FrozenEnd video={p.video} bodyFrames={p.bodyFrames} style={{filter: 'blur(16px) brightness(0.55)', transform: 'scale(1.08)'}} />
      <div style={{position: 'absolute', left: 150, width: 780, top: p.L.topSafe + 40, background: '#fffdf7', padding: '64px 56px 90px', clipPath: zigzag, boxShadow: '0 20px 60px rgba(0,0,0,0.4)', transform: `translateY(${(1 - slide) * 1500}px) rotate(${(1 - slide) * 5 - 1.2}deg)`, textAlign: 'center'}}>
        <div style={{fontFamily: sans.fontFamily, fontWeight: 500, fontSize: 30, letterSpacing: 8, textTransform: 'uppercase', color: p.pal.muted}}>I Monili Ravenna</div>
        <div style={dashed} />
        <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 138, lineHeight: 1, color: p.pal.ink}}>Ti piace?</div>
        <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 64, lineHeight: 1.12, color: p.pal.ink, marginTop: 24}}>Scrivici, ti diciamo se è disponibile.</div>
        <div style={dashed} />
        <div style={{fontFamily: sans.fontFamily, fontSize: 28, letterSpacing: 4, textTransform: 'uppercase', color: p.pal.accent}}>{p.place}</div>
      </div>
    </AbsoluteFill>
  );
};

// ════════════════════════════════════════════════════════════════════════════
// MOSAICO: le tessere di Ravenna coprono lo schermo e si aprono in diagonale sul video. Targhetta rotonda a sigillo.
// Chiusura: le tessere tornano e lasciano al centro la frase.
// ════════════════════════════════════════════════════════════════════════════
const COLS = 6;
const ROWS = 10;

const Tiles = ({pal, mode, speed = 2}: {pal: Pal; mode: 'open' | 'close'; speed?: number}) => {
  const frame = useCurrentFrame();
  const colors = [pal.accent, pal.tile2, pal.tile3];
  return (
    <>
      {Array.from({length: COLS * ROWS}).map((_, i) => {
        const c = i % COLS;
        const r = Math.floor(i / COLS);
        const delay = (c + r) * speed;
        const t = rise(frame, delay, 12);
        const shown = mode === 'open' ? 1 - t : t;
        return <div key={i} style={{position: 'absolute', left: c * 180, top: r * 192, width: 180, height: 192, padding: 4, opacity: shown, transform: `scale(${0.55 + 0.45 * shown}) rotate(${(1 - shown) * (c % 2 ? 14 : -14)}deg)`}}><div style={{width: '100%', height: '100%', background: colors[(c * 2 + r) % 3], borderRadius: 10}} /></div>;
      })}
    </>
  );
};

const MosaicoBody = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const stamp = spring({frame: frame - p.plateFrom, fps: 30, config: {damping: 10, stiffness: 110}});
  const hookIn = rise(frame, 24, 16);
  const accent = p.pal.accent === '#1a1a1a' ? '#1f5f6b' : p.pal.accent;
  const D = 400;
  return (
    <AbsoluteFill>
      <Clip video={p.video} bodyFrames={p.bodyFrames} zoom={p.zoom} />
      {p.hook.trim() && (
        // La frase è fatta di tessere: ogni parola su una tessera colorata, posate una alla volta e un po' storte.
        <div style={{position: 'absolute', left: 60, right: 150, top: p.L.topSafe + 10, display: 'flex', flexWrap: 'wrap', gap: 12, opacity: fadeOut(frame, p.hookEnd)}}>
          {p.hook.trim().split(/\s+/).map((word, i) => {
            const t = spring({frame: frame - 22 - i * 4, fps: 30, config: {damping: 11, stiffness: 140}});
            const bg = [accent, p.pal.tile3 === accent ? p.pal.tile2 : p.pal.tile3, p.pal.tile2][i % 3];
            const light = bg === p.pal.tile2 && p.pal.tile2 === '#c9a24b';
            return (
              <div key={i} style={{background: bg, borderRadius: 10, padding: '10px 24px 14px', fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 70, lineHeight: 1.05, color: light ? p.pal.ink : p.pal.paper, boxShadow: '0 8px 20px rgba(0,0,0,0.22)', opacity: Math.min(1, t * 1.5), transform: `scale(${0.4 + 0.6 * t}) rotate(${(i % 2 ? 2.5 : -2.5) + (1 - t) * (i % 2 ? 20 : -20)}deg)`}}>
                {word}
              </div>
            );
          })}
        </div>
      )}
      {p.title.trim() && frame >= p.plateFrom && (
        <div style={{position: 'absolute', left: 70, bottom: p.L.bottomSafe + 20, width: D, height: D, opacity: fadeOut(frame, p.plateEnd), transform: `scale(${stamp}) rotate(${-9 + (1 - stamp) * -40}deg)`}}>
          <div style={{position: 'absolute', inset: 0, borderRadius: D / 2, background: accent, boxShadow: '0 14px 34px rgba(0,0,0,0.35)'}} />
          <div style={{position: 'absolute', inset: 14, borderRadius: D / 2, border: `5px dashed ${p.pal.paper}`, transform: `rotate(${frame * 0.5}deg)`}} />
          <div style={{position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', textAlign: 'center', padding: '0 58px', color: p.pal.paper}}>
            <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 44, lineHeight: 1.04}}>{p.title}</div>
            {p.price && <div style={{fontFamily: sans.fontFamily, fontWeight: 500, fontSize: 76, lineHeight: 1.15}}>{p.price}</div>}
            {p.detail && <div style={{fontFamily: sans.fontFamily, fontSize: 22, lineHeight: 1.2, opacity: 0.92}}>{p.detail}</div>}
          </div>
        </div>
      )}
      <Sequence durationInFrames={50}>
        <Tiles pal={p.pal} mode="open" />
      </Sequence>
    </AbsoluteFill>
  );
};

const MosaicoClosing = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const band = rise(frame, 16, 14);
  return (
    <AbsoluteFill style={{background: p.pal.paper}}>
      <Tiles pal={p.pal} mode="close" speed={1} />
      <div style={{position: 'absolute', left: 0, right: 0, top: 640, height: 640, background: p.pal.paper, transform: `scaleY(${band})`, display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', textAlign: 'center', padding: '0 80px'}}>
        <div style={{opacity: band, fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 130, lineHeight: 1, color: p.pal.ink}}>Ti piace?</div>
        <div style={{opacity: band, fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 66, lineHeight: 1.12, color: p.pal.ink, marginTop: 22}}>Scrivici, ti diciamo se è disponibile.</div>
        <div style={{opacity: band, fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 4, textTransform: 'uppercase', color: p.pal.muted, marginTop: 28}}>I Monili Ravenna · {p.place}</div>
      </div>
    </AbsoluteFill>
  );
};

// ════════════════════════════════════════════════════════════════════════════
// VETRINA: la scritta della vetrina, scura e dorata. Cornice che si disegna, lettere romane, tutto centrato.
// Chiusura: fondo scuro con la doppia cornice dorata.
// ════════════════════════════════════════════════════════════════════════════
const gold = (pal: Pal) => (pal.accent === '#1a1a1a' ? '#c9a24b' : pal.accent === '#b84e32' ? '#d9a65a' : pal.accent === '#1f5f6b' ? '#c9a24b' : '#d6b25e');
const DARK = '#14110e';
const CREAM = '#f3e7c9';

const FrameLines = ({g, inset = 40, double = true}: {g: string; inset?: number; double?: boolean}) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [0, 36], [0, 1], {...clamp, easing: ease});
  const w = 1080 - inset * 2;
  const h = 1920 - inset * 2;
  const len = 2 * (w + h);
  return (
    <svg width={1080} height={1920} style={{position: 'absolute', inset: 0}}>
      <rect x={inset} y={inset} width={w} height={h} fill="none" stroke={g} strokeWidth={3} strokeDasharray={len} strokeDashoffset={len * (1 - t)} />
      {double && <rect x={inset + 16} y={inset + 16} width={w - 32} height={h - 32} fill="none" stroke={g} strokeOpacity={0.7} strokeWidth={1.5} strokeDasharray={len} strokeDashoffset={len * (1 - t)} />}
    </svg>
  );
};

const VetrinaBody = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const g = gold(p.pal);
  const letters = p.hook.toUpperCase().split('');
  const hookOut = fadeOut(frame, p.hookEnd);
  const plate = rise(frame, p.plateFrom, 20);
  return (
    <AbsoluteFill>
      <Clip video={p.video} bodyFrames={p.bodyFrames} zoom={p.zoom} />
      <Scrim style={{inset: 0, background: 'radial-gradient(ellipse at 50% 50%, rgba(0,0,0,0) 45%, rgba(10,7,4,0.55) 100%)'}} />
      <Scrim style={{left: 0, right: 0, bottom: 0, height: 760, background: 'linear-gradient(0deg, rgba(10,7,4,0.78), rgba(10,7,4,0))', opacity: plate * fadeOut(frame, p.plateEnd)}} />
      <FrameLines g={g} />
      {p.hook.trim() && (
        <div style={{position: 'absolute', left: 90, right: 90, top: p.L.topSafe + 40, textAlign: 'center', opacity: hookOut, fontFamily: roman.fontFamily, fontWeight: 500, fontSize: letters.length > 30 ? 36 : 44, letterSpacing: 7, color: g, lineHeight: 1.35, textShadow: SHADOW}}>
          <span style={{opacity: rise(frame, 10, 10)}}>◆ </span>
          {letters.map((ch, i) => <span key={i} style={{opacity: rise(frame, 12 + i * 1.3, 6)}}>{ch}</span>)}
          <span style={{opacity: rise(frame, 12 + letters.length * 1.3, 8)}}> ◆</span>
        </div>
      )}
      {p.title.trim() && (
        <div style={{position: 'absolute', left: 100, right: 100, bottom: p.L.bottomSafe + 50, textAlign: 'center', opacity: plate * fadeOut(frame, p.plateEnd), transform: `translateY(${(1 - plate) * 30}px)`}}>
          <div style={{fontFamily: roman.fontFamily, fontWeight: 600, fontSize: 56, letterSpacing: 4, color: CREAM, textTransform: 'uppercase', textShadow: SHADOW}}>{p.title}</div>
          <div style={{display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 16, margin: '14px 0'}}>
            <div style={{height: 2, width: 150 * plate, background: g}} />
            <div style={{color: g, fontSize: 22}}>◆</div>
            <div style={{height: 2, width: 150 * plate, background: g}} />
          </div>
          {p.detail && <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 36, color: CREAM, textShadow: SHADOW}}>{p.detail}</div>}
          <div style={{display: 'flex', justifyContent: 'center', alignItems: 'baseline', gap: 30, marginTop: 10}}>
            {p.price && <span style={{fontFamily: roman.fontFamily, fontWeight: 600, fontSize: 64, color: g}}>{p.price}</span>}
            <span style={{fontFamily: sans.fontFamily, fontSize: 22, letterSpacing: 4, textTransform: 'uppercase', color: 'rgba(243,231,201,0.85)'}}>{p.place}</span>
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

const VetrinaClosing = (p: SceneProps) => {
  const frame = useCurrentFrame();
  const g = gold(p.pal);
  const a = rise(frame, 8, 18);
  const b = rise(frame, 18, 18);
  return (
    <AbsoluteFill style={{background: DARK, justifyContent: 'center', alignItems: 'center', textAlign: 'center', padding: '0 120px'}}>
      <FrameLines g={g} />
      <div style={{opacity: a, fontFamily: roman.fontFamily, fontWeight: 500, fontSize: 34, letterSpacing: 10, color: g, textTransform: 'uppercase'}}>I Monili Ravenna</div>
      <div style={{display: 'flex', alignItems: 'center', gap: 16, margin: '34px 0', opacity: a}}>
        <div style={{height: 2, width: 140 * a, background: g}} />
        <div style={{color: g, fontSize: 22}}>◆</div>
        <div style={{height: 2, width: 140 * a, background: g}} />
      </div>
      <div style={{opacity: b, transform: `translateY(${(1 - b) * 24}px)`, fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 96, lineHeight: 1.1, color: CREAM}}>Scrivici, ti diciamo se è disponibile.</div>
      <div style={{opacity: b, marginTop: 50, fontFamily: roman.fontFamily, fontWeight: 500, fontSize: 30, letterSpacing: 6, color: g, textTransform: 'uppercase'}}>{p.place}</div>
    </AbsoluteFill>
  );
};

export const SCHEMES = {
  cornice: {Body: CorniceBody, Closing: CorniceClosing},
  copertina: {Body: CopertinaBody, Closing: CopertinaClosing},
  cartellino: {Body: CartellinoBody, Closing: CartellinoClosing},
  mosaico: {Body: MosaicoBody, Closing: MosaicoClosing},
  vetrina: {Body: VetrinaBody, Closing: VetrinaClosing},
};
