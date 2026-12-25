import {AbsoluteFill, Audio, Easing, Img, interpolate, random, staticFile, useCurrentFrame} from 'remotion';
import {sans, serif} from './common';

// Reel di auguri "biglietto": un grazie scritto a mano su carta crema, senza prodotti né prezzi.
export type BigliettoProps = {
  righe: string[]; // frasi del grazie, entrano una dopo l'altra
  grazie: string; // riga finale del grazie, in corsivo terracotta
  auguri: string; // "Buon Natale"
  da: string; // "da tutte noi"
  firma: string; // "I Monili · Ravenna"
  musica?: string; // file in public/
  logo?: string; // file in public/: se c'è, prende il posto della firma scritta
};

export const BIGLIETTO_FRAMES = 420; // 14 s a 30 fps
const PAPER = '#fbf6ea';
const INK = '#2a241c';
const GOLD = '#b48a3c';
const TERRA = '#a9482e';
const TILES = ['#b48a3c', '#d3a955', '#1f5f6b', '#a9482e', '#c99a45', '#2c4f7c', '#e2c27a'];

const ease = Easing.bezier(0.22, 1, 0.36, 1);
const appear = (f: number, start: number, dur = 22) => ({
  opacity: interpolate(f, [start, start + dur], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
  transform: `translateY(${interpolate(f, [start, start + dur], [18, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: ease})}px)`,
  filter: `blur(${interpolate(f, [start, start + dur], [6, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}px)`,
});

// Rametto disegnato a mano in oro: si traccia da solo
const Rametto: React.FC<{f: number; start: number; y: number; scale?: number}> = ({f, start, y, scale = 1}) => {
  const p = interpolate(f, [start, start + 45], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.ease)});
  const leaves = [
    'M0 0 C -18 -18 -40 -22 -58 -16 C -44 -4 -22 2 0 0',
    'M-30 -6 C -40 -34 -36 -56 -24 -70 C -18 -50 -20 -26 -30 -6',
    'M30 -6 C 40 -34 36 -56 24 -70 C 18 -50 20 -26 30 -6',
    'M0 0 C 18 -18 40 -22 58 -16 C 44 -4 22 2 0 0',
    'M-62 -4 C -80 -20 -100 -20 -116 -12 C -100 0 -80 4 -62 -4',
    'M62 -4 C 80 -20 100 -20 116 -12 C 100 0 80 4 62 -4',
  ];
  return (
    <svg width={300 * scale} height={130 * scale} viewBox="-150 -100 300 130" style={{position: 'absolute', left: 540 - 150 * scale, top: y}}>
      <path d="M-130 8 C -70 -6 70 -6 130 8" fill="none" stroke={GOLD} strokeWidth={2.4} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={p} />
      {leaves.map((d, i) => {
        const lp = interpolate(f, [start + 10 + i * 4, start + 40 + i * 4], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
        return <path key={i} d={d} fill="none" stroke={GOLD} strokeWidth={2} strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={lp} />;
      })}
      <circle cx={0} cy={-84} r={5} fill={TERRA} opacity={interpolate(f, [start + 40, start + 55], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})} />
    </svg>
  );
};

// Fila di tessere di mosaico che si posano una alla volta (Ravenna)
const Tessere: React.FC<{f: number; start: number; y: number}> = ({f, start, y}) => {
  const n = 15;
  const size = 22;
  const gap = 7;
  const total = n * size + (n - 1) * gap;
  return (
    <div style={{position: 'absolute', top: y, left: 540 - total / 2, display: 'flex', gap}}>
      {Array.from({length: n}).map((_, i) => {
        const fromCenter = Math.abs(i - (n - 1) / 2);
        const s = start + fromCenter * 3;
        const o = interpolate(f, [s, s + 12], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
        const rot = (random(`r${i}`) - 0.5) * 10;
        return (
          <div
            key={i}
            style={{
              width: size,
              height: size,
              background: TILES[Math.floor(random(`c${i}`) * TILES.length)],
              borderRadius: 3,
              opacity: o,
              transform: `translateY(${(1 - o) * -14}px) rotate(${rot}deg)`,
              boxShadow: 'inset 0 -3px 0 rgba(0,0,0,0.12), inset 0 2px 0 rgba(255,255,255,0.25)',
            }}
          />
        );
      })}
    </div>
  );
};

export const AuguriBiglietto: React.FC<BigliettoProps> = ({righe, grazie, auguri, da, firma, musica, logo}) => {
  const f = useCurrentFrame();

  // prima parte: il grazie; seconda: gli auguri
  const P2 = 250;
  const part1Out = interpolate(f, [P2 - 22, P2], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const fadeEnd = interpolate(f, [BIGLIETTO_FRAMES - 14, BIGLIETTO_FRAMES], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const fadeIn = interpolate(f, [0, 10], [0, 1], {extrapolateRight: 'clamp'});

  // luce calda che scorre piano sulla carta, come di una finestra
  const lx = interpolate(f, [0, BIGLIETTO_FRAMES], [30, 62]);
  const zoom = interpolate(f, [0, BIGLIETTO_FRAMES], [1.0, 1.04]);

  const starts = righe.map((_, i) => 26 + i * 40);
  const grazieStart = 26 + righe.length * 40 + 14;

  const auguriProgress = interpolate(f, [P2 + 4, P2 + 40], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: ease});

  return (
    <AbsoluteFill style={{backgroundColor: PAPER, opacity: fadeEnd}}>
      {musica ? (
        <Audio
          src={staticFile(musica)}
          volume={(fr) => interpolate(fr, [0, 15, BIGLIETTO_FRAMES - 30, BIGLIETTO_FRAMES], [0, 0.9, 0.9, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}
        />
      ) : null}
      {/* carta: grana e luce */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse 75% 55% at ${lx}% 38%, rgba(255,226,170,0.55), rgba(255,226,170,0) 70%), radial-gradient(ellipse 120% 90% at 50% 50%, rgba(0,0,0,0) 55%, rgba(120,86,40,0.16) 100%)`,
        }}
      />
      <AbsoluteFill style={{opacity: 0.35, mixBlendMode: 'multiply'}}>
        <svg width="1080" height="1920">
          <filter id="grana">
            <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="7" />
            <feColorMatrix values="0 0 0 0 0.55  0 0 0 0 0.45  0 0 0 0 0.32  0 0 0 0.22 0" />
          </filter>
          <rect width="1080" height="1920" filter="url(#grana)" />
        </svg>
      </AbsoluteFill>
      {/* cornice sottile */}
      <div style={{position: 'absolute', inset: 46, border: `2px solid ${GOLD}`, opacity: 0.45 * fadeIn, borderRadius: 6}} />
      <div style={{position: 'absolute', inset: 58, border: `1px solid ${GOLD}`, opacity: 0.3 * fadeIn, borderRadius: 4}} />

      <AbsoluteFill style={{transform: `scale(${zoom})`}}>
        {logo ? (
          <div
            style={{
              position: 'absolute',
              top: 400,
              left: 0,
              right: 0,
              display: 'flex',
              justifyContent: 'center',
              opacity: interpolate(f, [2, 30], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
              transform: `scale(${interpolate(f, [2, 40], [0.94, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: ease})})`,
            }}
          >
            <Img src={staticFile(logo)} style={{width: 620}} />
          </div>
        ) : null}
        {/* PARTE 1: il grazie */}
        <div style={{opacity: part1Out}}>
          {logo ? null : <Rametto f={f} start={4} y={500} scale={1.3} />}
          <div style={{position: 'absolute', top: logo ? 760 : 720, left: 110, right: 110, textAlign: 'center'}}>
            {righe.map((r, i) => (
              <div
                key={i}
                style={{
                  ...appear(f, starts[i]),
                  fontFamily: serif.fontFamily,
                  fontWeight: 500,
                  fontSize: 70,
                  lineHeight: 1.18,
                  color: INK,
                  marginBottom: 34,
                  whiteSpace: 'pre-line',
                }}
              >
                {r}
              </div>
            ))}
            <div
              style={{
                ...appear(f, grazieStart, 28),
                fontFamily: serif.fontFamily,
                fontStyle: 'italic',
                fontWeight: 600,
                fontSize: 96,
                color: TERRA,
                marginTop: 30,
              }}
            >
              {grazie}
            </div>
          </div>
        </div>

        {/* PARTE 2: gli auguri */}
        {f >= P2 ? (
          <>
            {logo ? null : <Rametto f={f} start={P2} y={530} scale={1.5} />}
            <div style={{position: 'absolute', top: logo ? 800 : 770, left: 60, right: 60, textAlign: 'center'}}>
              <div
                style={{
                  fontFamily: serif.fontFamily,
                  fontWeight: 600,
                  fontSize: 168,
                  lineHeight: 1,
                  color: GOLD,
                  letterSpacing: interpolate(auguriProgress, [0, 1], [18, 2]),
                  opacity: auguriProgress,
                  filter: `blur(${(1 - auguriProgress) * 8}px)`,
                }}
              >
                {auguri}
              </div>
            </div>
            <Tessere f={f} start={P2 + 30} y={logo ? 1022 : 992} />
            <div style={{position: 'absolute', top: logo ? 1100 : 1070, left: 60, right: 60, textAlign: 'center'}}>
              <div style={{...appear(f, P2 + 52), fontFamily: serif.fontFamily, fontStyle: 'italic', fontSize: 64, color: INK}}>{da}</div>
              {logo ? null : (
                <div
                  style={{
                    ...appear(f, P2 + 68),
                    fontFamily: sans.fontFamily,
                    fontWeight: 500,
                    fontSize: 38,
                    letterSpacing: 8,
                    textTransform: 'uppercase',
                    color: INK,
                    marginTop: 26,
                  }}
                >
                  {firma}
                </div>
              )}
            </div>
          </>
        ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
