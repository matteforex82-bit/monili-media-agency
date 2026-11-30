import {AbsoluteFill, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {ReactNode} from 'react';
import {Video} from '@remotion/media';
import {CLOSING_SECONDS, FPS, LAYOUTS, PALETTES, SHADOW, enterStyle, fadeOut, rise, sans, serif, wipe} from './common';
import type {Design, Motion, Pal, ReelGraficaProps} from './common';
import {SCHEMES} from './schemes';
import type {SceneProps} from './schemes';

export {CLOSING_SECONDS, FPS, PALETTES};
export type {Design, ReelGraficaProps};

// ── APERTURE ────────────────────────────────────────────────────────────────
type HookProps = {text: string; until: number; top: number; size: number; pal: Pal; motion: Motion};

const Words = ({text, size, color, motion, shadow = false, start = 10}: {text: string; size: number; color: string; motion: Motion; shadow?: boolean; start?: number}) => {
  const frame = useCurrentFrame();
  const words = text.split(/\s+/).filter(Boolean);
  return (
    <div style={{fontFamily: serif.fontFamily, fontWeight: 500, fontSize: size, lineHeight: 1.06, color, textShadow: shadow ? SHADOW : undefined}}>
      {words.map((w, i) => {
        const t = rise(frame, start + i * 4, 14);
        return (
          <span key={i} style={{display: 'inline-block', marginRight: '0.28em', opacity: t, transform: motion === 'dissolve' ? undefined : `translateY(${(1 - t) * 26}px)`}}>
            {w}
          </span>
        );
      })}
    </div>
  );
};

const HookStriscia = ({text, until, top, size, pal, motion}: HookProps) => {
  const frame = useCurrentFrame();
  const box = rise(frame, 4, 16);
  return (
    <div style={{position: 'absolute', left: 70, right: 70, top, opacity: box * fadeOut(frame, until), ...wipe(box, motion), background: pal.paper, borderRadius: 18, padding: '26px 38px 30px', borderLeft: `10px solid ${pal.accent}`}}>
      <Words text={text} size={size} color={pal.ink} motion={motion} />
    </div>
  );
};

// Senza fondo: grande, color crema con ombra morbida, una linea sottile che si allunga sopra.
const HookEditoriale = ({text, until, top, size, pal, motion}: HookProps) => {
  const frame = useCurrentFrame();
  const line = rise(frame, 2, 18);
  return (
    <div style={{position: 'absolute', left: 80, right: 120, top, opacity: fadeOut(frame, until)}}>
      <div style={{position: 'absolute', inset: '-70px -90px -50px -90px', background: 'radial-gradient(ellipse at 40% 50%, rgba(0,0,0,0.42), rgba(0,0,0,0) 72%)', zIndex: -1}} />
      <div style={{width: 40 + 150 * line, height: 6, background: pal.paper, boxShadow: '0 1px 8px rgba(0,0,0,0.4)', marginBottom: 26, opacity: line}} />
      <Words text={text} size={size + 16} color={pal.paper} motion={motion} shadow />
    </div>
  );
};

// Fondo crema sobrio e una sottolineatura che si disegna sotto la frase.
const HookSottolineato = ({text, until, top, size, pal, motion}: HookProps) => {
  const frame = useCurrentFrame();
  const box = rise(frame, 4, 16);
  const under = rise(frame, 18, 22);
  return (
    <div style={{position: 'absolute', left: 80, right: 120, top, opacity: box * fadeOut(frame, until), ...enterStyle(box, motion === 'scorri' ? 'sale' : motion, 18), background: pal.paper, borderRadius: 14, padding: '24px 34px 30px'}}>
      <Words text={text} size={size - 2} color={pal.ink} motion={motion} />
      <div style={{height: 7, background: pal.accent, width: `${under * 78}%`, marginTop: 14, borderRadius: 4}} />
    </div>
  );
};

// Pastiglia a tinta piena con scritta spaziata: per frasi brevi.
const HookEtichetta = ({text, until, top, size, pal, motion}: HookProps) => {
  const frame = useCurrentFrame();
  const t = rise(frame, 4, 16);
  return (
    <div style={{position: 'absolute', left: 80, right: 150, top, opacity: fadeOut(frame, until)}}>
      <div style={{display: 'inline-block', background: pal.accent, color: pal.paper, borderRadius: 60, padding: '22px 52px', fontFamily: sans.fontFamily, fontWeight: 500, fontSize: Math.round(size * 0.62), letterSpacing: 5, textTransform: 'uppercase', lineHeight: 1.25, ...enterStyle(t, motion, 30)}}>
        {text}
      </div>
    </div>
  );
};

const HOOKS = {striscia: HookStriscia, editoriale: HookEditoriale, sottolineato: HookSottolineato, etichetta: HookEtichetta};

// ── TARGHETTE ───────────────────────────────────────────────────────────────
type PlateProps = {title: string; detail: string; price: string; place: string; bottom: number; right: number; until: number; pal: Pal; motion: Motion};

const Rows = ({title, detail, price, place, pal, color, sub, titleSize = 58, shadow = false}: {title: string; detail: string; price: string; place: string; pal: Pal; color: string; sub: string; titleSize?: number; shadow?: boolean}) => {
  const frame = useCurrentFrame();
  const l1 = rise(frame, 8, 14);
  const l2 = rise(frame, 14, 14);
  const l3 = rise(frame, 20, 14);
  const sh = shadow ? SHADOW : undefined;
  return (
    <>
      <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: titleSize, lineHeight: 1.05, color, textShadow: sh, opacity: l1, transform: `translateX(${(1 - l1) * -30}px)`}}>{title}</div>
      {detail && <div style={{fontFamily: sans.fontFamily, fontSize: 30, lineHeight: 1.25, color, textShadow: sh, opacity: l2, transform: `translateX(${(1 - l2) * -30}px)`}}>{detail}</div>}
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 24, fontFamily: sans.fontFamily, fontSize: 30, color: sub, textShadow: sh, opacity: l3, transform: `translateX(${(1 - l3) * -30}px)`}}>
        <span>{place}</span>
        {price && <strong style={{fontWeight: 500, color: shadow ? pal.paper : pal.accent, fontSize: 48}}>{price}</strong>}
      </div>
    </>
  );
};

const PlateScheda = ({title, detail, price, place, bottom, right, until, pal, motion}: PlateProps) => {
  const frame = useCurrentFrame();
  const t = rise(frame, 0, 16);
  const shine = interpolate(frame, [18, 38], [-30, 130], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}); // riflesso che attraversa la targhetta
  return (
    <div style={{position: 'absolute', left: 70, right, bottom, opacity: fadeOut(frame, until) * (motion === 'dissolve' ? t : 1), transform: motion === 'dissolve' ? undefined : `translateY(${(1 - t) * 50}px)`, ...wipe(t, motion), background: pal.paper, borderRadius: 18, padding: '24px 32px 26px 42px', display: 'grid', gap: 8, overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: 10, background: pal.accent, transform: `scaleY(${t})`, transformOrigin: 'top'}} />
      <div style={{position: 'absolute', top: 0, bottom: 0, width: '18%', left: `${shine}%`, background: 'linear-gradient(100deg, transparent, rgba(255,255,255,0.75), transparent)'}} />
      <Rows {...{title, detail, price, place, pal}} color={pal.ink} sub={pal.muted} />
    </div>
  );
};

// Senza fondo: testo crema con ombra, una linea sottile sopra. Leggera, per i video già ricchi.
const PlateLinea = ({title, detail, price, place, bottom, right, until, pal, motion}: PlateProps) => {
  const frame = useCurrentFrame();
  const t = rise(frame, 0, 18);
  return (
    <div style={{position: 'absolute', left: 80, right, bottom, opacity: fadeOut(frame, until), display: 'grid', gap: 8, ...(motion === 'sale' ? enterStyle(t, motion, 18) : {opacity: fadeOut(frame, until) * t})}}>
      <div style={{position: 'absolute', inset: '-90px -90px -50px -90px', background: 'radial-gradient(ellipse at 35% 60%, rgba(0,0,0,0.48), rgba(0,0,0,0) 72%)', zIndex: -1}} />
      <div style={{width: 20 + 200 * t, height: 5, background: pal.paper, boxShadow: '0 1px 8px rgba(0,0,0,0.4)', marginBottom: 10}} />
      <Rows {...{title, detail, price, place, pal}} color={pal.paper} sub="rgba(251,247,237,0.88)" titleSize={62} shadow />
    </div>
  );
};

// Pastiglia a tinta piena (colore della palette) con il nome e il prezzo.
const PlateEtichetta = ({title, detail, price, place, bottom, right, until, pal, motion}: PlateProps) => {
  const frame = useCurrentFrame();
  const t = rise(frame, 0, 16);
  const l2 = rise(frame, 12, 14);
  return (
    <div style={{position: 'absolute', left: 70, right, bottom, opacity: fadeOut(frame, until), ...enterStyle(t, motion, 40)}}>
      <div style={{display: 'inline-grid', gap: 6, maxWidth: '100%', background: pal.accent, color: pal.paper, borderRadius: 26, padding: '26px 40px 28px'}}>
        <div style={{display: 'flex', alignItems: 'baseline', gap: 28}}>
          <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 56, lineHeight: 1.05}}>{title}</div>
          {price && <div style={{fontFamily: sans.fontFamily, fontWeight: 500, fontSize: 46, whiteSpace: 'nowrap'}}>{price}</div>}
        </div>
        <div style={{fontFamily: sans.fontFamily, fontSize: 28, lineHeight: 1.25, opacity: l2 * 0.92}}>{[detail, place].filter(Boolean).join(' · ')}</div>
      </div>
    </div>
  );
};

// Crema, filetto in alto e titolo grande: il più "da rivista".
const PlateEditoriale = ({title, detail, price, place, bottom, right, until, pal, motion}: PlateProps) => {
  const frame = useCurrentFrame();
  const t = rise(frame, 0, 18);
  const l1 = rise(frame, 8, 14);
  const l2 = rise(frame, 16, 14);
  return (
    <div style={{position: 'absolute', left: 70, right, bottom, opacity: fadeOut(frame, until), ...enterStyle(t, motion === 'scorri' ? 'sale' : motion, 20), background: pal.paper, borderRadius: 6, padding: '0 36px 28px', overflow: 'hidden'}}>
      <div style={{height: 8, background: pal.accent, width: `${t * 100}%`, marginBottom: 22}} />
      <div style={{fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 70, lineHeight: 1.02, color: pal.ink, opacity: l1}}>{title}</div>
      {detail && <div style={{fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 36, color: pal.muted, marginTop: 8, opacity: l2}}>{detail}</div>}
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: 16, fontFamily: sans.fontFamily, fontSize: 26, letterSpacing: 3, textTransform: 'uppercase', color: pal.muted, opacity: l2}}>
        <span>{place}</span>
        {price && <strong style={{fontWeight: 500, color: pal.accent, fontSize: 52, letterSpacing: 0}}>{price}</strong>}
      </div>
    </div>
  );
};

const PLATES = {scheda: PlateScheda, linea: PlateLinea, etichetta: PlateEtichetta, editoriale: PlateEditoriale};

// ── CHIUSURE ────────────────────────────────────────────────────────────────
type ClosingProps = {place: string; lift: number; sticker: boolean; fast: boolean; pal: Pal};

const Sticker = ({pal, c, invert}: {pal: Pal; c: number; invert: boolean}) => {
  const frame = useCurrentFrame();
  return (
    <div style={{position: 'absolute', left: 0, right: 0, bottom: 380, display: 'flex', justifyContent: 'center', opacity: c, transform: `translateY(${(1 - c) * 20}px)`}}>
      <div style={{transform: `scale(${1 + 0.05 * Math.sin(frame / 4)})`, background: invert ? pal.paper : pal.accent, color: invert ? pal.accent : pal.paper, borderRadius: 60, padding: '24px 64px', fontFamily: sans.fontFamily, fontWeight: 500, fontSize: 46, letterSpacing: 2}}>
        Scrivici ✉
      </div>
    </div>
  );
};

const ClosingBase = ({place, lift, sticker, fast, pal, bg, fg, sub, rule, invertSticker = false, children}: ClosingProps & {bg: string; fg: string; sub: string; rule: string; invertSticker?: boolean; children?: ReactNode}) => {
  const frame = useCurrentFrame();
  const k = fast ? 0.5 : 1;
  const a = rise(frame, 4 * k, 16 * k);
  const b = rise(frame, 14 * k, 16 * k);
  const c = rise(frame, 22 * k, 14 * k);
  return (
    <AbsoluteFill style={{background: bg, justifyContent: 'center', alignItems: 'center', padding: `0 90px ${lift}px`, textAlign: 'center'}}>
      {children}
      <div style={{opacity: a, transform: `translateY(${(1 - a) * 24}px)`, fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 150, color: fg, lineHeight: 1}}>Ti piace?</div>
      <div style={{width: 120 + 140 * b, height: 6, background: rule, margin: '48px 0', opacity: a}} />
      <div style={{opacity: b, transform: `translateY(${(1 - b) * 24}px)`, fontFamily: serif.fontFamily, fontWeight: 500, fontSize: 78, color: fg, lineHeight: 1.1}}>Scrivici, ti diciamo se è disponibile.</div>
      <div style={{opacity: b, marginTop: 70, fontFamily: sans.fontFamily, fontSize: 36, letterSpacing: 4, color: sub, textTransform: 'uppercase'}}>I Monili Ravenna · {place}</div>
      {sticker && <Sticker pal={pal} c={c} invert={invertSticker} />}
    </AbsoluteFill>
  );
};

const ClosingCrema = (p: ClosingProps) => <ClosingBase {...p} bg={p.pal.paper} fg={p.pal.ink} sub={p.pal.muted} rule={p.pal.accent} />;

const ClosingTerracotta = (p: ClosingProps) => (
  <ClosingBase {...p} bg={p.pal.accent} fg={p.pal.paper} sub="rgba(251,247,237,0.85)" rule={p.pal.paper} invertSticker />
);

// Due file di tessere di mosaico (i colori di Ravenna) che si accendono una dopo l'altra.
const ClosingMosaico = (p: ClosingProps) => {
  const frame = useCurrentFrame();
  const colors = [p.pal.accent, p.pal.tile2, p.pal.tile3];
  const tiles = (offsetY: number) =>
    Array.from({length: 12}).map((_, i) => {
      const t = rise(frame, 2 + i * (p.fast ? 1 : 2), 10);
      return <div key={`${offsetY}-${i}`} style={{position: 'absolute', top: offsetY, left: i * 90, width: 82, height: 82, background: colors[(i + (offsetY > 900 ? 1 : 0)) % 3], opacity: t, transform: `scale(${0.4 + 0.6 * t}) rotate(${(1 - t) * 20}deg)`, borderRadius: 6}} />;
    });
  return (
    <ClosingBase {...p} bg={p.pal.paper} fg={p.pal.ink} sub={p.pal.muted} rule={p.pal.accent}>
      {tiles(150)}
      {tiles(1690)}
    </ClosingBase>
  );
};

// Solo la frase, piccola e ferma: per un finale quieto.
const ClosingSobria = ({place, lift, sticker, fast, pal}: ClosingProps) => {
  const frame = useCurrentFrame();
  const k = fast ? 0.5 : 1;
  const a = rise(frame, 4 * k, 18 * k);
  const b = rise(frame, 14 * k, 18 * k);
  const c = rise(frame, 22 * k, 14 * k);
  return (
    <AbsoluteFill style={{background: pal.paper, justifyContent: 'center', alignItems: 'flex-start', padding: `0 110px ${lift}px`}}>
      <div style={{width: 160 * a, height: 5, background: pal.accent, marginBottom: 40}} />
      <div style={{opacity: a, fontFamily: serif.fontFamily, fontWeight: 600, fontSize: 108, lineHeight: 1.05, color: pal.ink}}>Scrivici,</div>
      <div style={{opacity: b, fontFamily: serif.fontFamily, fontStyle: 'italic', fontWeight: 500, fontSize: 84, lineHeight: 1.1, color: pal.ink}}>ti diciamo se è disponibile.</div>
      <div style={{opacity: b, marginTop: 56, fontFamily: sans.fontFamily, fontSize: 32, letterSpacing: 4, color: pal.muted, textTransform: 'uppercase'}}>I Monili Ravenna · {place}</div>
      {sticker && <Sticker pal={pal} c={c} invert={false} />}
    </AbsoluteFill>
  );
};

const CLOSINGS = {crema: ClosingCrema, terracotta: ClosingTerracotta, mosaico: ClosingMosaico, sobria: ClosingSobria};

// ── COMPOSIZIONE ────────────────────────────────────────────────────────────
export const ReelGrafica = ({video, videoSeconds, hook, title, detail = '', price, place, closing, titleFrom, plateUntil, closingSeconds = CLOSING_SECONDS, zoom = 1, layout = 'reel', design = {}}: ReelGraficaProps) => {
  const {fps} = useVideoConfig();
  const L = LAYOUTS[layout] ?? LAYOUTS.reel;
  const pal = PALETTES[design.palette ?? 'terracotta'] ?? PALETTES.terracotta;
  const motion: Motion = design.motion ?? 'scorri';
  const Hook = HOOKS[design.hook ?? 'striscia'] ?? HookStriscia;
  const Plate = PLATES[design.plate ?? 'scheda'] ?? PlateScheda;
  const Closing = CLOSINGS[design.closing ?? 'crema'] ?? ClosingCrema;
  const frame = useCurrentFrame();
  const bodyFrames = Math.round(videoSeconds * fps);
  const hookEnd = Math.min(bodyFrames, Math.round(Math.min(3.4, Math.max(2, design.hookSeconds ?? 2.6)) * fps));
  const plateEnd = plateUntil ? Math.min(bodyFrames, Math.round(plateUntil * fps)) : bodyFrames;
  const scale = interpolate(frame, [0, bodyFrames], [1, zoom], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const plateFrom = Math.min(Math.round(titleFrom * fps), Math.max(0, bodyFrames - fps));
  const named = design.scheme && design.scheme !== 'classico' ? SCHEMES[design.scheme] : undefined;
  if (named) {
    // Composizione con struttura propria (dove stanno i testi, che forma hanno, come si muovono).
    const scene: SceneProps = {video, bodyFrames, hook, title, detail, price, place, closing, plateFrom, plateEnd, hookEnd, zoom, L, pal, motion};
    return (
      <AbsoluteFill style={{background: '#000'}}>
        <Sequence name="Video e grafica" durationInFrames={bodyFrames}>
          <named.Body {...scene} />
        </Sequence>
        {closing && (
          <Sequence name="Chiusura" from={bodyFrames}>
            <named.Closing {...scene} />
          </Sequence>
        )}
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{background: '#000'}}>
      <Sequence name="Video" durationInFrames={bodyFrames}>
        <Video name="Video del Reel" src={staticFile(video)} objectFit="cover" style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${scale})`, transformOrigin: '50% 58%'}} />
        {hook.trim() && (
          <Sequence name="Frase d'apertura" durationInFrames={hookEnd}>
            <Hook text={hook} until={hookEnd} top={L.hookTop} size={L.hookSize} pal={pal} motion={motion} />
          </Sequence>
        )}
        {title.trim() && (
          <Sequence name="Targhetta del pezzo" from={plateFrom} durationInFrames={Math.max(1, plateEnd - plateFrom)}>
            <Plate title={title} detail={detail} price={price} place={place} bottom={L.plateBottom} right={L.plateRight} until={Math.max(1, plateEnd - plateFrom)} pal={pal} motion={motion} />
          </Sequence>
        )}
      </Sequence>
      {closing && (
        <Sequence name="Chiusura" from={bodyFrames}>
          <Closing place={place} lift={L.closingLift} sticker={L.sticker} fast={closingSeconds < 2} pal={pal} />
        </Sequence>
      )}
    </AbsoluteFill>
  );
};
