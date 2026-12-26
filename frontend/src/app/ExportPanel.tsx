import { useEffect, useRef, useState } from 'react';
import { api, fileUrl } from '../api';
import type { LyricLine, Project } from '../project';
import { NumberInput, Problem, Select, TextInput, useAction } from './fields';
import { exportProject, type Song } from './sceneWorker';
import type { Change } from './useProject';

interface VideoFile {
  name: string;
  path: string;
  bytes: number;
  created: number;
}

interface Props {
  id: string;
  project: Project;
  change: Change;
  flush: () => Promise<void>;
  song: Song | null;
  setExporting: (on: boolean) => void;
  onStart: () => void;
}

const megabytes = (bytes: number) => `${(bytes / 1e6).toLocaleString('de', { maximumFractionDigits: 1 })} MB`;

export function ExportPanel({ id, project, change, flush, song, setExporting, onStart }: Props) {
  const [files, setFiles] = useState<VideoFile[]>([]);
  const [frame, setFrame] = useState<number | null>(null);
  const [remaining, setRemaining] = useState('');
  const [playing, setPlaying] = useState('');
  const cancel = useRef<() => void>(undefined);
  const { busy, problem, run } = useAction();
  const load = async () => setFiles(await api.get(`/api/projects/${id}/exports`));
  useEffect(() => run(load), [id]);
  useEffect(() => () => cancel.current?.(), []);

  const start = () => run(async () => {
    if (!song) return;
    onStart();
    setPlaying('');
    setExporting(true);
    setFrame(0);
    setRemaining('');
    try {
      await flush();
      const { duration, frameCount } = song.info;
      const { text } = project.lyrics;
      const lines = text.trim() ? (await api.post<{ lines: LyricLine[] }>('/api/lyrics/lines', { text, duration })).lines : [];
      const started = performance.now();
      await exportProject(id, project, lines, song, (done) => {
        setFrame(done);
        const seconds = ((performance.now() - started) / 1000 / Math.max(done, 1)) * (frameCount - done);
        if (done >= frameCount) setRemaining('Ton wird hinzugefügt …');
        else if (done > 60) setRemaining(seconds > 90 ? `noch etwa ${Math.round(seconds / 60)} Minuten` : `noch etwa ${Math.ceil(seconds)} Sekunden`);
      }, (stop) => { cancel.current = stop; });
      await load();
    } finally {
      cancel.current = undefined;
      setFrame(null);
      setExporting(false);
    }
  });
  const remove = (file: VideoFile) => {
    if (!confirm(`${file.name} endgültig löschen?`)) return;
    setPlaying('');
    run(async () => {
      await api.remove(`/api/projects/${id}/exports/${encodeURIComponent(file.name)}`);
      await load();
    });
  };
  const { width, height, fps } = project.canvas;
  return (
    <div className="fields">
      <fieldset className="fields plain" disabled={frame !== null}>
        <TextInput label="Dateiname" value={project.export.filename} placeholder={project.title} hint="Leer lassen, um den Projekttitel zu verwenden."
          onChange={(v) => change((p) => { p.export.filename = v.slice(0, 120); })} />
        <NumberInput label="Bildqualität in Mbit/s" min={0.5} max={100} step={0.5} value={project.export.video_mbit}
          hint="10 reicht für Full HD. Für 4K sind 35 bis 45 üblich." onChange={(v) => change((p) => { p.export.video_mbit = v; })} />
        <Select label="Tonqualität" value={project.export.audio_kbps} options={[128, 192, 256, 320].map((rate) => [rate, `${rate} kbit/s`] as const)}
          onChange={(v) => change((p) => { p.export.audio_kbps = v; })} />
      </fieldset>
      <p className="note">MP4 mit H.264, {width} × {height}, {fps} Bilder pro Sekunde, Ton {project.mastering.enabled ? 'gemastert' : 'wie im Original'}.</p>
      {frame === null
        ? <button className="primary" disabled={busy || !song} onClick={start}>Video exportieren</button>
        : (
          <div className="progress" role="status">
            <progress max={song?.info.frameCount} value={frame} aria-label="Fortschritt des Exports" />
            <span>{Math.floor((frame / (song?.info.frameCount ?? 1)) * 100)} % {remaining}</span>
            <button onClick={() => cancel.current?.()}>Abbrechen</button>
            <small>Lass diesen Tab im Vordergrund, sonst bremst ihn der Browser aus.</small>
          </div>
        )}
      {!project.audio && <p className="note">Dafür braucht das Projekt einen Song.</p>}
      <Problem>{problem}</Problem>
      <ul className="exports">
        {files.map((file) => (
          <li key={file.name}>
            <strong>{file.name}</strong>
            <small title={file.path}>{megabytes(file.bytes)}, {file.path}</small>
            {playing === file.name && <video src={fileUrl(id, `exports/${file.name}`)} controls autoPlay />}
            <div className="actions">
              <button onClick={() => { onStart(); setPlaying(playing === file.name ? '' : file.name); }}>{playing === file.name ? 'Schließen' : 'Ansehen'}</button>
              <a className="button" href={fileUrl(id, `exports/${file.name}`)} download>Herunterladen</a>
              <button disabled={busy} onClick={() => remove(file)}>Löschen</button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
