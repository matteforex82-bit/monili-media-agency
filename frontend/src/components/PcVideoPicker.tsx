'use client';

import { useState } from 'react';
import { API_URL } from '@/lib/apiUrl';

interface PcVideo {
  name: string;
  mb: number;
  modified: string;
}

interface Props {
  // I nomi scelti nella cartella del PC (nessuna copia: lo Studio legge il file dov'è).
  onPick: (names: string[]) => void;
  max?: number;
  label?: string;
}

// I video 4K da 200 MB non si caricano né si copiano: si scaricano una volta nella cartella del PC e qui si sceglie il file.
export default function PcVideoPicker({ onPick, max = 3, label = 'Dal PC' }: Props) {
  const [open, setOpen] = useState(false);
  const [files, setFiles] = useState<PcVideo[] | null>(null);
  const [folder, setFolder] = useState('');
  const [chosen, setChosen] = useState<string[]>([]);
  const [error, setError] = useState('');

  async function show() {
    setOpen(true);
    setError('');
    try {
      const res = await fetch(`${API_URL}/video-pc`, { cache: 'no-store' });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.error || `HTTP ${res.status}`);
      setFiles(data.files);
      setFolder(data.folder);
    } catch (err) {
      setError(`Non riesco a leggere la cartella dei video: ${err instanceof Error ? err.message : err}`);
    }
  }

  function toggle(name: string) {
    setChosen((current) => (current.includes(name) ? current.filter((n) => n !== name) : [...current, name].slice(0, max)));
  }

  if (!open) {
    return (
      <button type="button" className="btn-secondary quick-roll" onClick={show}>
        {label}
      </button>
    );
  }
  return (
    <div className="pc-videos">
      <p className="step-hint">
        Video nella cartella del PC <small>{folder}</small>. Lo Studio li legge lì, senza copiarli né ridurli.
      </p>
      {error && (
        <div className="notice error" role="alert">
          {error}
        </div>
      )}
      {files && files.length === 0 && <p className="step-hint">La cartella è vuota: scarica lì i video e riapri questo elenco.</p>}
      <ul className="quick-videos">
        {(files ?? []).map((file) => (
          <li key={file.name}>
            <label>
              <input type="checkbox" checked={chosen.includes(file.name)} onChange={() => toggle(file.name)} /> 🎬 {file.name}{' '}
              <small>
                {file.mb} MB · {file.modified.replace('T', ' ')}
              </small>
            </label>
          </li>
        ))}
      </ul>
      <div className="quick-buttons">
        <button
          type="button"
          className="btn-mission"
          disabled={chosen.length === 0}
          onClick={() => {
            onPick(chosen);
            setChosen([]);
            setOpen(false);
          }}
        >
          Allega {chosen.length > 0 ? `(${chosen.length})` : ''}
        </button>
        <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>
          Annulla
        </button>
      </div>
    </div>
  );
}
