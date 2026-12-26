import { useState, type RefObject } from 'react';
import { api } from '../api';
import type { LyricLine, Project } from '../project';
import { AlignLyrics } from './AlignLyrics';
import { Check, FileButton, Group, Problem, Slider, useAction } from './fields';
import { TextStyleFields } from './panels';
import type { Change } from './useProject';

const STAMP = /^(?:\s*\[\d+:\d{2}(?:\.\d{1,3})?\]\s*)+/;
const HEADING = /^\s*\[[^\]]*\]\s*$/;

function stamp(seconds: number): string {
  const hundredths = Math.round(Math.max(0, seconds) * 100);
  const two = (value: number) => String(value).padStart(2, '0');
  return `[${two(Math.floor(hundredths / 6000))}:${two(Math.floor(hundredths / 100) % 60)}.${two(hundredths % 100)}]`;
}

interface Props {
  id: string;
  project: Project;
  change: Change;
  flush: () => Promise<void>;
  lines: LyricLine[];
  synced: boolean;
  duration: number;
  audio: RefObject<HTMLAudioElement | null>;
}

export function LyricsPanel({ id, project, change, flush, lines, synced, duration, audio }: Props) {
  const { lyrics } = project;
  const [tapping, setTapping] = useState(false);
  const [aligning, setAligning] = useState(false);
  const { busy, problem, run } = useAction();
  const setText = (text: string) => change((p) => { p.lyrics.text = text; });

  const rows = lyrics.text.split('\n');
  const next = rows.findIndex((row) => row.trim() && !STAMP.test(row) && !HEADING.test(row));
  const last = rows.findLastIndex((row) => STAMP.test(row));
  const setRow = (index: number, row: string) => setText(rows.with(index, row).join('\n'));
  const importFile = (file: File) => run(async () => {
    const { text } = await api.post<{ text: string }>('/api/lyrics/import', { name: file.name, content: await file.text() });
    setText(text);
  });
  const begin = () => {
    setText(rows.map((row) => row.replace(STAMP, '')).join('\n'));
    setTapping(true);
    if (audio.current) audio.current.currentTime = 0;
    audio.current?.play().catch(() => undefined);
  };

  return (
    <div className="fields">
      <Check label="Lyrics einblenden" checked={lyrics.enabled} onChange={(v) => change((p) => { p.lyrics.enabled = v; })} />
      <div className="field">
        <label htmlFor="lyrics">Text</label>
        <textarea id="lyrics" rows={10} value={lyrics.text} readOnly={tapping || aligning} maxLength={100_000} onChange={(event) => setText(event.target.value)}
          placeholder={'Eine Zeile je Einblendung, mit oder ohne Zeit:\n[00:12.50] Erste Zeile'} />
      </div>
      <FileButton label="Datei laden" accept=".lrc,.txt,.srt,.ass,.json" disabled={busy || tapping || aligning} onFiles={([file]) => file && importFile(file)} />
      <Problem>{problem}</Problem>
      {lines.length > 0 && !tapping && (
        <p className="note">
          {synced ? `${lines.length} Zeilen mit eigenen Zeiten.` : `${lines.length} Zeilen, die Zeiten sind nur geschätzt.`}
        </p>
      )}
      {tapping ? (
        <div className="tapping">
          <p>Drücke bei jedem Zeilenanfang auf den Knopf oder die Leertaste.</p>
          <p className="next-line">{next >= 0 ? rows[next].trim() : 'Alle Zeilen haben eine Zeit.'}</p>
          <div className="actions">
            <button className="primary" autoFocus disabled={next < 0}
              onClick={() => setRow(next, `${stamp((audio.current?.currentTime ?? 0) - lyrics.offset)} ${rows[next].trim()}`)}>
              Zeile beginnt jetzt
            </button>
            <button disabled={last < 0} onClick={() => {
              const start = lines.at(-1)?.start ?? 0;
              setRow(last, rows[last].replace(STAMP, ''));
              if (audio.current) audio.current.currentTime = Math.max(0, start + lyrics.offset - 3);
            }}>Letzte zurücknehmen</button>
            <button onClick={() => { setTapping(false); audio.current?.pause(); }}>Fertig</button>
          </div>
        </div>
      ) : (
        <div className="actions">
          <button disabled={!duration || !lines.length || aligning} onClick={begin}>Zeiten beim Hören setzen</button>
          {!synced && lines.length > 0 && !aligning && (
            <button onClick={() => setText(lines.map((line) => `${stamp(line.start)} ${line.text}`).join('\n'))}>Geschätzte Zeiten in den Text schreiben</button>
          )}
        </div>
      )}
      {!tapping && <AlignLyrics {...{ id, flush }} text={lyrics.text} disabled={!duration} onText={setText} onRunning={setAligning} />}
      <Slider label="Alle Zeiten verschieben" unit="s" min={-5} max={5} step={0.05} value={lyrics.offset}
        hint="Negative Werte zeigen den Text früher." onChange={(v) => change((p) => { p.lyrics.offset = v; })} />
      <Slider label="Ein- und Ausblenden" unit="s" min={0} max={3} step={0.05} value={lyrics.fade} onChange={(v) => change((p) => { p.lyrics.fade = v; })} />
      <Group title="Aussehen" open>
        <TextStyleFields id={id} style={lyrics.style} onChange={(edit) => change((p) => edit(p.lyrics.style))} />
      </Group>
    </div>
  );
}
