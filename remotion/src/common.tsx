import {AbsoluteFill, Easing, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {CSSProperties, ReactNode} from 'react';
import {Video} from '@remotion/media';
import {loadFont as loadSerif} from '@remotion/google-fonts/CormorantGaramond';
import {loadFont as loadSans} from '@remotion/google-fonts/Outfit';

export const FPS = 30;
export const CLOSING_SECONDS = 2.5;

export const serif = loadSerif('normal', {weights: ['500', '600'], subsets: ['latin']});
export const sans = loadSans('normal', {weights: ['400', '500'], subsets: ['latin']});

// ── PALETTE ─────────────────────────────────────────────────────────────────
// Solo colori del negozio: terracotta e oro (identità), inchiostro (sobrio), mosaico (i colori di Ravenna).
export const PALETTES = {
  terracotta: {accent: '#b84e32', paper: '#fbf7ed', ink: '#1a1a1a', muted: '#5a544c', tile2: '#c9a24b', tile3: '#1f5f6b'},
  oro: {accent: '#a8802f', paper: '#fbf7ed', ink: '#1d1a14', muted: '#5f574a', tile2: '#b84e32', tile3: '#1f5f6b'},
  inchiostro: {accent: '#1a1a1a', paper: '#f4efe4', ink: '#1a1a1a', muted: '#4d4840', tile2: '#b84e32', tile3: '#c9a24b'},
  mosaico: {accent: '#1f5f6b', paper: '#f6f1e6', ink: '#14282c', muted: '#46585b', tile2: '#c9a24b', tile3: '#b84e32'},
} as const;
export type PaletteName = keyof typeof PALETTES;

// ── BLOCCHI ─────────────────────────────────────────────────────────────────
// Ogni reel sceglie un blocco per l'apertura, uno per la targhetta e uno per la chiusura.
export type Design = {
  palette?: PaletteName;
  hook?: 'striscia' | 'editoriale' | 'sottolineato' | 'etichetta';
  plate?: 'scheda' | 'linea' | 'etichetta' | 'editoriale';
  closing?: 'crema' | 'terracotta' | 'mosaico' | 'sobria';
  motion?: 'scorri' | 'sale' | 'dissolve';
  hookSeconds?: number; // quanto resta la frase d'apertura (2-3,4 s)
  scheme?: 'classico' | 'cornice' | 'copertina' | 'cartellino' | 'mosaico' | 'vetrina'; // composizione: dove e come stanno i testi
};

export type ReelGraficaProps = {
  video: string; // nome del file in public/
  videoSeconds: number;
  hook: string; // frase d'apertura, in alto
  title: string; // nome del pezzo
  detail?: string; // riga sotto il nome: materiale e pietre
  price: string; // es. "39 €"; vuoto = non mostrare
  place: string; // es. "Via Cavour 21, Ravenna"
  closing: boolean;
  titleFrom: number; // secondi a cui entra la targhetta in basso
  // Facoltativi: senza, il Reel esce come prima.
  plateUntil?: number; // secondi a cui la targhetta sparisce (es. quando il gioiello è in primo piano)
  closingSeconds?: number; // durata della chiusura (default 2,5)
  zoom?: number; // zoom lento finale sul video, es. 1.1 (default nessuno)
  layout?: 'reel' | 'story'; // zone sicure di Instagram: Reel (default) o Storia
  design?: Design; // stile della grafica: senza, resta quello classico
};

// Zone sicure: nei Reel Instagram copre il fondo e la colonna di icone a destra, nelle Storie alto e basso.
export const LAYOUTS = {
  reel: {topSafe: 250, bottomSafe: 380, hookTop: 250, hookSize: 68, plateBottom: 380, plateRight: 190, closingLift: 0, sticker: false},
  story: {topSafe: 300, bottomSafe: 560, hookTop: 300, hookSize: 68, plateBottom: 560, plateRight: 90, closingLift: 150, sticker: true},
};

export type Pal = (typeof PALETTES)[PaletteName];
export type Motion = NonNullable<Design['motion']>;

export const rise = (frame: number, start: number, duration = 14) =>
  interpolate(frame, [start, start + duration], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

// Come entra un elemento: scorre da sinistra, sale dal basso o si dissolve.
export const enterStyle = (t: number, motion: Motion, distance = 26): CSSProperties => {
  if (motion === 'dissolve') return {opacity: t};
  if (motion === 'sale') return {opacity: t, transform: `translateY(${(1 - t) * distance * 1.8}px)`};
  return {opacity: t, transform: `translateX(${(1 - t) * -distance}px)`};
};

export const wipe = (t: number, motion: Motion): CSSProperties =>
  motion === 'scorri' ? {clipPath: `inset(0 ${(1 - t) * 100}% 0 0 round 18px)`} : {};

export const fadeOut = (frame: number, until: number) =>
  interpolate(frame, [until - 10, until], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});

export const SHADOW = '0 2px 18px rgba(0,0,0,0.65)';

