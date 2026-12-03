import {AbsoluteFill, Easing, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {CSSProperties, ReactNode} from 'react';
import {serif, sans} from './common';

// Storie "Dove siamo" con foto vere del negozio, stile rivista, in leggero movimento (6 s).
// Zone Storia: testi tra 300 px dall'alto e 560 px dal basso.
// Orari di Natale (Matteo, 03/12/2026): fino al 24/12 tutti i giorni 9:30-19:30, domenica compresa. Dopo il 24 la Storia va tolta. WhatsApp: numero centrale del 21.

const PAPER = '#fbf7ed';
const INK = '#1d1a14';
const MUTED = '#5f574a';
const GOLD = '#c9a24b';
const TERRA = '#b84e32';
const TEAL = '#1f5f6b';

export const STORIA_FRAMES = 180;
export type StoriaFotoProps = {storia: 'facciata' | 'orari' | 'scrivici'};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const ease = Easing.bezier(0.16, 1, 0.3, 1);
const t = (f: number, a: number, b: number) => interpolate(f, [a, b], [0, 1], {...clamp, easing: ease});
const appear = (f: number, start: number): CSSProperties => ({opacity: t(f, start, start + 18), transform: `translateY(${(1 - t(f, start, start + 24)) * 26}px)`});

// Cornice crema sottile "da rivista" sopra la foto.
const Cornice = () => <div style={{position: 'absolute', inset: 34, border: `2px solid ${PAPER}`, opacity: 0.85}} />;

const Kicker = ({children, color = PAPER}: {children: ReactNode; color?: string}) => (
  <div style={{fontFamily: sans.fontFamily, fontSize: 28, letterSpacing: 9, color, textTransform: 'uppercase'}}>{children}</div>
);

// 1 · facciata del 21: si avvicina piano alla porta
const Facciata = () => {
  const f = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const scale = interpolate(f, [0, durationInFrames], [1.0, 1.12], clamp);
  return (
    <AbsoluteFill style={{backgroundColor: INK}}>
      <Img
        src={staticFile('facciata-21.jpg')}
        style={{width: '100%', height: '100%', objectFit: 'cover', objectPosition: '55% 40%', transform: `scale(${scale})`, transformOrigin: '52% 52%'}}
      />
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(20,16,10,0.55) 0%, rgba(20,16,10,0) 24%, rgba(20,16,10,0) 52%, rgba(20,16,10,0.35) 100%)'}} />
      <Cornice />
      <div
        style={{
          position: 'absolute',
          left: 70,
          right: 70,
          bottom: 560,
          background: PAPER,
          padding: '42px 56px 46px',
          color: INK,
          clipPath: `inset(0 ${(1 - t(f, 14, 44)) * 100}% 0 0)`,
        }}
      >
        <div style={appear(f, 20)}>
          <Kicker color={TERRA}>Dove siamo</Kicker>
        </div>
        <div style={{height: 2, width: 110 * t(f, 22, 50), background: GOLD, margin: '18px 0 24px'}} />
        <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 84, lineHeight: 1.0, ...appear(f, 26)}}>Via Cavour 17 e 21</div>
        <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 42, color: MUTED, marginTop: 14, ...appear(f, 34)}}>
          nel centro storico di Ravenna
        </div>
        <div style={{display: 'flex', gap: 40, marginTop: 30, fontFamily: sans.fontFamily, fontSize: 28, lineHeight: 1.35, ...appear(f, 44)}}>
          <div><span style={{color: TERRA, fontWeight: 500}}>17</span> · argento e pietre</div>
          <div><span style={{color: TEAL, fontWeight: 500}}>21</span> · abbigliamento</div>
        </div>
      </div>
    </AbsoluteFill>
  );
};

const Riga = ({day, hours, note, start}: {day: string; hours: string; note?: string; start: number}) => {
  const f = useCurrentFrame();
  return (
    <div style={{borderTop: `1.5px solid ${GOLD}66`, padding: '26px 0 22px', ...appear(f, start)}}>
      <div style={{fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 5, color: MUTED, textTransform: 'uppercase'}}>{day}</div>
      <div style={{fontFamily: serif.fontFamily, fontSize: 72, fontWeight: 500, lineHeight: 1.1, marginTop: 4}}>{hours}</div>
      {note && <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 36, color: TERRA}}>{note}</div>}
    </div>
  );
};

// Neve dorata: fiocchi e puntini che scendono piano e brillano (posizioni fisse, stesso risultato a ogni render).
const Neve = ({count = 110}: {count?: number}) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{pointerEvents: 'none'}}>
      {Array.from({length: count}).map((_, i) => {
        const x0 = random(`x${i}`) * 1080;
        const speed = 2 + random(`s${i}`) * 3.5;
        const size = 10 + random(`r${i}`) * 26;
        const y = ((random(`y${i}`) * 2100 + f * speed) % 2100) - 90;
        const x = x0 + Math.sin((f + i * 23) / 28) * 22;
        const twinkle = 0.45 + 0.55 * Math.abs(Math.sin((f + i * 17) / 14));
        const color = i % 3 === 0 ? '#fff6dc' : GOLD;
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: x,
              top: y,
              width: size,
              height: size,
              borderRadius: '50%',
              background: `radial-gradient(circle, ${color} 0%, ${color}cc 40%, ${color}00 72%)`,
              opacity: Math.min(1, twinkle * 1.1),
            }}
          />
        );
      })}
    </AbsoluteFill>
  );
};

// Stellina a quattro punte che pulsa e ruota piano.
const Stella = ({x, y, size, delay}: {x: number; y: number; size: number; delay: number}) => {
  const f = useCurrentFrame();
  const pulse = 0.75 + 0.25 * Math.sin((f + delay) / 9);
  return (
    <svg
      viewBox="-50 -50 100 100"
      width={size}
      height={size}
      style={{position: 'absolute', left: x - size / 2, top: y - size / 2, opacity: t(f, delay, delay + 20), transform: `scale(${pulse}) rotate(${f * 0.6}deg)`}}
    >
      <path d="M0 -50 C6 -10 10 -6 50 0 C10 6 6 10 0 50 C-6 10 -10 6 -50 0 C-10 -6 -6 -10 0 -50 Z" fill={GOLD} />
    </svg>
  );
};

// Ramo di pungitopo disegnato a filo, sopra la scheda.
const Rametto = () => {
  const f = useCurrentFrame();
  const draw = t(f, 8, 44);
  return (
    <svg viewBox="0 0 300 90" width={300} height={90} style={{display: 'block', margin: '0 auto'}}>
      <path
        d="M20 70 C80 20 150 20 280 55"
        fill="none"
        stroke={GOLD}
        strokeWidth={2.5}
        strokeLinecap="round"
        strokeDasharray={320}
        strokeDashoffset={320 * (1 - draw)}
      />
      {[
        [75, 38, -30],
        [130, 28, 10],
        [195, 32, 30],
      ].map(([cx, cy, r], i) => (
        <ellipse key={i} cx={cx} cy={cy} rx={22} ry={8} fill="none" stroke={GOLD} strokeWidth={2} transform={`rotate(${r} ${cx} ${cy})`} opacity={t(f, 20 + i * 6, 34 + i * 6)} />
      ))}
      {[
        [150, 50],
        [162, 58],
        [140, 60],
      ].map(([cx, cy], i) => (
        <circle key={i} cx={cx} cy={cy} r={7} fill={TERRA} opacity={t(f, 34 + i * 4, 46 + i * 4)} />
      ))}
    </svg>
  );
};

// 2 · interno del 21 che scorre, con gli orari di Natale (fino al 24 dicembre) e neve dorata
const Orari = () => {
  const f = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const x = interpolate(f, [0, durationInFrames], [0, -260], clamp);
  return (
    <AbsoluteFill style={{backgroundColor: INK, overflow: 'hidden'}}>
      <Img src={staticFile('interno-21.jpg')} style={{position: 'absolute', height: '100%', left: -520, transform: `translateX(${x}px) scale(1.04)`}} />
      <AbsoluteFill style={{background: 'rgba(20,16,10,0.32)'}} />
      <Neve />
      <Cornice />
      <div
        style={{
          position: 'absolute',
          top: 300,
          left: 90,
          right: 90,
          background: 'rgba(251,247,237,0.95)',
          padding: '40px 56px 44px',
          color: INK,
          textAlign: 'center',
          opacity: t(f, 4, 22),
          transform: `translateY(${(1 - t(f, 4, 30)) * 40}px)`,
        }}
      >
        <Rametto />
        <div style={{marginTop: 10, ...appear(f, 12)}}>
          <Kicker color={TERRA}>Orari di Natale</Kicker>
        </div>
        <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 88, lineHeight: 1.0, marginTop: 18, ...appear(f, 18)}}>
          Aperti tutti
          <br />i giorni
        </div>
        <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 42, color: MUTED, marginTop: 14, ...appear(f, 24)}}>domenica compresa</div>
        <div style={{height: 1.5, background: `${GOLD}88`, margin: '32px 40px 26px', ...appear(f, 28)}} />
        <div style={{fontFamily: serif.fontFamily, fontSize: 96, fontWeight: 500, lineHeight: 1.05, ...appear(f, 32)}}>9:30 – 19:30</div>
        <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 40, color: TERRA, marginTop: 6, ...appear(f, 38)}}>orario continuato</div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 28, letterSpacing: 5, color: MUTED, textTransform: 'uppercase', marginTop: 34, ...appear(f, 46)}}>
          fino al 24 dicembre
        </div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 26, color: MUTED, marginTop: 10, ...appear(f, 50)}}>
          orario speciale per le feste · al 17 e al 21
        </div>
      </div>
      <Stella x={150} y={290} size={70} delay={20} />
      <Stella x={950} y={420} size={46} delay={32} />
      <Stella x={930} y={1300} size={58} delay={44} />
    </AbsoluteFill>
  );
};

// 3 · interno del 17 a tutto schermo: scorre lungo la vetrinetta dell'argento (lo specchio al centro della foto resta fuori),
// qualche luccichio sui gioielli, scheda crema in basso con l'invito a scrivere.
const Scrivici = () => {
  const f = useCurrentFrame();
  const {durationInFrames} = useVideoConfig();
  const x = interpolate(f, [0, durationInFrames], [-1620, -1720], clamp);
  const zoom = interpolate(f, [0, durationInFrames], [1.0, 1.05], clamp);
  return (
    <AbsoluteFill style={{backgroundColor: INK, overflow: 'hidden'}}>
      <Img
        src={staticFile('interno-17.jpg')}
        style={{position: 'absolute', height: 2100, top: -90, left: x, transform: `scale(${zoom})`, transformOrigin: '80% 50%', filter: 'saturate(1.05) contrast(1.04)'}}
      />
      <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(20,16,10,0.45) 0%, rgba(20,16,10,0.1) 35%, rgba(20,16,10,0) 60%, rgba(20,16,10,0.4) 100%)'}} />
      <Stella x={300} y={1180} size={54} delay={14} />
      <Stella x={760} y={1010} size={40} delay={30} />
      <Stella x={560} y={1420} size={34} delay={46} />
      <Cornice />
      <div
        style={{
          position: 'absolute',
          left: 70,
          right: 70,
          top: 250,
          background: PAPER,
          padding: '42px 56px 46px',
          color: INK,
          clipPath: `inset(0 ${(1 - t(f, 10, 40)) * 100}% 0 0)`,
        }}
      >
        <div style={appear(f, 16)}>
          <Kicker color={TERRA}>Via Cavour 17 · argento e pietre</Kicker>
        </div>
        <div style={{height: 2, width: 110 * t(f, 18, 46), background: GOLD, margin: '18px 0 24px'}} />
        <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 86, lineHeight: 1.0, ...appear(f, 22)}}>Hai visto un pezzo?</div>
        <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 42, color: MUTED, marginTop: 14, ...appear(f, 30)}}>
          mandaci la foto, ti diciamo se è disponibile
        </div>
        <div style={{display: 'flex', alignItems: 'baseline', gap: 18, marginTop: 26, ...appear(f, 40)}}>
          <span style={{fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 5, color: MUTED, textTransform: 'uppercase'}}>WhatsApp</span>
          <span style={{fontFamily: serif.fontFamily, fontSize: 62, fontWeight: 600, color: TEAL}}>375 771 3966</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const StorieFoto = ({storia}: StoriaFotoProps) =>
  storia === 'facciata' ? <Facciata /> : storia === 'orari' ? <Orari /> : <Scrivici />;
