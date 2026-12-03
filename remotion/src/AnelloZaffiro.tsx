import {AbsoluteFill, Interactive, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {Video} from '@remotion/media';

const Apertura = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return <Interactive.Div name="Titolo" style={{position: 'absolute', top: 240, left: 75, right: 150, color: '#fffaf0', fontFamily: 'Georgia, serif', fontSize: 70, lineHeight: 1.1, textShadow: '0 2px 18px rgba(0,0,0,0.8)', opacity: interpolate(frame, [0, 0.4 * fps, 3.3 * fps, 3.7 * fps], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>Zaffiro blu notte</Interactive.Div>;
};

const Chiusura = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return <Interactive.Div name="Invito a scrivere" style={{position: 'absolute', bottom: 360, left: 75, right: 160, color: '#fffaf0', fontFamily: 'Arial, sans-serif', fontSize: 38, lineHeight: 1.3, textShadow: '0 2px 14px rgba(0,0,0,0.95)', opacity: interpolate(frame, [0, 0.4 * fps, 3 * fps, 3.4 * fps], [0, 1, 1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>Argento 925 · misura 17,5<br />Scrivici in DM per la disponibilità</Interactive.Div>;
};

export const AnelloZaffiro = () => {
  const {fps} = useVideoConfig();
  return <AbsoluteFill style={{backgroundColor: '#000'}}>
    <Video name="Video originale" src={staticFile('anello-zaffiro-reel.mp4')} style={{width: '100%', height: '100%', objectFit: 'cover'}} />
    <Sequence name="Apertura" durationInFrames={Math.round(3.7 * fps)}><Apertura /></Sequence>
    <Sequence name="Dettagli e contatto" from={Math.round(6.4 * fps)} durationInFrames={Math.round(3.4 * fps)}><Chiusura /></Sequence>
  </AbsoluteFill>;
};
