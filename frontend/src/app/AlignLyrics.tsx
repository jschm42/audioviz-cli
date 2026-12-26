import { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { Group, Problem, Select, messageOf, useAction } from './fields';

interface Models {
  installed: boolean;
  message: string;
  models: { id: string; megabytes: number; stored: boolean }[];
}

interface Job {
  state: 'none' | 'waiting' | 'downloading' | 'loading' | 'listening' | 'done' | 'failed';
  progress: number;
  message: string;
  model: string;
  /** The lyrics the job was started with. */
  source: string;
  result: { text: string; lines: number; guessed: string[] } | null;
}

const POLL_MS = 700;
const DEFAULT_MODEL = 'small';
const ABOUT: Record<string, string> = {
  tiny: 'am schnellsten, überhört viel',
  base: 'schnell, überhört manches',
  small: 'empfohlen',
  medium: 'genauer, deutlich langsamer',
  'large-v3-turbo': 'sehr genau, langsam',
  'large-v3': 'am genauesten, sehr langsam',
};
const LANGUAGES = [
  ['', 'Automatisch erkennen'], ['de', 'Deutsch'], ['en', 'Englisch'], ['fr', 'Französisch'], ['es', 'Spanisch'],
  ['it', 'Italienisch'], ['pt', 'Portugiesisch'], ['nl', 'Niederländisch'], ['pl', 'Polnisch'], ['tr', 'Türkisch'],
  ['la', 'Latein'], ['ja', 'Japanisch'], ['ko', 'Koreanisch'],
] as const;

const size = (megabytes: number) =>
  megabytes < 1000 ? `${megabytes} MB` : `${(megabytes / 1000).toLocaleString('de', { maximumFractionDigits: 1 })} GB`;

/** Lets the server listen to the song and put a time in front of every line. */
export function AlignLyrics({ id, text, disabled, flush, onText, onRunning }: {
  id: string; text: string; disabled: boolean; flush: () => Promise<void>;
  onText: (text: string) => void; onRunning: (running: boolean) => void;
}) {
  const url = `/api/projects/${id}/align`;
  const [available, setAvailable] = useState<Models | null>(null);
  const [model, setModel] = useState(DEFAULT_MODEL);
  const [language, setLanguage] = useState<(typeof LANGUAGES)[number][0]>('');
  const [job, setJob] = useState<Job | null>(null);
  const [finished, setFinished] = useState<{ before: string; after: string; lines: number; guessed: string[] } | null>(null);
  const [lost, setLost] = useState('');
  const { busy, problem, run } = useAction();
  const running = !!job && !['none', 'done', 'failed'].includes(job.state);
  const newest = useRef({ text, onText });
  newest.current = { text, onText };

  const loadModels = () => api.get<Models>('/api/lyrics/models').then(setAvailable, () => undefined);
  // Also finds a job that was started before another section was opened.
  useEffect(() => {
    loadModels();
    api.get<Job>(url).then(setJob, () => undefined);
  }, [url]);
  useEffect(() => { onRunning(running); }, [running]);
  useEffect(() => () => onRunning(false), []);

  useEffect(() => {
    if (!running) return;
    let active = true;
    const timer = setTimeout(() => {
      api.get<Job>(url).then(
        (next) => { if (active) { setLost(''); setJob(next); } },
        (error) => { if (active) { setLost(messageOf(error)); setJob((old) => old && { ...old }); } }, // tries again
      );
    }, POLL_MS);
    return () => { active = false; clearTimeout(timer); };
  }, [job, running, url]);

  useEffect(() => {
    if (job?.state !== 'done' || !job.result) return;
    const { result, source } = job;
    // The song may have been edited in another tab meanwhile.
    if (newest.current.text === source) {
      newest.current.onText(result.text);
      setFinished({ before: source, after: result.text, lines: result.lines, guessed: result.guessed });
    }
    setJob(null);
    api.remove(url).catch(() => undefined);
    loadModels();
  }, [job, url]);

  const start = () => run(async () => {
    setFinished(null);
    await flush(); // the server reads song and offset from the saved project
    setJob(await api.post<Job>(url, { text, model, language: language || null }));
  });
  const cancel = () => run(async () => {
    await api.remove(url);
    setJob(null);
  });

  const chosen = available?.models.find((entry) => entry.id === model);
  if (available && !available.installed) return <Group title="Zeiten automatisch finden"><p className="note">{available.message}</p></Group>;
  if (running) {
    const step = {
      waiting: 'Wartet auf eine andere Erkennung …',
      downloading: 'Das Modell wird einmalig heruntergeladen. Das kann einige Minuten dauern …',
      loading: 'Das Modell wird geladen …',
      listening: `Hört zu … ${Math.round(job.progress * 100)} %`,
    }[job.state as 'waiting'];
    return (
      <div className="progress">
        <span role="status">{step}</span>
        <progress value={job.state === 'listening' ? job.progress : undefined} aria-label="Fortschritt der Erkennung" />
        <button disabled={busy} onClick={cancel}>Abbrechen</button>
        <Problem>{lost || problem}</Problem>
      </div>
    );
  }
  return (
    <Group title="Zeiten automatisch finden" open>
      <p className="note">Eine Spracherkennung hört den Song und setzt vor jede Zeile ihre Zeit. Sie läuft auf diesem Rechner, der Song wird nicht verschickt.</p>
      {available && (
        <Select label="Modell" value={model} onChange={setModel}
          options={available.models.map((entry) => [entry.id, `${entry.id}, ${ABOUT[entry.id]}`] as const)}
          hint={chosen && !chosen.stored ? `Wird beim ersten Mal von Hugging Face geladen, etwa ${size(chosen.megabytes)}.` : 'Liegt schon auf diesem Rechner, geht ohne Internet.'} />
      )}
      <Select label="Sprache" value={language} options={LANGUAGES} onChange={setLanguage} />
      <button className="primary" disabled={busy || disabled || !available || !text.trim()} onClick={start}>Zeiten finden</button>
      <Problem>{problem || (job?.state === 'failed' && job.message)}</Problem>
      {finished && (
        <div className="fields" role="status">
          <p>
            {finished.guessed.length
              ? `${finished.lines - finished.guessed.length} von ${finished.lines} Zeilen gehört. Diese sind nur geschätzt, prüfe sie beim Abspielen:`
              : `Alle ${finished.lines} Zeilen haben eine Zeit. Spiele den Song ab und prüfe sie.`}
          </p>
          {finished.guessed.length > 0 && <ul className="guessed">{finished.guessed.map((line, i) => <li key={i}>{line}</li>)}</ul>}
          {text === finished.after && finished.before !== finished.after && (
            <button onClick={() => { onText(finished.before); setFinished(null); }}>Vorherigen Text wiederherstellen</button>
          )}
        </div>
      )}
    </Group>
  );
}
