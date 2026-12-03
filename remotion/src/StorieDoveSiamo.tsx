import {AbsoluteFill} from 'remotion';
import type {ReactNode} from 'react';
import {serif, sans} from './common';

// Tre Storie fisse per l'evidenza "Dove siamo": le due vetrine, gli orari, come scriverci.
// Formato Storia 1080×1920: testi tra 300 px dall'alto e 560 px dal basso (zone coperte da Instagram).
// Orari: apps/web/src/lib/shop-hours.ts della vetrina (dal 1/12/2026). WhatsApp: numero centrale del 21.

const PAPER = '#fbf7ed';
const INK = '#1d1a14';
const MUTED = '#5f574a';
const GOLD = '#c9a24b';
const TERRA = '#b84e32';
const TEAL = '#1f5f6b';

export type StoriaProps = {storia: 'vetrine' | 'orari' | 'scrivici'};

// Fascia a mosaico: i colori di Ravenna, tessere irregolari ma fisse.
const Mosaico = ({y}: {y: number}) => {
  const colors = [TERRA, GOLD, TEAL, '#e4d6b8', GOLD, TERRA, '#e4d6b8', TEAL];
  return (
    <div style={{position: 'absolute', top: y, left: 0, right: 0, display: 'flex', gap: 6, padding: '0 6px'}}>
      {Array.from({length: 27}).map((_, i) => (
        <div key={i} style={{flex: 1, height: 34 + ((i * 7) % 3) * 4, background: colors[(i * 5) % colors.length], borderRadius: 3, opacity: 0.9}} />
      ))}
    </div>
  );
};

const Frame = ({children, kicker}: {children: ReactNode; kicker: string}) => (
  <AbsoluteFill style={{backgroundColor: PAPER, color: INK}}>
    <Mosaico y={180} />
    <div style={{position: 'absolute', inset: '300px 80px 560px 80px'}}>
      <div style={{fontFamily: sans.fontFamily, fontSize: 28, letterSpacing: 8, color: TERRA, textTransform: 'uppercase'}}>{kicker}</div>
      <div style={{height: 2, width: 120, background: GOLD, margin: '26px 0 40px'}} />
      {children}
    </div>
    <div style={{position: 'absolute', bottom: 470, left: 80, right: 80, fontFamily: sans.fontFamily, fontSize: 24, letterSpacing: 6, color: MUTED, textTransform: 'uppercase'}}>
      I Monili · Ravenna
    </div>
  </AbsoluteFill>
);

const h1 = {fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 104, lineHeight: 1.0, margin: 0} as const;

const Vetrina = ({n, title, lines, color}: {n: string; title: string; lines: string; color: string}) => (
  <div style={{display: 'flex', gap: 34, alignItems: 'flex-start'}}>
    <div
      style={{
        width: 150,
        height: 190,
        borderRadius: '75px 75px 6px 6px',
        border: `3px solid ${color}`,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontFamily: serif.fontFamily,
        fontSize: 76,
        fontWeight: 600,
        color,
        flexShrink: 0,
      }}
    >
      {n}
    </div>
    <div style={{paddingTop: 18}}>
      <div style={{fontFamily: serif.fontFamily, fontSize: 52, fontWeight: 600, lineHeight: 1.05}}>{title}</div>
      <div style={{fontFamily: sans.fontFamily, fontSize: 32, lineHeight: 1.4, color: MUTED, marginTop: 12}}>{lines}</div>
    </div>
  </div>
);

const Vetrine = () => (
  <Frame kicker="Dove siamo">
    <h1 style={h1}>
      Due vetrine
      <br />
      in via Cavour
    </h1>
    <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 44, color: MUTED, marginTop: 22}}>nel centro storico di Ravenna</div>
    <div style={{display: 'flex', flexDirection: 'column', gap: 54, marginTop: 70}}>
      <Vetrina n="17" title="Argento e pietre" lines="anelli, orecchini, collane, bracciali" color={TERRA} />
      <Vetrina n="21" title="Abbigliamento" lines="giacche, vestiti, borse e accessori" color={TEAL} />
    </div>
  </Frame>
);

const Riga = ({day, hours, note}: {day: string; hours: string; note?: string}) => (
  <div style={{borderBottom: `1.5px solid ${GOLD}55`, padding: '30px 0'}}>
    <div style={{fontFamily: sans.fontFamily, fontSize: 30, letterSpacing: 4, color: MUTED, textTransform: 'uppercase'}}>{day}</div>
    <div style={{fontFamily: serif.fontFamily, fontSize: 76, fontWeight: 500, lineHeight: 1.1, marginTop: 6}}>{hours}</div>
    {note && <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 38, color: TERRA, marginTop: 4}}>{note}</div>}
  </div>
);

const Orari = () => (
  <Frame kicker="Orari">
    <h1 style={h1}>Ti aspettiamo</h1>
    <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 44, color: MUTED, marginTop: 22}}>stessi orari al 17 e al 21</div>
    <div style={{marginTop: 50}}>
      <Riga day="Lunedì – Sabato" hours="9:30 – 19:30" note="orario continuato" />
      <Riga day="Domenica" hours="10 – 13 · 15 – 19" />
    </div>
  </Frame>
);

const Scrivici = () => (
  <Frame kicker="Scrivici">
    <h1 style={h1}>
      Hai visto
      <br />
      un pezzo?
    </h1>
    <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 48, lineHeight: 1.3, color: MUTED, marginTop: 28}}>
      Mandaci la foto:
      <br />
      ti diciamo se è disponibile
    </div>
    <div style={{marginTop: 64, fontFamily: sans.fontFamily, fontSize: 30, letterSpacing: 4, color: MUTED, textTransform: 'uppercase'}}>WhatsApp</div>
    <div style={{fontFamily: serif.fontFamily, fontSize: 84, fontWeight: 600, color: TEAL, marginTop: 4}}>375 771 3966</div>
    <div style={{fontFamily: sans.fontFamily, fontSize: 32, color: MUTED, marginTop: 14}}>oppure in DM qui su Instagram</div>
    {/* spazio per lo sticker link di Instagram */}
    <div
      style={{
        marginTop: 60,
        height: 120,
        border: `2px dashed ${GOLD}`,
        borderRadius: 60,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontFamily: sans.fontFamily,
        fontSize: 26,
        letterSpacing: 4,
        color: `${GOLD}`,
        textTransform: 'uppercase',
      }}
    >
      qui lo sticker link
    </div>
  </Frame>
);

export const StorieDoveSiamo = ({storia}: StoriaProps) =>
  storia === 'vetrine' ? <Vetrine /> : storia === 'orari' ? <Orari /> : <Scrivici />;
