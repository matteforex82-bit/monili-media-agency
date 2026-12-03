import {AbsoluteFill} from 'remotion';
import type {ReactNode} from 'react';
import {serif} from './common';

// Copertine delle storie in evidenza: crema, cerchio oro sottile, icona a filo terracotta.
// Instagram ritaglia un cerchio al centro: tutto il disegno sta entro 520 px dal centro.

const PAPER = '#fbf7ed';
const GOLD = '#c9a24b';
const TERRA = '#b84e32';

export type Icona = 'gemma' | 'natale' | 'sede' | 'novita' | 'indossato';
export type CopertinaProps = {icona: Icona};

const stroke = {fill: 'none', stroke: TERRA, strokeWidth: 7, strokeLinecap: 'round', strokeLinejoin: 'round'} as const;

const ICONS: Record<Icona, ReactNode> = {
  gemma: (
    <g {...stroke}>
      <path d="M-110 -40 L-60 -100 L60 -100 L110 -40 L0 110 Z" />
      <path d="M-110 -40 L110 -40 M-60 -100 L-30 -40 L0 110 L30 -40 L60 -100" />
    </g>
  ),
  natale: (
    <g {...stroke}>
      <rect x="-100" y="-30" width="200" height="140" rx="6" />
      <rect x="-115" y="-70" width="230" height="40" rx="6" />
      <path d="M0 -70 L0 110" />
      <path d="M0 -70 C-40 -130 -100 -110 -70 -80 C-55 -68 -25 -70 0 -70 C25 -70 55 -68 70 -80 C100 -110 40 -130 0 -70" />
    </g>
  ),
  sede: (
    <g {...stroke}>
      <path d="M0 120 C-60 40 -95 -5 -95 -45 A95 95 0 0 1 95 -45 C95 -5 60 40 0 120 Z" />
      <circle cx="0" cy="-45" r="32" />
    </g>
  ),
  novita: (
    <g {...stroke}>
      <path d="M0 -115 C10 -40 40 -10 110 0 C40 10 10 40 0 115 C-10 40 -40 10 -110 0 C-40 -10 -10 -40 0 -115 Z" />
      <path d="M85 -100 L85 -60 M65 -80 L105 -80" />
    </g>
  ),
  indossato: (
    <g {...stroke}>
      <ellipse cx="0" cy="10" rx="105" ry="60" />
      <circle cx="-55" cy="-38" r="16" />
      <circle cx="0" cy="-48" r="20" />
      <circle cx="55" cy="-38" r="16" />
    </g>
  ),
};

export const CopertinaEvidenza = ({icona}: CopertinaProps) => (
  <AbsoluteFill style={{backgroundColor: PAPER, fontFamily: serif.fontFamily}}>
    <svg viewBox="-540 -960 1080 1920" width="1080" height="1920">
      <circle cx="0" cy="0" r="330" fill="none" stroke={GOLD} strokeWidth="4" />
      <circle cx="0" cy="0" r="305" fill="none" stroke={GOLD} strokeWidth="1.5" opacity="0.6" />
      <g transform="scale(1.35)">{ICONS[icona]}</g>
    </svg>
  </AbsoluteFill>
);
