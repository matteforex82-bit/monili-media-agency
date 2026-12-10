'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { API_URL } from '@/lib/apiUrl';

interface Props {
  reelId: string;
  kind: 'reel' | 'story';
  caption: string;
  firstComment?: string;
  hasAiWoman: boolean;
}

interface Status {
  configured: boolean;
  connected: boolean;
  username?: string;
  error?: string;
}

interface PostInfo {
  status?: string;
  url?: string;
  error?: string;
  account?: string;
  scheduled_for?: string;
}

const POLL_MS = 6000;
const LABEL = { reel: 'Reel', story: 'Storia' } as const;
const DAYS = ['domenica', 'lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato'];

// "2026-12-12T13:00" -> "sabato 12/12 alle 13:00" (ora italiana, senza conversioni di fuso)
function readable(value: string): string {
  const [day, time = ''] = value.split('T');
  const [y, m, d] = day.split('-').map(Number);
  if (!y || !m || !d) return value;
  const weekday = DAYS[new Date(y, m - 1, d).getDay()];
  return `${weekday} ${String(d).padStart(2, '0')}/${String(m).padStart(2, '0')} alle ${time.slice(0, 5)}`;
}

// Data e ora del PC nel formato del campo data/ora del browser (AAAA-MM-GGTHH:MM).
function localInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

// Pubblica su Instagram tramite Zernio. Parte solo dopo la conferma di chi ha il PC davanti.
export default function InstagramPublish({ reelId, kind, caption, firstComment = '', hasAiWoman }: Props) {
  const [status, setStatus] = useState<Status | null>(null);
  const [record, setRecord] = useState<PostInfo>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [planning, setPlanning] = useState(false);
  const [when, setWhen] = useState('');
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const base = `${API_URL}/reel/${encodeURIComponent(reelId)}`;

  const check = useCallback(async () => {
    try {
      const res = await fetch(`${base}/instagram/${kind}/status`, { cache: 'no-store' });
      if (!res.ok) return;
      const data: PostInfo = await res.json();
      setRecord(data);
      // Un Reel programmato aspetta ore o giorni: non si interroga Zernio ogni 6 secondi, si ricontrolla alla riapertura.
      const waiting = !['published', 'failed', 'cancelled', 'partial', 'scheduled'].includes(data.status ?? '');
      if (waiting) timer.current = setTimeout(check, POLL_MS);
    } catch {
      /* si riprova al prossimo giro o alla riapertura */
    }
  }, [base, kind]);

  useEffect(() => {
    let alive = true;
    fetch(`${API_URL}/instagram/status`, { cache: 'no-store' })
      .then((res) => res.json())
      .then((data: Status) => alive && setStatus(data))
      .catch(() => alive && setStatus({ configured: false, connected: false }));
    fetch(`${base}/instagram`, { cache: 'no-store' })
      .then((res) => (res.ok ? res.json() : {}))
      .then((data: { [key: string]: PostInfo }) => {
        if (!alive || !data[kind]) return;
        setRecord(data[kind]);
        void check();
      })
      .catch(() => undefined);
    return () => {
      alive = false;
      if (timer.current) clearTimeout(timer.current);
    };
  }, [base, kind, check]);

  if (!status || !status.configured) return null;

  const connect = async () => {
    setMessage('');
    try {
      const res = await fetch(`${API_URL}/instagram/connect`, { cache: 'no-store' });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Collegamento non disponibile.');
      window.open(data.url, '_blank', 'noopener');
      setMessage('Autorizza l’accesso nella pagina di Instagram che si è aperta, poi ricarica questa pagina.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Collegamento non disponibile.');
    }
  };

  const publish = async (scheduledFor = '') => {
    const what = kind === 'reel' ? `questo Reel con la caption (${caption.length} caratteri)` : 'questa Storia (senza testo)';
    const account = status.username ? ` (@${status.username})` : '';
    const ok = window.confirm(
      scheduledFor
        ? `Programmare su Instagram${account} ${what} per ${readable(scheduledFor)}?\n\nA quell'ora va online da solo, anche se lo Studio è chiuso.`
        : `Pubblicare ora su Instagram${account} ${what}?\n\nVa online subito e il pubblico lo vede.`,
    );
    if (!ok) return;
    setBusy(true);
    setMessage('');
    try {
      const res = await fetch(`${base}/instagram`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind, caption: kind === 'reel' ? caption : '', first_comment: kind === 'reel' ? firstComment : '', ai_generated: hasAiWoman, confirm: true, scheduled_for: scheduledFor }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Pubblicazione non riuscita.');
      setRecord(data);
      setPlanning(false);
      if (!scheduledFor) void check();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Pubblicazione non riuscita.');
    } finally {
      setBusy(false);
    }
  };

  if (!status.connected) {
    return (
      <div className="ig-share">
        <button type="button" className="btn-secondary" onClick={connect}>Collega Instagram a Zernio</button>
        <p className="ig-note">Instagram non è ancora collegato: serve una volta sola, dal profilo professionale del negozio.</p>
        {message && <p className="ig-note" role="status">{message}</p>}
      </div>
    );
  }

  const done = record.status === 'published';
  const failed = record.status === 'failed' || record.status === 'partial';
  const scheduled = record.status === 'scheduled';
  const sent = Boolean(record.status) && !failed;
  const canPlan = kind === 'reel';
  const soon = new Date(Date.now() + 15 * 60 * 1000);
  const openPlanner = () => {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(13, 0, 0, 0);
    setWhen((current) => current || localInput(tomorrow));
    setPlanning(true);
    setMessage('');
  };
  return (
    <div className="ig-share">
      {!sent && !planning && (
        <div className="ig-actions">
          <button type="button" className="btn-mission ig-share-btn" onClick={() => publish()} disabled={busy}>
            {busy ? 'Pubblico...' : `Pubblica ${LABEL[kind]} ora`}
          </button>
          {canPlan && (
            <button type="button" className="btn-secondary" onClick={openPlanner} disabled={busy}>
              Programma l’uscita
            </button>
          )}
        </div>
      )}
      {!sent && planning && (
        <div className="ig-plan">
          <label className="ig-note">
            Giorno e ora di uscita (ora italiana){' '}
            <input type="datetime-local" value={when} min={localInput(soon)} step={300} onChange={(e) => setWhen(e.target.value)} />
          </label>
          <div className="ig-actions">
            <button type="button" className="btn-mission ig-share-btn" onClick={() => publish(when)} disabled={busy || !when}>
              {busy ? 'Programmo...' : 'Programma su Instagram'}
            </button>
            <button type="button" className="btn-secondary" onClick={() => setPlanning(false)} disabled={busy}>Annulla</button>
          </div>
          <p className="ig-note">Il video parte da Zernio all’ora scelta, anche con il PC spento. Puoi programmarne più di uno, uno per Reel.</p>
        </div>
      )}
      {scheduled && (
        <p className="ig-note" role="status">
          Programmato{record.scheduled_for ? ` per ${readable(record.scheduled_for)}` : ''}. Esce da solo: per spostarlo o annullarlo usa per ora la pagina di Zernio.
        </p>
      )}
      {sent && !done && !scheduled && <p className="ig-note" role="status">In pubblicazione su Instagram... può volerci un minuto.</p>}
      {done && (
        <p className="ig-note" role="status">
          Pubblicato su Instagram.{' '}
          {record.url && <a href={record.url} target="_blank" rel="noreferrer">Aprilo</a>}
        </p>
      )}
      {failed && <p className="ig-note" role="alert">Instagram non ha completato la pubblicazione{record.error ? `: ${record.error}` : '.'}</p>}
      {message && <p className="ig-note" role="alert">{message}</p>}
    </div>
  );
}
