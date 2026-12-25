import {Composition, CalculateMetadataFunction} from 'remotion';
import {AnelloZaffiro} from './AnelloZaffiro';
import {BraccialeLuna, BRACCIALE_FRAMES} from './BraccialeLuna';
import {CopertinaEvidenza, CopertinaProps} from './CopertinaEvidenza';
import {StorieDoveSiamo, StoriaProps} from './StorieDoveSiamo';
import {StorieFoto, StoriaFotoProps, STORIA_FRAMES} from './StorieFoto';
import {AuguriGalla, AuguriProps, AUGURI_FRAMES} from './AuguriGalla';
import {AuguriBiglietto, BigliettoProps, BIGLIETTO_FRAMES} from './AuguriBiglietto';
import {ReelGrafica, ReelGraficaProps, CLOSING_SECONDS, FPS} from './ReelGrafica';

const defaultProps: ReelGraficaProps = {
  video: 'esempio.mp4',
  videoSeconds: 8,
  hook: 'Non sono semplici orecchini.',
  title: 'Orecchini smaltati a fiore',
  price: '39 €',
  place: 'Via Cavour 21, Ravenna',
  closing: true,
  titleFrom: 2.5,
};

const metadata: CalculateMetadataFunction<ReelGraficaProps> = ({props}) => ({
  durationInFrames: Math.max(1, Math.round((props.videoSeconds + (props.closing ? (props.closingSeconds ?? CLOSING_SECONDS) : 0)) * FPS)),
});

export const Root = () => (
  <> 
  <Composition id="AnelloZaffiro" component={AnelloZaffiro} width={1080} height={1920} fps={30} durationInFrames={300} />
  <Composition id="BraccialeLuna" component={BraccialeLuna} width={1080} height={1920} fps={30} durationInFrames={BRACCIALE_FRAMES} />
  <Composition id="CopertinaEvidenza" component={CopertinaEvidenza} width={1080} height={1920} fps={30} durationInFrames={1} defaultProps={{icona: 'gemma'} as CopertinaProps} />
  <Composition id="StorieDoveSiamo" component={StorieDoveSiamo} width={1080} height={1920} fps={30} durationInFrames={1} defaultProps={{storia: 'vetrine'} as StoriaProps} />
  <Composition id="StorieFoto" component={StorieFoto} width={1080} height={1920} fps={30} durationInFrames={STORIA_FRAMES} defaultProps={{storia: 'facciata'} as StoriaFotoProps} />
  <Composition id="AuguriBiglietto" component={AuguriBiglietto} width={1080} height={1920} fps={30} durationInFrames={BIGLIETTO_FRAMES} defaultProps={{righe: ['Quest’anno\nci avete scelto,', 'ci avete scritto,', 'siete passate\nanche solo per un saluto.'], grazie: 'Grazie, di cuore.', auguri: 'Buon Natale', da: 'da tutte noi', firma: 'I Monili · Ravenna'} as BigliettoProps} />
  <Composition id="AuguriGalla" component={AuguriGalla} width={1080} height={1920} fps={30} durationInFrames={AUGURI_FRAMES} defaultProps={{frase1: 'A Ravenna\nanche il cielo', frase2: 'è fatto\ndi pietre.', auguri: 'Buon Natale', grazie: 'Grazie per averci scelto, quest’anno.', firma: 'I Monili · Ravenna'} as AuguriProps} />
  <Composition
    id="ReelGrafica"
    component={ReelGrafica}
    width={1080}
    height={1920}
    fps={FPS}
    durationInFrames={Math.round((defaultProps.videoSeconds + CLOSING_SECONDS) * FPS)}
    defaultProps={defaultProps}
    calculateMetadata={metadata}
  />
  </>
);

