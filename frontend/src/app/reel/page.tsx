'use client';

import Link from 'next/link';
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import FileDropzone from '@/components/FileDropzone';
import InstagramShare from '@/components/InstagramShare';
import InstagramPublish from '@/components/InstagramPublish';
import ReelBlenderBrief from '@/components/ReelBlenderBrief';
import './reel-blender.css';
import { API_URL } from '@/lib/apiUrl';

// ── CONFIG ──────────────────────────────────────────────────────────────────
const ACTIVE_REEL_KEY = 'monili_active_reel_id';
const POLL_MS = 3000;
const REEL_MODES = [
  { id: 'foto', label: 'Parto da una foto', short: 'Da foto', hint: 'L’AI scrive la regia e crea il video' },
  { id: 'video', label: 'Ho già un video', short: 'Da video', hint: 'Aggiungo chiusura, copertina e testi' },
  { id: 'blender', label: 'Reel Blender', short: 'Reel Blender', hint: 'Preparo la regia e le inquadrature' },
] as const;
type ReelMode = typeof REEL_MODES[number]['id'];

// ── TIPI ────────────────────────────────────────────────────────────────────
type ReelStatus = 'planning' | 'storyboard_ready' | 'rendering' | 'done' | 'error';
type ReelFormat = 'reel' | 'story';

interface Shot {
  id: string;
  purpose: string;
  source: 'ai' | 'clip';
  clip_index: number | null;
  clip_start: number;
  photo_index: number;
  keyframe_mode: 'ai' | 'original_photo';
  use_model: boolean;
  end_on_product: boolean;
  duration: number;
  camera: string;
  angle: string;
  lighting: string;
  action: string;
  transition_out: string;
  on_screen_text: string;
  keyframe_prompt_en: string;
  motion_prompt_en: string;
}

interface Storyboard {
  title: string;
  concept: string;
  hook: string;
  music_mood: string;
  cover_text: string;
  scene_bible: string;
  shots: Shot[];
}

interface Estimate {
  exact: boolean;
  lines: { shot: string; label: string; usd: number; eur: number; credits?: number | null }[];
  total_usd: number;
  total_eur: number;
  budget_eur: number;
  over_budget: boolean;
  preview_mode: boolean;
  note: string;
}

interface ReelLog {
  time: string;
  agent: string;
  msg: string;
  type: 'info' | 'success' | 'warn' | 'data';
}

interface ReelCopy {
  caption?: string;
  caption_short?: string;
  hashtags?: string[];
  cover_text?: string;
  first_comment?: string;
  story_stickers?: string[];
  music_suggestion?: string;
  best_slot?: string;
  alt_text?: string;
}

interface QaResult {
  ok: boolean;
  score: number | null;
  issues: string;
  checked?: boolean;
}

interface Recipe {
  id: string;
  label: string;
  description: string;
  formats: ReelFormat[];
  uses_model: boolean;
  default_seconds?: number;
}

interface ReelState {
  id: string;
  status: ReelStatus;
  format: ReelFormat;
  recipe?: string;
  poster_cover?: boolean;
  brief: string;
  target_seconds: number;
  video_model: string;
  higgsfield_configured: boolean;
  photos: string[];
  clips: { src: string; duration: number }[];
  storyboard: Storyboard | null;
  estimate: Estimate | null;
  logs: ReelLog[];
  error: string | null;
  showcase?: { reel_id: string; product_id?: string | null; sent_at: string };
  scheda_run_id?: string | null;
  /** "esterno" = video già pronto importato (Gemini/Veo, telefono): niente storyboard da rigenerare. */
  source?: string;
  results: {
    final_video?: string;
    /** Versione Storia (zone sicure di Instagram), solo con la grafica Monili. */
    story_video?: string;
    cover?: string;
    cover_plain?: string;
    cover_qa?: QaResult | null;
    qa_warnings?: { id: string; score: number | null; issues: string }[];
    qa_replaced?: { id: string; issues: string }[];
    copy_markdown?: string;
    shots?: { id: string; video: string; keyframe: string | null; duration: number; engine: string; qa?: QaResult | null }[];
    copy?: ReelCopy;
    preview_only?: boolean;
    fallback_used?: boolean;
  };
}

interface ReelConfig {
  remotion_available?: boolean;
  higgsfield_configured: boolean;
  video_models: { id: string; label: string; min_duration: number; max_duration: number }[];
  default_video_model: string;
  formats: Record<ReelFormat, { label: string; min_seconds: number; max_seconds: number; default_seconds: number }>;
  transitions: string[];
  purposes: string[];
  budget_eur: number;
  recipes: Recipe[];
  default_recipe: string;
  keyframe_models: string[];
  default_keyframe_model: string;
  openai_direct_configured?: boolean;
}

interface ReelListItem {
  id: string;
  status: ReelStatus;
  format: ReelFormat;
  title: string;
  created_at: string;
  final_video?: string;
  cover?: string;
}

const PURPOSE_LABELS: Record<string, string> = {
  hook: 'Hook (primi secondi)',
  dettaglio: 'Dettaglio prodotto',
  indossato: 'Indossato',
  lifestyle: 'Lifestyle',
  outfit: 'Outfit',
  cta: 'Chiusura / CTA',
};
const TRANSITION_LABELS: Record<string, string> = {
  cut: 'Stacco netto',
  dissolve: 'Dissolvenza',
  fade: 'Fade',
  slide: 'Scorrimento',
  slide_up: 'Scorrimento in alto',
  zoom: 'Zoom',
  wipe: 'Tendina',
  circle: 'Cerchio',
};
const STATUS_LABELS: Record<ReelStatus, string> = {
  planning: 'Storyboard in preparazione',
  storyboard_ready: 'Storyboard da approvare',
  rendering: 'Video in produzione',
  done: 'Pronto',
  error: 'Errore',
};

const IMAGE_MODEL_LABELS: Record<string, string> = {
  'openai-direct/gpt-image-2.5-flare': 'GPT-Image-2.5 Flare (OpenAI, consigliato)',
  'openai-direct/gpt-image-2.5-sunburst': 'GPT-Image-2.5 Sunburst (OpenAI, massima precisione)',
  'openai-direct/gpt-image-2': 'GPT-Image-2 (OpenAI diretto)',
  'google/gemini-nano-banana-2.1': 'Nano Banana 2.1 (consigliato)',
  'openai/gpt-image-2.6-sunburst': 'GPT Image 2.6 (OpenRouter, precisione)',
  'openai/gpt-image-2.6-flare': 'GPT Image 2.6 Flare (OpenRouter, veloce)',
  'google/gemini-3.1-flash-image-preview': 'Gemini Flash Image (veloce)',
  'google/gemini-3.1-flash-image': 'Gemini Flash Image',
  'google/gemini-3-pro-image': 'Gemini 3 Pro Image',
};

const fileUrl = (path: string) => `${API_URL}/files/${path}`;

function emptyShot(index: number): Shot {
  return {
    id: `shot_${index + 1}`,
    purpose: 'lifestyle',
    source: 'ai',
    clip_index: null,
    clip_start: 0,
    photo_index: 0,
    keyframe_mode: 'ai',
    use_model: false,
    end_on_product: false,
    duration: 4,
    camera: 'slow push-in',
    angle: '',
    lighting: 'luce naturale calda',
    action: '',
    transition_out: 'dissolve',
    on_screen_text: '',
    keyframe_prompt_en: '',
    motion_prompt_en: '',
  };
}

async function saveFileToDevice(url: string, filename: string) {
  const response = await fetch(url, { cache: 'no-store' });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const blob = await response.blob();
  const file = new File([blob], filename, { type: blob.type || 'video/mp4' });
  const nav = navigator as Navigator & { canShare?: (data?: ShareData) => boolean };
  if (nav.share && nav.canShare?.({ files: [file] })) {
    await nav.share({ files: [file], title: filename });
    return;
  }
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = blobUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(blobUrl);
}

async function readError(res: Response) {
  try {
    const data = await res.json();
    return data.error || `HTTP ${res.status}`;
  } catch {
    return `HTTP ${res.status}`;
  }
}

// ── COMPONENTI PICCOLI ──────────────────────────────────────────────────────
function CopyButton({ text, label = 'Copia' }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className="btn-secondary rs-small-btn"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        } catch {
          /* clipboard non disponibile */
        }
      }}
    >
      {done ? 'Copiato ✓' : label}
    </button>
  );
}

function LogFeed({ logs }: { logs: ReelLog[] }) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: 'nearest' });
  }, [logs.length]);
  return (
    <div className="rs-log">
      {logs.slice(-60).map((line, index) => (
        <div key={index} className={`rs-log-line rs-log-${line.type}`}>
          <span className="rs-log-time">{line.time}</span>
          <span className="rs-log-agent">{line.agent}</span>
          <span>{line.msg}</span>
        </div>
      ))}
      <div ref={endRef} />
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="rs-field">
      <span className="rs-field-label">{label}</span>
      {children}
    </label>
  );
}

// ── PAGINA ──────────────────────────────────────────────────────────────────
export default function ReelStudioPage() {
  const [config, setConfig] = useState<ReelConfig | null>(null);
  const [reel, setReel] = useState<ReelState | null>(null);
  const [history, setHistory] = useState<ReelListItem[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  // form
  const [photos, setPhotos] = useState<File[]>([]);
  const [clips, setClips] = useState<File[]>([]);
  const [brief, setBrief] = useState('');
  const [format, setFormat] = useState<ReelFormat>('reel');
  const [seconds, setSeconds] = useState(12);
  const [videoModel, setVideoModel] = useState('');
  const [recipe, setRecipe] = useState('libera');
  const [mode, setMode] = useState<ReelMode>('foto');
  const [keyframeModel, setKeyframeModel] = useState('');
  const [posterCover, setPosterCover] = useState(true);
  // Video già pronto (Gemini/Veo, telefono)
  const [importFiles, setImportFiles] = useState<File[]>([]);
  const [importTitle, setImportTitle] = useState('');
  const [importNote, setImportNote] = useState('');
  const [importClosing, setImportClosing] = useState(true);
  // Reel già finito: si pubblica com'è, l'AI lo guarda e scrive solo caption e hashtag.
  const [importAsIs, setImportAsIs] = useState(false);
  // Grafica Monili con Remotion: frase d'apertura, targhetta col prezzo, chiusura animata.
  const [importGraphics, setImportGraphics] = useState(true);
  const [importPrice, setImportPrice] = useState('');
  const [importPlace, setImportPlace] = useState('');
  const [importDetail, setImportDetail] = useState('');
  const [importHook, setImportHook] = useState('');
  const [importStory, setImportStory] = useState(true);
  const [importStyle, setImportStyle] = useState('auto');
  const [importKeepAudio, setImportKeepAudio] = useState(false);
  // Il pezzo della Scheda da cui parte il Reel (/reel?pezzo=<run_id>): stessa donna della foto indossata.
  const [piece, setPiece] = useState<Piece | null>(null);
  // Il contenuto del Piano da cui si parte (/reel?piano=<settimana>:<ruolo>): a creazione avvenuta lo segna come creato.
  const [pianoRef, setPianoRef] = useState('');


  // storyboard in modifica
  const [draft, setDraft] = useState<Storyboard | null>(null);
  const [dirty, setDirty] = useState(false);

  const loadHistory = useCallback(async () => {
    try {
      const res = await fetch(`${API_URL}/reels?limit=12`);
      if (res.ok) setHistory((await res.json()).items || []);
    } catch {
      /* backend non raggiungibile */
    }
  }, []);

  const loadReel = useCallback(async (id: string) => {
    const res = await fetch(`${API_URL}/reel/${encodeURIComponent(id)}`, { cache: 'no-store' });
    if (res.status === 404) {
      try { localStorage.removeItem(ACTIVE_REEL_KEY); } catch { /* storage non disponibile */ }
      setReel(null);
      return null;
    }
    if (!res.ok) throw new Error(await readError(res));
    const data: ReelState = await res.json();
    setReel(data);
    return data;
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const wanted = params.get('modo');
    if (wanted === 'video' || wanted === 'blender') setMode(wanted);
  }, []);

  function chooseMode(value: ReelMode) {
    setMode(value);
    const url = new URL(window.location.href);
    if (value === 'foto') url.searchParams.delete('modo');
    else url.searchParams.set('modo', value);
    window.history.replaceState(null, '', url);
  }

  function moveModeFocus(event: KeyboardEvent<HTMLDivElement>) {
    const index = REEL_MODES.findIndex((item) => item.id === mode);
    const last = REEL_MODES.length - 1;
    const nextIndex = ({
      ArrowLeft: index === 0 ? last : index - 1,
      ArrowRight: index === last ? 0 : index + 1,
      Home: 0,
      End: last,
    } as Record<string, number>)[event.key];
    if (nextIndex === undefined) return;
    event.preventDefault();
    const next = REEL_MODES[nextIndex].id;
    chooseMode(next);
    event.currentTarget.querySelector<HTMLButtonElement>(`#reel-mode-${next}`)?.focus();
  }

  useEffect(() => {
    const runId = new URLSearchParams(window.location.search).get('pezzo');
    if (!runId) return;
    fetch(`${API_URL}/missions/${encodeURIComponent(runId)}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => data && setPiece(pieceFromMission(runId, data.results || {})))
      .catch(() => setPiece(null));
  }, []);

  // avvio: config + recupero reel attivo
  useEffect(() => {
    (async () => {
      try {
        const res = await fetch(`${API_URL}/reel/config`);
        if (res.ok) {
          const cfg: ReelConfig = await res.json();
          setConfig(cfg);
          setVideoModel(cfg.default_video_model);
          setRecipe(cfg.default_recipe || 'libera');
          setKeyframeModel(cfg.default_keyframe_model || '');
          // Dal Piano: skill, brief e riferimento arrivano già compilati (/reel?pezzo=..&skill=..&brief=..&piano=..).
          const fromPlan = new URLSearchParams(window.location.search);
          const wantedSkill = fromPlan.get('skill') || '';
          if (wantedSkill && cfg.recipes.some((item) => item.id === wantedSkill)) setRecipe(wantedSkill);
          const wantedBrief = fromPlan.get('brief') || '';
          if (wantedBrief) setBrief(wantedBrief.slice(0, 1500));
          setPianoRef(fromPlan.get('piano') || '');
        } else {
          setError('Backend raggiungibile ma Reel Studio non attivo: aggiorna il backend.');
        }
      } catch {
        setError(`Backend non raggiungibile su ${API_URL}`);
      }
      // /reel?reel=<id> apre quel Reel; /reel?pezzo=<id> parte dal modulo (non dall'ultimo Reel aperto).
      const params = new URLSearchParams(window.location.search);
      const wanted = params.get('reel') || '';
      let saved = '';
      if (wanted) {
        saved = wanted;
        try { localStorage.setItem(ACTIVE_REEL_KEY, wanted); } catch { /* storage non disponibile */ }
      } else if (!params.get('pezzo') && params.get('modo') !== 'blender') {
        try { saved = localStorage.getItem(ACTIVE_REEL_KEY) || ''; } catch { /* storage non disponibile */ }
      }
      if (saved) {
        try { await loadReel(saved); } catch { /* reel non più disponibile */ }
      }
      loadHistory();
    })();
  }, [loadReel, loadHistory]);

  // polling mentre il backend lavora
  useEffect(() => {
    if (!reel || (reel.status !== 'planning' && reel.status !== 'rendering')) return;
    const timer = setInterval(() => {
      loadReel(reel.id).catch(() => undefined);
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [reel, loadReel]);

  // sincronizza la bozza quando arriva un nuovo storyboard
  useEffect(() => {
    if (reel?.storyboard && !dirty) setDraft(JSON.parse(JSON.stringify(reel.storyboard)));
    if (reel?.status === 'done') loadHistory();
  }, [reel?.storyboard, reel?.status, dirty, loadHistory]);

  useEffect(() => {
    if (!config) return;
    const spec = config.formats[format];
    setSeconds(spec.default_seconds);
  }, [format, config]);

  const openReel = async (id: string) => {
    setError('');
    setDirty(false);
    try { localStorage.setItem(ACTIVE_REEL_KEY, id); } catch { /* storage non disponibile */ }
    try {
      await loadReel(id);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (exc) {
      setError(String(exc));
    }
  };

  const newReel = () => {
    try { localStorage.removeItem(ACTIVE_REEL_KEY); } catch { /* storage non disponibile */ }
    setReel(null);
    setDraft(null);
    setDirty(false);
    setError('');
    setPhotos([]);
    setClips([]);
    setBrief('');
    loadHistory();
  };

  const createReel = async () => {
    if (!photos.length && !piece) {
      setError('Carica almeno una foto del prodotto.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const form = new FormData();
      photos.forEach((file) => form.append('photos', file));
      clips.forEach((file) => form.append('clips', file));
      form.append('brief', brief);
      form.append('format', format);
      form.append('target_seconds', String(seconds));
      form.append('video_model', videoModel);
      form.append('recipe', recipe);
      if (keyframeModel) form.append('keyframe_model', keyframeModel);
      form.append('poster_cover', posterCover ? 'true' : 'false');
      if (piece) form.append('scheda_run_id', piece.runId);
      if (pianoRef) form.append('piano', pianoRef);
      const res = await fetch(`${API_URL}/reel/create`, { method: 'POST', body: form });
      if (!res.ok) throw new Error(await readError(res));
      const data: ReelState = await res.json();
      setPianoRef('');
      try { localStorage.setItem(ACTIVE_REEL_KEY, data.id); } catch { /* storage non disponibile */ }
      setDirty(false);
      setReel(data);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const importVideo = async () => {
    if (!importFiles.length) {
      setError('Carica il video.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const form = new FormData();
      form.append('video', importFiles[0]);
      form.append('title', importTitle);
      form.append('note', importNote);
      form.append('add_closing', importClosing && !importAsIs ? 'true' : 'false');
      form.append('as_is', importAsIs ? 'true' : 'false');
      if (piece) form.append('scheda_run_id', piece.runId);
      form.append('graphics', importGraphics && !importAsIs && config?.remotion_available ? 'true' : 'false');
      form.append('price', importPrice);
      form.append('location', importPlace);
      form.append('detail', importDetail);
      form.append('hook', importHook);
      form.append('story', importStory ? 'true' : 'false');
      form.append('graphics_style', importStyle);
      form.append('keep_audio', importKeepAudio ? 'true' : 'false');
      const res = await fetch(`${API_URL}/reel/import`, { method: 'POST', body: form });
      if (!res.ok) throw new Error(await readError(res));
      const data: ReelState = await res.json();
      try { localStorage.setItem(ACTIVE_REEL_KEY, data.id); } catch { /* storage non disponibile */ }
      setImportFiles([]);
      setImportTitle('');
      setImportNote('');
      setDirty(false);
      setReel(data);
      loadHistory();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const saveDraft = async (): Promise<ReelState | null> => {
    if (!reel || !draft) return null;
    const res = await fetch(`${API_URL}/reel/${reel.id}/storyboard`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ storyboard: draft, video_model: reel.video_model }),
    });
    if (!res.ok) throw new Error(await readError(res));
    const data: ReelState = await res.json();
    setReel(data);
    setDirty(false);
    return data;
  };

  const recalc = async () => {
    setBusy(true);
    setError('');
    try {
      await saveDraft();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const changeVideoModel = async (model: string) => {
    if (!reel || !draft) return;
    setBusy(true);
    try {
      const res = await fetch(`${API_URL}/reel/${reel.id}/storyboard`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ storyboard: draft, video_model: model }),
      });
      if (!res.ok) throw new Error(await readError(res));
      setReel(await res.json());
      setDirty(false);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const render = async () => {
    if (!reel) return;
    setBusy(true);
    setError('');
    try {
      let current = reel;
      if (dirty) current = (await saveDraft()) || reel;
      const estimate = current.estimate;
      let confirmOver = false;
      if (estimate?.over_budget) {
        confirmOver = window.confirm(
          `Costo stimato ${estimate.total_eur.toFixed(2)} € — sopra il tuo budget di ${estimate.budget_eur.toFixed(2)} €. Procedo lo stesso?`,
        );
        if (!confirmOver) return;
      }
      const res = await fetch(`${API_URL}/reel/${current.id}/render`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ confirm_over_budget: confirmOver }),
      });
      if (!res.ok) throw new Error(await readError(res));
      setReel(await res.json());
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const updateShot = (index: number, patch: Partial<Shot>) => {
    if (!draft) return;
    const shots = draft.shots.map((shot, i) => (i === index ? { ...shot, ...patch } : shot));
    setDraft({ ...draft, shots });
    setDirty(true);
  };

  const moveShot = (index: number, delta: number) => {
    if (!draft) return;
    const target = index + delta;
    if (target < 0 || target >= draft.shots.length) return;
    const shots = [...draft.shots];
    [shots[index], shots[target]] = [shots[target], shots[index]];
    setDraft({ ...draft, shots });
    setDirty(true);
  };

  const removeShot = (index: number) => {
    if (!draft || draft.shots.length <= 1) return;
    setDraft({ ...draft, shots: draft.shots.filter((_, i) => i !== index) });
    setDirty(true);
  };

  const addShot = () => {
    if (!draft || draft.shots.length >= 6) return;
    setDraft({ ...draft, shots: [...draft.shots, emptyShot(draft.shots.length)] });
    setDirty(true);
  };

  const totalSeconds = draft?.shots.reduce((sum, shot) => sum + Number(shot.duration || 0), 0) ?? 0;
  const hfReady = reel ? reel.higgsfield_configured : config?.higgsfield_configured;
  const editable =
    reel && reel.source !== 'esterno' && (reel.status === 'storyboard_ready' || reel.status === 'error' || reel.status === 'done') && draft;

  const blenderMode = !reel && mode === 'blender';
  const deleteFromArchive = async (item: { id: string; title?: string }) => {
    const name = item.title || item.id;
    if (!window.confirm(`Togliere «${name}» dall'archivio?
Non viene cancellato da Instagram e finisce nel cestino dello Studio.`)) return;
    try {
      const res = await fetch(`${API_URL}/reel/${encodeURIComponent(item.id)}`, { method: 'DELETE' });
      if (!res.ok) throw new Error(await readError(res));
      if (reel?.id === item.id) {
        try { localStorage.removeItem(ACTIVE_REEL_KEY); } catch { /* storage non disponibile */ }
        setReel(null);
      }
      await loadHistory();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Non riesco a eliminare il Reel');
    }
  };

  const videoArchive = (
    <div className="rs-history-grid">
        {history.map((item) => (
          <div key={item.id} className="rs-history-cell">
            <button type="button" className="rs-history-item" onClick={() => openReel(item.id)}>
              {item.cover ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={fileUrl(item.cover)} alt={item.title} />
              ) : (
                <div className="rs-history-placeholder">{item.format === 'story' ? 'Story' : 'Reel'}</div>
              )}
              <span className="rs-history-title">{item.title || item.id}</span>
              <span className="rs-history-status">{STATUS_LABELS[item.status] || item.status}</span>
            </button>
            <button type="button" className="rs-history-delete" aria-label={`Elimina ${item.title || item.id} dall'archivio`}
              onClick={() => deleteFromArchive(item)}>✕</button>
          </div>
        ))}
    </div>
  );

  return (
    <div className={blenderMode ? 'rs-page rb-route' : 'rs-page'}>
      {!blenderMode && <header className="page-head">
        <h1 className="page-title">Reel</h1>
        <p className="page-lead">
          Video e storie dai tuoi pezzi.{' '}
          <span className={`rs-engine ${hfReady ? 'rs-engine-on' : 'rs-engine-off'}`}>
            {hfReady ? 'Higgsfield attivo' : 'Modalità anteprima'}
          </span>
        </p>
      </header>}

      <div className="rs-main">
        {mode !== 'blender' && !hfReady && config && (
          <div className="rs-banner">
            <strong>Higgsfield non ancora collegato.</strong> Puoi provare tutto il flusso: i video vengono creati
            animando i fotogrammi chiave (anteprima gratuita, solo costi OpenRouter). Quando inserisci la API key nel
            backend, le stesse inquadrature diventano video AI veri.
          </div>
        )}
        {error && <div className="rs-error">{error}</div>}

        {/* ── SCELTA DELLA STRADA ───────────────────────────────────── */}
        {!reel && (
          <div className={blenderMode ? 'rs-modes rb-reel-modes' : 'rs-modes'} role="tablist" aria-label="Modalità Reel" onKeyDown={moveModeFocus}>
            {REEL_MODES.map(({ id, label, short, hint }) => (
              <button key={id} id={`reel-mode-${id}`} type="button" role="tab" aria-selected={mode === id} tabIndex={mode === id ? 0 : -1}
                aria-controls="reel-mode-content" className="rs-mode" onClick={() => chooseMode(id)}>
                <strong>{blenderMode ? short : label}</strong>
                <span>{hint}</span>
              </button>
            ))}
          </div>
        )}

        <div id="reel-mode-content" role={!reel ? 'tabpanel' : undefined} aria-labelledby={!reel ? `reel-mode-${mode}` : undefined}>
        {piece && !reel && mode !== 'blender' && <PieceBanner piece={piece} onClear={() => setPiece(null)} />}
        {!reel && mode === 'blender' && (
          <ReelBlenderBrief product={piece?.title} pieceId={piece?.runId ?? ''} initialBrief={brief} />
        )}

        {/* ── NUOVO REEL ─────────────────────────────────────────────── */}
        {!reel && mode === 'foto' && (
          <section className="card rs-card">
            <div className="label-eyebrow">Dalla foto al video</div>
            <h2 className="rs-h1">Scegli le foto</h2>
            <p className="rs-muted">
              Carica 1-3 foto del prodotto. Se vuoi, aggiungi fino a 3 clip vere girate in negozio: il regista AI le
              mescola con le scene generate. Senza clip, fa tutto l&apos;AI.
            </p>

            <div className="rs-grid-2">
              <FileDropzone
                files={photos}
                onFiles={setPhotos}
                accept="image/*,.heic,.heif"
                max={3}
                kind="photo"
                title="Foto del prodotto"
                hint="Da 1 a 3 foto. Anche scattate al volo."
                note={piece ? 'Usiamo la foto della scheda: se vuoi, aggiungine altre.' : undefined}
              />
              <FileDropzone
                files={clips}
                onFiles={setClips}
                accept="video/mp4,video/quicktime,.mov,.mp4,.m4v"
                max={3}
                kind="video"
                title="Clip girate in negozio"
                hint="Facoltative, fino a 3. Senza clip fa tutto l'AI."
              />
            </div>

            <Field label="Brief (facoltativo)">
              <textarea
                className="brief-area"
                rows={3}
                value={brief}
                onChange={(e) => setBrief(e.target.value)}
                placeholder="Es. orecchini per le serate di novembre, prezzo 39€, mood elegante ma non troppo"
              />
            </Field>

            {recipe !== 'libera' && (
              <p className="rs-hint rs-from-plan">
                Dal Piano: {config?.recipes.find((item) => item.id === recipe)?.label || recipe}. La regia segue questa idea.
              </p>
            )}

            {!piece && config?.recipes.find((item) => item.id === recipe)?.uses_model && (
              <WomanNote />
            )}

            <div className="rs-grid-3">
              <Field label="Formato">
                <div className="rs-toggle">
                  {(['reel', 'story'] as ReelFormat[]).map((item) => (
                    <button
                      key={item}
                      type="button"
                      className={format === item ? 'btn-mission rs-toggle-btn' : 'btn-secondary rs-toggle-btn'}
                      onClick={() => setFormat(item)}
                    >
                      {item === 'reel' ? 'Reel' : 'Story video'}
                    </button>
                  ))}
                </div>
              </Field>
              <Field label={`Durata: ${seconds}s`}>
                <input
                  type="range"
                  min={config?.formats[format].min_seconds ?? 5}
                  max={config?.formats[format].max_seconds ?? 20}
                  value={seconds}
                  onChange={(e) => setSeconds(Number(e.target.value))}
                />
              </Field>
            </div>

            <details className="rs-engines">
              <summary className="btn-secondary details-toggle">Motori (foto e video)</summary>
              <div className="rs-grid-3" style={{ marginTop: 10 }}>
              <Field label="Motore immagini">
                <select value={keyframeModel} onChange={(e) => setKeyframeModel(e.target.value)} className="rs-input">
                  {(config?.keyframe_models || []).map((model) => (
                    <option key={model} value={model}>{IMAGE_MODEL_LABELS[model] || model}</option>
                  ))}
                </select>
              </Field>
              <Field label="Motore video">
                <select value={videoModel} onChange={(e) => setVideoModel(e.target.value)} className="rs-input">
                  {config?.video_models.map((model) => (
                    <option key={model.id} value={model.id}>{model.label}</option>
                  ))}
                </select>
              </Field>
              </div>
            </details>

            <label className="rs-check">
              <input type="checkbox" checked={posterCover} onChange={(e) => setPosterCover(e.target.checked)} />
              <span>Copertina poster in stile Monili (serif su fondo crema, ~0,12 €)</span>
            </label>

            <button type="button" className="btn-mission rs-cta" disabled={busy || (!photos.length && !piece) || !config} onClick={createReel}>
              {busy ? 'Caricamento...' : 'Crea storyboard'}
            </button>
            <p className="rs-hint">Prima vedi lo storyboard e il costo stimato: i crediti video si spendono solo quando approvi.</p>
          </section>
        )}

        {/* ── VIDEO GIÀ PRONTO ───────────────────────────────────────── */}
        {!reel && mode === 'video' && (
          <section className="card rs-card">
            <div className="label-eyebrow">Video già pronto</div>
            <h2 className="rs-h1">Carica il video</h2>
            <p className="rs-muted">
              Fatto con Gemini (Veo) o girato col telefono, in verticale 9:16. Lo Studio aggiunge la chiusura, la
              copertina e i testi: poi lo mandi sul sito e su Instagram come gli altri Reel. Non costa crediti video.
            </p>
            <label className="rs-check">
              <input type="checkbox" checked={importAsIs} onChange={(e) => setImportAsIs(e.target.checked)} />
              <span>
                <strong>Reel già finito: pubblicalo com&apos;è.</strong> Il video non viene toccato (niente chiusura, grafica o
                ricodifica): l&apos;AI lo guarda e scrive solo caption, hashtag e primo commento. Poi lo pubblichi su Instagram.
              </span>
            </label>
            <FileDropzone
              files={importFiles}
              onFiles={setImportFiles}
              accept="video/mp4,video/quicktime,.mov,.mp4,.m4v"
              max={1}
              kind="video"
              title="Video verticale"
              hint="MP4 o MOV, fino a 57 secondi."
            />
            <div className="rs-grid-2">
              <Field label={importAsIs ? "Titolo (vuoto = lo sceglie l'AI)" : 'Titolo'}>
                <input
                  className="rs-input"
                  value={importTitle}
                  onChange={(e) => setImportTitle(e.target.value)}
                  placeholder="Es. Il bomber ricamato sotto i portici"
                />
              </Field>
              <Field label="Di cosa parla (per i testi)">
                <input
                  className="rs-input"
                  value={importNote}
                  onChange={(e) => setImportNote(e.target.value)}
                  placeholder="Es. bomber tortora con ricami a fiore, foulard arancio"
                />
              </Field>
            </div>
            {config?.remotion_available && !importAsIs && (
              <div className="rs-graphics">
                <label className="rs-check">
                  <input type="checkbox" checked={importGraphics} onChange={(e) => setImportGraphics(e.target.checked)} />
                  <span>
                    <strong>Grafica Monili</strong>: frase d&apos;apertura, targhetta col nome e il prezzo, chiusura animata.
                    Il render richiede circa un minuto.
                  </span>
                </label>
                {importGraphics && (
                  <div className="rs-grid-2">
                    <Field label="Materiale e pietre (riga sotto il nome)">
                      <input className="rs-input" value={importDetail} onChange={(e) => setImportDetail(e.target.value)} placeholder="Es. Argento 925, zaffiro cabochon · Misura 17,5" />
                    </Field>
                    <Field label="Frase d'apertura (vuota = la scrive l'AI)">
                      <input className="rs-input" value={importHook} onChange={(e) => setImportHook(e.target.value)} placeholder="Es. Un blu che non passa inosservato." />
                    </Field>
                    <Field label="Stile della grafica">
                      <select className="rs-input" value={importStyle} onChange={(e) => setImportStyle(e.target.value)}>
                        <option value="auto">Automatico: lo sceglie l&apos;AI, cambia ogni volta</option>
                        <option value="classico">Classico (striscia crema e targhetta)</option>
                        <option value="editoriale">Editoriale (titolo grande, da rivista)</option>
                        <option value="leggero">Leggero (solo testo, senza riquadri)</option>
                        <option value="colorato">Colorato (pastiglie a tinta piena)</option>
                        <option value="cornice">Cornice (stampa in galleria, polaroid finale)</option>
                        <option value="copertina">Copertina (nome enorme, dati in verticale)</option>
                        <option value="cartellino">Cartellino (frase a mano, prezzo appeso a un filo)</option>
                        <option value="mosaico">Mosaico (tessere di Ravenna, sigillo rotondo)</option>
                        <option value="vetrina">Vetrina (scuro e dorato, lettere romane)</option>
                      </select>
                    </Field>
                    <Field label="Prezzo sulla targhetta (facoltativo)">
                      <input className="rs-input" value={importPrice} onChange={(e) => setImportPrice(e.target.value)} placeholder="Es. 39 €" />
                    </Field>
                    <Field label="Negozio sulla targhetta">
                      <select className="rs-input" value={importPlace} onChange={(e) => setImportPlace(e.target.value)}>
                        <option value="">Via Cavour, Ravenna</option>
                        <option value="via-cavour-17">Via Cavour 17 (argento e pietre)</option>
                        <option value="via-cavour-21">Via Cavour 21 (il resto)</option>
                      </select>
                    </Field>
                  </div>
                )}
                {importGraphics && (
                  <>
                    <label className="rs-check">
                      <input type="checkbox" checked={importStory} onChange={(e) => setImportStory(e.target.checked)} />
                      <span>Crea anche la <strong>versione Storia</strong> (targhetta e chiusura più in alto, fuori dalle zone coperte da Instagram).</span>
                    </label>
                    <label className="rs-check">
                      <input type="checkbox" checked={importKeepAudio} onChange={(e) => setImportKeepAudio(e.target.checked)} />
                      <span>Tieni l&apos;audio del video (utile per l&apos;ASMR). Un audio quasi muto resta com&apos;è.</span>
                    </label>
                  </>
                )}
              </div>
            )}
            {!importAsIs && <label className="rs-check">
              <input type="checkbox" checked={importClosing} onChange={(e) => setImportClosing(e.target.checked)} />
              <span>Aggiungi la chiusura &quot;Ti piace? Scrivici, ti diciamo se è disponibile.&quot; (2,5 s su fondo crema; 1,5 s con la grafica Monili)</span>
            </label>}
            <button type="button" className="btn-mission rs-cta" disabled={busy || !importFiles.length} onClick={importVideo}>
              {busy ? (importAsIs ? 'Guardo il video e scrivo i testi...' : 'Preparazione...') : importAsIs ? 'Scrivi caption e hashtag' : 'Importa video'}
            </button>
          </section>
        )}

        </div>
        {/* ── REEL ATTIVO ────────────────────────────────────────────── */}
        {reel && (
          <section className="card rs-card">
            <div className="rs-reel-head">
              <div>
                <div className="label-eyebrow">
                  {reel.format === 'story' ? 'Story video' : 'Reel'}
                  {reel.recipe && reel.recipe !== 'libera' ? ` · /${reel.recipe}` : ''} · {STATUS_LABELS[reel.status]}
                </div>
                <h2 className="rs-h1">{reel.storyboard?.title || 'Nuovo reel'}</h2>
                {reel.storyboard?.concept && <p className="rs-muted">{reel.storyboard.concept}</p>}
              </div>
              <button type="button" className="btn-secondary rs-small-btn" onClick={newReel}>+ Nuovo</button>
            </div>

            {(reel.status === 'planning' || reel.status === 'rendering') && (
              <div className="rs-working">
                <span className="status-dot active" />
                {reel.status === 'planning'
                  ? 'Il regista sta analizzando il prodotto e scrivendo lo storyboard (1-2 minuti)...'
                  : 'Produzione in corso: fotogrammi, video, montaggio e testi. Con Higgsfield servono alcuni minuti per inquadratura.'}
              </div>
            )}

            {reel.status === 'error' && reel.error && <div className="rs-error">{reel.error}</div>}

            {/* risultato */}
            {reel.status === 'done' && reel.results.final_video && (
              <ResultView reel={reel} onSent={() => void loadReel(reel.id)} />
            )}

            {/* storyboard */}
            {editable && draft && (
              <details className="rs-storyboard-wrap" open={reel.status !== 'done'}>
              <summary className="rs-storyboard-summary">{reel.status === 'done' ? 'Modifica lo storyboard e rigenera' : `Storyboard · ${draft.shots.length} inquadrature · ${totalSeconds.toFixed(0)}s`}</summary>
              <div className="rs-storyboard">
                <div className="rs-grid-2">
                  <Field label="Hook (primi 1,5 secondi)">
                    <input className="rs-input" value={draft.hook} onChange={(e) => { setDraft({ ...draft, hook: e.target.value }); setDirty(true); }} />
                  </Field>
                  <Field label="Testo copertina">
                    <input className="rs-input" value={draft.cover_text} onChange={(e) => { setDraft({ ...draft, cover_text: e.target.value }); setDirty(true); }} />
                  </Field>
                </div>
                <Field label="Scena unica del video (vale per tutte le inquadrature AI)">
                  <textarea
                    className="brief-area"
                    rows={3}
                    value={draft.scene_bible || ''}
                    onChange={(e) => { setDraft({ ...draft, scene_bible: e.target.value }); setDirty(true); }}
                  />
                </Field>
                <div className="rs-muted rs-small">Audio consigliato: {draft.music_mood || '—'} (sceglilo tra gli audio di tendenza su Instagram)</div>

                <div className="rs-shots">
                  {draft.shots.map((shot, index) => (
                    <ShotEditor
                      key={`${shot.id}-${index}`}
                      shot={shot}
                      index={index}
                      count={draft.shots.length}
                      reel={reel}
                      config={config}
                      onChange={(patch) => updateShot(index, patch)}
                      onMove={(delta) => moveShot(index, delta)}
                      onRemove={() => removeShot(index)}
                    />
                  ))}
                </div>
                {draft.shots.length < 6 && (
                  <button type="button" className="btn-secondary rs-small-btn" onClick={addShot}>+ Aggiungi inquadratura</button>
                )}

                <EstimatePanel
                  estimate={reel.estimate}
                  dirty={dirty}
                  totalSeconds={totalSeconds}
                  videoModel={reel.video_model}
                  config={config}
                  busy={busy}
                  onModelChange={changeVideoModel}
                  onRecalc={recalc}
                />

                <button type="button" className="btn-mission rs-cta" disabled={busy} onClick={render}>
                  {busy ? 'Attendi...' : reel.status === 'done' ? 'Rigenera il video' : reel.higgsfield_configured ? 'Approva e genera il video' : 'Genera anteprima video'}
                </button>
              </div>
              </details>
            )}

            {reel.logs.length > 0 && (
              <details className="rs-details" open={reel.status === 'planning' || reel.status === 'rendering' || reel.status === 'error'}>
                <summary>Diario di produzione ({reel.logs.length})</summary>
                <LogFeed logs={reel.logs} />
              </details>
            )}
          </section>
        )}

        {/* ── ARCHIVIO ───────────────────────────────────────────────── */}
        {history.length > 0 && (
          <section className="rs-history">
            {blenderMode ? <details className="rb-details">
              <summary>Archivio video</summary>
              {videoArchive}
            </details> : <>
              <div className="rs-section-title">Archivio video</div>
              {videoArchive}
            </>}
          </section>
        )}
      </div>
    </div>
  );
}

// ── EDITOR INQUADRATURA ─────────────────────────────────────────────────────
function ShotEditor({
  shot, index, count, reel, config, onChange, onMove, onRemove,
}: {
  shot: Shot;
  index: number;
  count: number;
  reel: ReelState;
  config: ReelConfig | null;
  onChange: (patch: Partial<Shot>) => void;
  onMove: (delta: number) => void;
  onRemove: () => void;
}) {
  const produced = reel.results.shots?.find((item) => item.id === shot.id);
  const thumb = produced?.keyframe || (shot.source === 'ai' ? reel.photos[shot.photo_index] : null);
  const purposes = config?.purposes || Object.keys(PURPOSE_LABELS);
  const transitions = config?.transitions || Object.keys(TRANSITION_LABELS);
  return (
    <div className="rs-shot">
      <div className="rs-shot-head">
        <span className="step-badge">{index + 1}</span>
        <select className="rs-input rs-shot-purpose" value={shot.purpose} onChange={(e) => onChange({ purpose: e.target.value })}>
          {purposes.map((p) => <option key={p} value={p}>{PURPOSE_LABELS[p] || p}</option>)}
        </select>
        <div className="rs-shot-tools">
          <button type="button" className="btn-ghost" disabled={index === 0} onClick={() => onMove(-1)} aria-label="Sposta su">↑</button>
          <button type="button" className="btn-ghost" disabled={index === count - 1} onClick={() => onMove(1)} aria-label="Sposta giu">↓</button>
          <button type="button" className="btn-ghost" disabled={count <= 1} onClick={onRemove} aria-label="Elimina">✕</button>
        </div>
      </div>

      <div className="rs-shot-body">
        {thumb && (
          // eslint-disable-next-line @next/next/no-img-element
          <img className="rs-shot-thumb" src={fileUrl(thumb)} alt={`inquadratura ${index + 1}`} />
        )}
        <div className="rs-shot-fields">
          <div className="rs-grid-3">
            <Field label="Fonte">
              <select
                className="rs-input"
                value={shot.source}
                onChange={(e) => {
                  const source = e.target.value as Shot['source'];
                  onChange({ source, clip_index: source === 'clip' ? (shot.clip_index ?? 0) : null });
                }}
              >
                <option value="ai">Scena AI</option>
                {reel.clips.length > 0 && <option value="clip">Clip reale</option>}
              </select>
            </Field>
            {shot.source === 'clip' ? (
              <Field label="Quale clip">
                <select className="rs-input" value={shot.clip_index ?? 0} onChange={(e) => onChange({ clip_index: Number(e.target.value) })}>
                  {reel.clips.map((clip, i) => <option key={i} value={i}>Clip {i + 1} ({clip.duration}s)</option>)}
                </select>
              </Field>
            ) : (
              <Field label="Fotogramma">
                <select className="rs-input" value={shot.keyframe_mode} onChange={(e) => onChange({ keyframe_mode: e.target.value as Shot['keyframe_mode'] })}>
                  <option value="ai">Scena AI dal prodotto</option>
                  <option value="original_photo">Foto reale (massima fedeltà)</option>
                </select>
              </Field>
            )}
            <Field label="Durata (s)">
              <input
                className="rs-input"
                type="number"
                min={1}
                max={15}
                step={shot.source === 'clip' ? 0.5 : 1}
                value={shot.duration}
                onChange={(e) => onChange({ duration: Number(e.target.value) })}
              />
            </Field>
          </div>
          {shot.source === 'ai' && shot.keyframe_mode === 'ai' && (
            <label className="rs-check">
              <input type="checkbox" checked={!!shot.use_model} onChange={(e) => onChange({ use_model: e.target.checked })} />
              <span>Con la donna del Reel</span>
            </label>
          )}
          {shot.source === 'ai' && (
            <label className="rs-check">
              <input type="checkbox" checked={!!shot.end_on_product} onChange={(e) => onChange({ end_on_product: e.target.checked })} />
              <span>Finisci la scena sulla foto vera del prodotto</span>
            </label>
          )}
          {shot.source === 'clip' && (
            <Field label="Parti dal secondo">
              <input className="rs-input" type="number" min={0} max={Math.max(0, (reel.clips[shot.clip_index ?? 0]?.duration ?? 1) - 1)} step={0.5} value={shot.clip_start} onChange={(e) => onChange({ clip_start: Number(e.target.value) })} />
            </Field>
          )}
          {shot.source === 'ai' && reel.photos.length > 1 && (
            <Field label="Foto di partenza">
              <select className="rs-input" value={shot.photo_index} onChange={(e) => onChange({ photo_index: Number(e.target.value) })}>
                {reel.photos.map((_, i) => <option key={i} value={i}>Foto {i + 1}</option>)}
              </select>
            </Field>
          )}
          <Field label="Cosa succede">
            <textarea className="brief-area" rows={2} value={shot.action} onChange={(e) => onChange({ action: e.target.value })} />
          </Field>
          <Field label="Testo a schermo">
            <input className="rs-input" value={shot.on_screen_text} onChange={(e) => onChange({ on_screen_text: e.target.value })} />
          </Field>
          <details className="rs-details">
            <summary>Regia: {[shot.camera, shot.lighting, index < count - 1 ? TRANSITION_LABELS[shot.transition_out] || shot.transition_out : ''].filter(Boolean).join(' · ') || 'camera, luce, transizione'}</summary>
          {shot.source === 'ai' && (
            <div className="rs-grid-3">
              <Field label="Camera">
                <input className="rs-input" value={shot.camera} onChange={(e) => onChange({ camera: e.target.value })} />
              </Field>
              <Field label="Angolazione">
                <input className="rs-input" value={shot.angle} onChange={(e) => onChange({ angle: e.target.value })} />
              </Field>
              <Field label="Luce">
                <input className="rs-input" value={shot.lighting} onChange={(e) => onChange({ lighting: e.target.value })} />
              </Field>
            </div>
          )}
          {index < count - 1 && (
            <Field label="Transizione verso la prossima">
              <select className="rs-input" value={shot.transition_out} onChange={(e) => onChange({ transition_out: e.target.value })}>
                {transitions.map((t) => <option key={t} value={t}>{TRANSITION_LABELS[t] || t}</option>)}
              </select>
            </Field>
          )}
          {shot.source === 'ai' && (
            <>
              <Field label="Prompt fotogramma chiave (inglese)">
                <textarea className="brief-area" rows={3} value={shot.keyframe_prompt_en} onChange={(e) => onChange({ keyframe_prompt_en: e.target.value })} />
              </Field>
              <Field label="Prompt movimento video (inglese)">
                <textarea className="brief-area" rows={3} value={shot.motion_prompt_en} onChange={(e) => onChange({ motion_prompt_en: e.target.value })} />
              </Field>
            </>
          )}
          </details>
        </div>
      </div>
    </div>
  );
}

// ── STIMA ───────────────────────────────────────────────────────────────────
function EstimatePanel({
  estimate, dirty, totalSeconds, videoModel, config, busy, onModelChange, onRecalc,
}: {
  estimate: Estimate | null;
  dirty: boolean;
  totalSeconds: number;
  videoModel: string;
  config: ReelConfig | null;
  busy: boolean;
  onModelChange: (model: string) => void;
  onRecalc: () => void;
}) {
  return (
    <div className={`rs-estimate ${estimate?.over_budget ? 'rs-estimate-over' : ''}`}>
      <div className="rs-estimate-top">
        <div>
          <div className="label-eyebrow">Costo stimato di questo video</div>
          <div className="rs-estimate-total">
            {dirty ? '—' : `${(estimate?.total_eur ?? 0).toFixed(2)} €`}
            <span className="rs-muted rs-small"> · budget {estimate?.budget_eur?.toFixed(2) ?? config?.budget_eur?.toFixed(2)} € · durata {totalSeconds.toFixed(1)}s</span>
          </div>
        </div>
        <select className="rs-input rs-model-select" value={videoModel} disabled={busy} onChange={(e) => onModelChange(e.target.value)}>
          {config?.video_models.map((model) => <option key={model.id} value={model.id}>{model.label}</option>)}
        </select>
      </div>
      {dirty ? (
        <button type="button" className="btn-secondary rs-small-btn" disabled={busy} onClick={onRecalc}>Salva modifiche e ricalcola</button>
      ) : (
        estimate && (
          <>
            <ul className="rs-estimate-lines">
              {estimate.lines.map((line, i) => (
                <li key={i}>
                  <span>{line.shot !== '-' ? `${line.shot.replace('shot_', '#')} · ` : ''}{line.label}</span>
                  <span>{line.eur.toFixed(2)} €</span>
                </li>
              ))}
            </ul>
            <div className="rs-muted rs-small">{estimate.note}{estimate.preview_mode ? ' In modalità anteprima il video AI non viene addebitato.' : ''}</div>
            {estimate.over_budget && <div className="rs-warn">Sopra il budget: accorcia o riduci le scene AI, oppure usa una clip reale.</div>}
          </>
        )
      )}
    </div>
  );
}

// ── PUBBLICA SUL SITO ───────────────────────────────────────────────────────
// Empty until the showcase site is online (same rule as the fiche panel).
const SHOWCASE_REVIEW_URL = process.env.NEXT_PUBLIC_SHOWCASE_REVIEW_URL || '';

function ShowcaseReelPanel({ reel, onSent }: { reel: ReelState; onSent: () => void }) {
  const [products, setProducts] = useState<{ product_id: string; title: string; run_id?: string }[]>([]);
  const [productId, setProductId] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const preview = !!reel.results.preview_only;

  useEffect(() => {
    fetch(`${API_URL}/showcase/products`)
      .then((res) => (res.ok ? res.json() : { items: [] }))
      .then((data) => {
        const items = Array.isArray(data.items) ? data.items : [];
        setProducts(items);
        // Reel partito da una Scheda pezzo: il pezzo è già quello.
        const own = items.find((item: { run_id?: string }) => reel.scheda_run_id && item.run_id === reel.scheda_run_id);
        if (own) setProductId(own.product_id);
      })
      .catch(() => setProducts([]));
  }, [reel.scheda_run_id]);

  const send = async () => {
    setSending(true);
    setError('');
    try {
      const res = await fetch(`${API_URL}/reel/${encodeURIComponent(reel.id)}/showcase/publish`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.error || `Errore ${res.status}`);
      onSent();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invio non riuscito.');
    } finally {
      setSending(false);
    }
  };

  const reviewUrl = SHOWCASE_REVIEW_URL.replace(/\/review\/?$/, '/reels');

  return (
    <div className="rs-copy-block">
      <div className="rs-copy-head"><span>Pubblica sul sito vetrina</span></div>
      {reel.showcase ? (
        <p>
          Inviato come bozza{reel.showcase.product_id ? ` (collegato a ${reel.showcase.product_id})` : ''}. Pubblicalo da{' '}
          {reviewUrl ? <a href={reviewUrl} target="_blank" rel="noreferrer">Reel del sito</a> : 'Reel del sito (/admin/reels)'}.
        </p>
      ) : preview ? (
        <p>Questa è solo un&apos;anteprima senza Higgsfield: sul sito si pubblicano solo i Reel veri.</p>
      ) : (
        <>
          <label className="rs-field">
            <span>Pezzo collegato (facoltativo)</span>
            <select value={productId} onChange={(e) => setProductId(e.target.value)} disabled={sending}>
              <option value="">Nessuno: Reel generale</option>
              {products.map((item) => (
                <option key={item.product_id} value={item.product_id}>{item.title}</option>
              ))}
            </select>
          </label>
          <button type="button" className="btn-mission rs-small-btn" onClick={() => void send()} disabled={sending}>
            {sending ? 'Preparo e invio...' : 'Pubblica sul sito'}
          </button>
          <small>Il sito riceve una versione leggera (720×1280, senza audio) come bozza; la pubblichi tu da /admin/reels.</small>
        </>
      )}
      {error && <p className="rs-warn">{error}</p>}
    </div>
  );
}

// ── RISULTATO ───────────────────────────────────────────────────────────────
function ResultView({ reel, onSent }: { reel: ReelState; onSent: () => void }) {
  const results = reel.results;
  const copy = results.copy || {};
  const [saving, setSaving] = useState('');
  // L'AI a volte scrive già gli hashtag nella caption: si aggiungono solo quelli che mancano.
  const hashtags = (copy.hashtags || []).filter((tag) => !(copy.caption || '').toLowerCase().includes(tag.toLowerCase())).join(' ');
  const fullCaption = [copy.caption, hashtags].filter(Boolean).join('\n\n');

  const save = async (path: string, filename: string) => {
    setSaving(filename);
    try {
      await saveFileToDevice(fileUrl(path), filename);
    } catch {
      window.open(fileUrl(path), '_blank');
    } finally {
      setSaving('');
    }
  };

  return (
    <div className="rs-result">
      {reel.scheda_run_id && (
        <Link href={`/pezzi/${encodeURIComponent(reel.scheda_run_id)}?tab=pubblica`} className="rs-to-publish">
          <span>Video pronto. Scegli dove pubblicarlo</span>
          <strong>Vai a Pubblica ›</strong>
        </Link>
      )}
      {results.preview_only && (
        <div className="rs-banner">Questa è un&apos;<strong>anteprima</strong>: le scene AI sono fotogrammi animati. Con Higgsfield collegato diventano video AI veri.</div>
      )}
      {results.qa_warnings && results.qa_warnings.length > 0 && (
        <div className="rs-error">
          <strong>Controlla prima di pubblicare:</strong> il controllo qualità ha trovato possibili differenze dal prodotto vero.
          <ul className="rs-list">
            {results.qa_warnings.map((w) => (
              <li key={w.id}>{w.id.replace('shot_', 'Inquadratura ')}: {w.score != null ? `${w.score}/10 — ` : ''}{w.issues || 'prodotto diverso'}</li>
            ))}
          </ul>
        </div>
      )}
      {results.qa_replaced && results.qa_replaced.length > 0 && (
        <div className="rs-banner">
          <strong>Prodotto protetto:</strong> in {results.qa_replaced.length === 1 ? 'una scena' : `${results.qa_replaced.length} scene`} l&apos;AI non era fedele al 100% e l&apos;app ha usato la tua foto reale.
        </div>
      )}
      {results.cover_qa && !results.cover_qa.ok && (
        <div className="rs-warn">Copertina poster da controllare: {results.cover_qa.issues || 'testo o prodotto non perfetti'}. C&apos;è anche la copertina foto.</div>
      )}
      {results.fallback_used && (
        <div className="rs-warn">Alcune inquadrature non sono riuscite con il video AI e sono state sostituite da un&apos;animazione del fotogramma. Vedi il diario.</div>
      )}
      <div className="rs-result-grid">
        <div className="rs-video-wrap">
          <video src={fileUrl(results.final_video!)} poster={results.cover ? fileUrl(results.cover) : undefined} controls playsInline loop />
          <InstagramShare
            files={[{ url: fileUrl(results.final_video!), filename: `monili-${reel.format}.mp4` }]}
            caption={fullCaption}
            kind={reel.format === 'story' ? 'Storia' : 'Reel'}
            hasAiWoman={Boolean(reel.storyboard?.shots.some((shot) => shot.use_model))}
          />
          <InstagramPublish
            reelId={reel.id}
            kind="reel"
            caption={fullCaption}
            firstComment={copy.first_comment ?? ''}
            hasAiWoman={Boolean(reel.storyboard?.shots.some((shot) => shot.use_model))}
          />
          <div className="rs-actions">
            <button type="button" className="btn-secondary rs-small-btn" onClick={() => save(results.final_video!, `monili-${reel.format}.mp4`)}>
              {saving.endsWith('.mp4') ? 'Salvo...' : 'Salva video'}
            </button>
          </div>
          {results.story_video && (
            <div className="rs-story-version">
              <div className="label-eyebrow">Versione Storia</div>
              <video src={fileUrl(results.story_video)} controls playsInline loop />
              <InstagramShare
                files={[{ url: fileUrl(results.story_video), filename: 'monili-storia.mp4' }]}
                caption={fullCaption}
                kind="Storia"
                hasAiWoman={Boolean(reel.storyboard?.shots.some((shot) => shot.use_model))}
              />
              <InstagramPublish
                reelId={reel.id}
                kind="story"
                caption=""
                hasAiWoman={Boolean(reel.storyboard?.shots.some((shot) => shot.use_model))}
              />
              <div className="rs-actions">
                <button type="button" className="btn-secondary rs-small-btn" onClick={() => save(results.story_video!, 'monili-storia.mp4')}>
                  {saving === 'monili-storia.mp4' ? 'Salvo...' : 'Salva Storia'}
                </button>
              </div>
            </div>
          )}
          <div className="rs-covers">
            {[results.cover, results.cover_plain].filter((c, i, arr): c is string => !!c && arr.indexOf(c) === i).map((cover, i) => (
              <button key={cover} type="button" className="rs-cover" onClick={() => save(cover, i === 0 ? 'copertina.jpg' : 'copertina-foto.jpg')}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={fileUrl(cover)} alt="copertina" />
                <span>{saving === (i === 0 ? 'copertina.jpg' : 'copertina-foto.jpg') ? 'Salvo...' : i === 0 && reel.poster_cover ? 'Salva copertina poster' : 'Salva copertina foto'}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="rs-copy">
          <ShowcaseReelPanel reel={reel} onSent={onSent} />
          <div className="rs-copy-block">
            <div className="rs-copy-head"><span>Caption + hashtag</span><CopyButton text={fullCaption} /></div>
            <pre>{fullCaption}</pre>
          </div>
          {copy.first_comment && (
            <div className="rs-copy-block">
              <div className="rs-copy-head"><span>Primo commento</span><CopyButton text={copy.first_comment} /></div>
              <pre>{copy.first_comment}</pre>
            </div>
          )}
          <div className="rs-copy-meta">
            {copy.best_slot && <div><strong>Quando:</strong> {copy.best_slot}</div>}
            {(copy.music_suggestion || reel.storyboard?.music_mood) && <div><strong>Audio:</strong> {copy.music_suggestion || reel.storyboard?.music_mood}</div>}
            {(copy.cover_text || reel.storyboard?.cover_text) && <div><strong>Copertina:</strong> {copy.cover_text || reel.storyboard?.cover_text}</div>}
          </div>
          {reel.storyboard?.shots.some((s) => s.on_screen_text) && (
            <div className="rs-copy-block">
              <div className="rs-copy-head"><span>Testi a schermo (aggiungili nell&apos;editor Instagram)</span></div>
              <ol className="rs-list">
                {reel.storyboard.shots.filter((s) => s.on_screen_text).map((s) => <li key={s.id}>{s.on_screen_text}</li>)}
              </ol>
            </div>
          )}
          {copy.story_stickers && copy.story_stickers.length > 0 && (
            <div className="rs-copy-block">
              <div className="rs-copy-head"><span>Sticker per le stories</span></div>
              <ul className="rs-list">{copy.story_stickers.map((s, i) => <li key={i}>{s}</li>)}</ul>
            </div>
          )}
          {copy.caption_short && (
            <div className="rs-copy-block">
              <div className="rs-copy-head"><span>Versione breve</span><CopyButton text={copy.caption_short} /></div>
              <pre>{copy.caption_short}</pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ── DONNE ───────────────────────────────────────────────────────────────────
function WomanNote() {
  return (
    <div className="rs-women rs-small">
      <strong>Chi lo indossa:</strong> la inventa l&apos;AI per questo pezzo, reale ed elegante, e resta lei in tutto il Reel.
      Se il pezzo ha già la Scheda, parti da lì (&quot;Fai il Reel di questo pezzo&quot;): così è la stessa donna della foto
      indossata. Le cose da non mostrare mai le scrivi in <a href="/skills">Skill → Mai nei contenuti</a>.
    </div>
  );
}

interface Piece {
  runId: string;
  title: string;
  worn?: string;
}

function pieceFromMission(runId: string, results: Record<string, unknown>): Piece {
  let title = 'il pezzo della scheda';
  try {
    title = JSON.parse(String(results.publish_pack_json || '{}')).product_name || title;
  } catch { /* scheda vecchia */ }
  const worn = Object.entries(results).find(([key, value]) => key.startsWith('image_site_') && String(value).endsWith('site_02_worn.jpg'));
  return { runId, title, worn: worn ? String(worn[1]) : undefined };
}

function PieceBanner({ piece, onClear }: { piece: Piece; onClear: () => void }) {
  return (
    <div className="rs-women rs-small rs-piece">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {piece.worn && <img src={fileUrl(piece.worn)} alt="la donna di questo pezzo" />}
      <div>
        <strong>Reel di: {piece.title}</strong>
        <br />
        La donna è la stessa della foto indossata della scheda: sembrerà la modella scelta per questo pezzo.
        Usiamo la foto della scheda: se vuoi, ne puoi caricare altre.
        <div className="rs-piece-action">
          <button type="button" className="btn-secondary rs-small-btn" onClick={onClear}>È un altro pezzo</button>
        </div>
      </div>
    </div>
  );
}
