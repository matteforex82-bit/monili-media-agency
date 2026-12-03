import {AbsoluteFill, Easing, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Video} from '@remotion/media';
import {serif, sans} from './common';

// Reel ASMR: bracciale in argento 925 con pietra di luna, cristallo di rocca e perle.
// 0-11 s velluto (video B) · 10-20 s al polso (video A) · 18,5-22 s cartolina finale.

const GOLD = '#d8b86a';
const PAPER = '#fbf7ed';
const INK = '#1d1a14';
const TERRA = '#b84e32';

export const BRACCIALE_FRAMES = 705;

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const ease = Easing.bezier(0.16, 1, 0.3, 1);
const t = (frame: number, a: number, b: number) => interpolate(frame, [a, b], [0, 1], {...clamp, easing: ease});
const win = (frame: number, a: number, b: number, fade = 12) =>
  interpolate(frame, [a, a + fade, b - fade, b], [0, 1, 1, 0], clamp);

const shadow = '0 2px 22px rgba(0,0,0,0.75)';

// ── video con lenta spinta in avanti ─────────────────────────────────────────
const Clip = ({src, frames, trimBefore = 0, fadeIn = 0, fadeOut = 0, offsetY = 0}: {src: string; frames: number; trimBefore?: number; fadeIn?: number; fadeOut?: number; offsetY?: number}) => {
  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, frames], [1, 1.07], clamp);
  const opacity = fadeIn ? interpolate(frame, [0, fadeIn], [0, 1], clamp) : 1;
  return (
    <AbsoluteFill style={{opacity}}>
      <Video
        src={staticFile(src)}
        trimBefore={trimBefore}
        volume={(f) =>
          Math.min(fadeIn ? interpolate(f, [0, fadeIn], [0, 1], clamp) : 1, fadeOut ? interpolate(f, [frames - fadeOut, frames], [1, 0], clamp) : 1)
        }
        style={{width: '100%', height: '100%', objectFit: 'cover', transformOrigin: '50% 100%', transform: `translateY(${offsetY}px) scale(${scale})`}}
      />
      {offsetY > 0 && (
        <AbsoluteFill style={{background: `linear-gradient(180deg, #000 0px, #000 ${offsetY}px, rgba(0,0,0,0) ${offsetY + 220}px)`}} />
      )}
    </AbsoluteFill>
  );
};

// ── apertura ─────────────────────────────────────────────────────────────────
const Hook = () => {
  const frame = useCurrentFrame();
  const out = interpolate(frame, [88, 102], [1, 0], clamp);
  const line = t(frame, 6, 34);
  return (
    <div style={{position: 'absolute', top: 205, left: 80, right: 190, opacity: out}}>
      <div style={{fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 7, color: GOLD, textTransform: 'uppercase', opacity: t(frame, 0, 16)}}>
        I Monili · Ravenna
      </div>
      <div style={{height: 2, width: 140 * line, background: GOLD, margin: '16px 0 18px'}} />
      <div
        style={{
          fontFamily: serif.fontFamily,
          fontStyle: 'italic',
          fontWeight: 500,
          fontSize: 78,
          lineHeight: 1.0,
          color: PAPER,
          textShadow: shadow,
          opacity: t(frame, 10, 30),
          transform: `translateY(${(1 - t(frame, 10, 34)) * 30}px)`,
        }}
      >
        Luce di luna,
        <br />
        al polso.
      </div>
    </div>
  );
};

// ── le tre pietre, una alla volta ────────────────────────────────────────────
const STONES = [
  {n: '01', name: 'Pietra di Luna', note: 'riflessi azzurri che cambiano con la luce', color: '#9fc7e6'},
  {n: '02', name: 'Cristallo di Rocca', note: 'limpido come l’acqua', color: '#eef3f6'},
  {n: '03', name: 'Perle', note: 'un tocco morbido e luminoso', color: '#f1e6d2'},
];

const Stone = ({n, name, note, color, frames}: (typeof STONES)[number] & {frames: number}) => {
  const frame = useCurrentFrame();
  const vis = win(frame, 0, frames, 10);
  const enter = t(frame, 0, 20);
  return (
    <div style={{position: 'absolute', top: 210, left: 80, right: 190, opacity: vis}}>
      <div style={{display: 'flex', alignItems: 'center', gap: 18}}>
        <div
          style={{
            width: 26,
            height: 26,
            borderRadius: '50%',
            background: `radial-gradient(circle at 35% 30%, #fff, ${color} 55%, rgba(0,0,0,0.25))`,
            boxShadow: `0 0 18px ${color}`,
            transform: `scale(${0.4 + 0.6 * enter})`,
          }}
        />
        <div style={{fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 6, color: GOLD}}>{n} / 03</div>
      </div>
      <div
        style={{
          fontFamily: serif.fontFamily,
          fontWeight: 500,
          fontSize: 76,
          lineHeight: 1.05,
          color: PAPER,
          marginTop: 12,
          textShadow: shadow,
          clipPath: `inset(0 ${(1 - enter) * 100}% 0 0)`,
        }}
      >
        {name}
      </div>
      <div
        style={{
          fontFamily: serif.fontFamily,
          fontStyle: 'italic',
          fontSize: 36,
          color: 'rgba(251,247,237,0.85)',
          marginTop: 4,
          textShadow: shadow,
          opacity: t(frame, 10, 28),
        }}
      >
        {note}
      </div>
    </div>
  );
};

// ── al polso: nome del pezzo ─────────────────────────────────────────────────
const Indossato = () => {
  const frame = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const vis = win(frame, 0, durationInFrames, 16);
  return (
    <AbsoluteFill style={{opacity: vis}}>
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(0,0,0,0.62) 0%, rgba(0,0,0,0.25) 26%, rgba(0,0,0,0) 40%)'}} />
      <div style={{position: 'absolute', top: 260, left: 80, right: 190}}>
        <div style={{fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 7, color: GOLD, textTransform: 'uppercase', opacity: t(frame, 4, 20)}}>
          Indossato
        </div>
        <div
          style={{
            fontFamily: serif.fontFamily,
            fontWeight: 500,
            fontSize: 80,
            lineHeight: 1.04,
            color: PAPER,
            marginTop: 16,
            textShadow: shadow,
            opacity: t(frame, 8, 28),
            transform: `translateY(${(1 - t(frame, 8, 32)) * 24}px)`,
          }}
        >
          Bracciale
          <br />
          in argento 925
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ── cartolina finale ─────────────────────────────────────────────────────────
const Chiusura = () => {
  const frame = useCurrentFrame();
  const bg = t(frame, 0, 22);
  const frameLine = t(frame, 10, 40);
  const item = (start: number) => ({opacity: t(frame, start, start + 18), transform: `translateY(${(1 - t(frame, start, start + 22)) * 22}px)`});
  return (
    <AbsoluteFill style={{backgroundColor: `rgba(251,247,237,${bg})`}}>
      {/* cornice sottile oro */}
      <div
        style={{
          position: 'absolute',
          inset: '200px 70px 300px 70px',
          border: `2px solid ${GOLD}`,
          opacity: frameLine,
          clipPath: `inset(0 0 ${(1 - frameLine) * 100}% 0)`,
        }}
      />
      <div style={{position: 'absolute', top: 330, left: 120, right: 190, color: INK}}>
        <div style={{display: 'flex', gap: 16, ...item(14)}}>
          {STONES.map((s) => (
            <div
              key={s.n}
              style={{
                width: 34,
                height: 34,
                borderRadius: '50%',
                background: `radial-gradient(circle at 35% 30%, #fff, ${s.color} 55%, #b9b2a3)`,
                boxShadow: '0 2px 6px rgba(0,0,0,0.18)',
              }}
            />
          ))}
        </div>
        <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 96, lineHeight: 1.0, marginTop: 36, ...item(18)}}>
          Bracciale
          <br />
          in argento 925
        </div>
        <div style={{height: 2, width: 120, background: TERRA, margin: '34px 0 28px', ...item(26)}} />
        <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 46, lineHeight: 1.35, color: '#5f574a', ...item(30)}}>
          Pietra di Luna
          <br />
          Cristallo di Rocca
          <br />
          Perle
        </div>
        <div style={{marginTop: 56, ...item(38)}}>
          <div style={{fontFamily: sans.fontFamily, fontSize: 24, letterSpacing: 6, color: '#a8802f', textTransform: 'uppercase'}}>Per Natale</div>
          <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 52, lineHeight: 1.1, color: TERRA, marginTop: 8}}>
            Mandalo a chi deve
            <br />
            farti il regalo
          </div>
        </div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 36, lineHeight: 1.35, marginTop: 44, ...item(48)}}>
          Scrivici, ti diciamo
          <br />
          se è disponibile
        </div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 6, color: TERRA, marginTop: 34, textTransform: 'uppercase', ...item(56)}}>
          @imoniliravenna · Ravenna
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const BraccialeLuna = () => {
  const stoneFrames = 74;
  return (
    <AbsoluteFill style={{backgroundColor: '#000'}}>
      <Sequence name="Velluto" durationInFrames={330}>
        <Clip src="bracciale-velluto.mp4" frames={330} fadeOut={30} offsetY={150} />
      </Sequence>
      <Sequence name="Al polso" from={300} durationInFrames={405}>
        <Clip src="bracciale-polso.mp4" frames={405} trimBefore={30} fadeIn={30} fadeOut={60} />
      </Sequence>

      <Sequence name="Apertura" durationInFrames={104}>
        <Hook />
      </Sequence>
      {STONES.map((s, i) => (
        <Sequence key={s.n} name={s.name} from={100 + i * (stoneFrames - 6)} durationInFrames={stoneFrames}>
          <Stone {...s} frames={stoneFrames} />
        </Sequence>
      ))}
      <Sequence name="Indossato" from={360} durationInFrames={180}>
        <Indossato />
      </Sequence>
      <Sequence name="Chiusura" from={555} durationInFrames={150}>
        <Chiusura />
      </Sequence>
    </AbsoluteFill>
  );
};
