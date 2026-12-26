import type { SongInfo } from './analysis';
import { api } from './api';
import { developEffect, probe, testCover, type Outcome } from './develop';

const FPS = 30;
const PARALLEL = 4;

/** Matches the Record class in shader_test.py. */
interface TestRecord extends Omit<Outcome, 'effect' | 'report'> {
  id: string;
  findings: string[];
  metrics: Record<string, number>;
  gpu: string;
}

interface Style {
  id: string;
  prompt: string;
  done: TestRecord | null;
}

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const startButton = byId<HTMLButtonElement>('start');
const status = byId<HTMLParagraphElement>('status');
let styles: Style[] = [];
let info: SongInfo;
let analysis: Float32Array;
let cover: ImageBitmap;

async function testStyle(style: Style): Promise<void> {
  const base = `/api/shader-test/${style.id}`;
  const outcome = await developEffect({
    write: () => api.post(`${base}/write`),
    repair: (error) => api.post(`${base}/repair`, { error }),
    review: (stills, findings) => api.post(`${base}/review`, { stills, findings }),
    probe: (effect) => probe({ effect, info, analysis, cover }),
    onStep: (step) => show(style, step),
  });
  const { effect, report, ...rest } = outcome;
  const record: TestRecord = {
    ...rest,
    id: style.id,
    findings: report?.findings ?? [],
    metrics: report?.metrics ?? {},
    gpu: report?.gpu ?? '',
  };
  const { spent } = await api.post<{ spent: number }>(`${base}/result`, { record, effect, stills: report?.stills ?? [] });
  style.done = record;
  show(style);
  showProgress(spent);
}

function show(style: Style, step = ''): void {
  const card = byId(style.id);
  const add = (tag: string, text: string, className = '') => {
    const element = document.createElement(tag);
    element.textContent = text;
    element.className = className;
    card.append(element);
    return element;
  };
  card.replaceChildren();
  add('h2', style.prompt);
  const record = style.done;
  if (!record) {
    add('p', step || 'Wartet', 'note');
    return;
  }
  if (record.status !== 'works') {
    add('p', record.status === 'unusable' ? 'Läuft auch nach den Korrekturen nicht' : 'Keine Antwort', 'text-alarm');
    add('p', record.first_error, 'note');
    return;
  }
  const row = add('div', '', 'my-1.5 grid grid-cols-3 gap-1');
  for (const [index, label] of ['Leise Stelle', 'Laute Stelle', 'Beat'].entries()) {
    const image = document.createElement('img');
    image.src = `/api/shader-test/${style.id}/still/${index + 1}`;
    image.alt = label;
    row.append(image);
  }
  const start = record.first_try ? 'Lief auf Anhieb' : `Lief nach Korrektur ${record.repairs}`;
  const changed = record.review === 'changed' ? ', nach Sichtprüfung verbessert' : '';
  add('p', `${start}${changed}, ${record.metrics.ms.toFixed(1)} ms je Bild`);
  for (const finding of record.findings) add('p', finding, 'text-alarm');
  add('p', record.comment, 'note');
}

function showProgress(spent: number): void {
  const done = styles.filter((style) => style.done).length;
  status.textContent = `${done} von ${styles.length} fertig, ${spent.toFixed(2)} $ ausgegeben`;
}

async function runAll(): Promise<void> {
  startButton.disabled = true;
  status.classList.remove('text-alarm');
  const waiting = styles.filter((style) => !style.done);
  let failure = '';
  const next = async () => {
    for (let style = waiting.shift(); style && !failure; style = waiting.shift()) {
      try {
        await testStyle(style);
      } catch (error) {
        failure = error instanceof Error ? error.message : String(error);
        show(style, 'Abgebrochen, wird beim nächsten Start wiederholt');
      }
    }
  };
  await Promise.all(Array.from({ length: PARALLEL }, next));
  if (failure) {
    status.textContent = `Angehalten: ${failure}`;
    status.classList.add('text-alarm');
    startButton.textContent = 'Fortsetzen';
    startButton.disabled = false;
  }
}

async function load(): Promise<void> {
  const test = await api.get<{ styles: Style[]; spent: number; maxCost: number }>('/api/shader-test');
  styles = test.styles;
  byId('styles').append(
    ...styles.map((style) => Object.assign(document.createElement('article'), { id: style.id, className: 'grid content-start gap-1 wrap-anywhere' })),
  );
  for (const style of styles) show(style);
  info = await api.get<SongInfo>(`/api/song?fps=${FPS}`);
  analysis = new Float32Array(await api.bytes(`/api/song/analysis?fps=${FPS}`));
  cover = await testCover();
  showProgress(test.spent);
  status.textContent += `, Grenze ${test.maxCost.toFixed(2)} $`;
  startButton.disabled = styles.every((style) => style.done);
}

startButton.onclick = runAll;
load().catch((error: Error) => {
  status.textContent = error.message;
  status.classList.add('text-alarm');
});
