import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { api, fileUrl } from '../api';
import { silentSong, type LyricLine } from '../project';
import { AiPanel } from './AiPanel';
import { EffectPanel } from './EffectPanel';
import { ExportPanel } from './ExportPanel';
import { Problem, messageOf } from './fields';
import { LyricsPanel } from './LyricsPanel';
import { MasteringPanel, type MasteringReport } from './MasteringPanel';
import { MediaPanel, TitlePanel, VisualizerPanel } from './panels';
import { SceneWorker, type Song } from './sceneWorker';
import { Timeline } from './Timeline';
import { useGenerator } from './useGenerator';
import { useProject } from './useProject';

const PREVIEW_LONG_EDGE = 960;
const THUMBNAIL_DELAY_MS = 3000;
const TABS = [
  ['media', 'Song und Hintergrund'],
  ['effect', 'Effekt'],
  ['ai', 'Effekt mit KI'],
  ['visualizer', 'Visualizer'],
  ['title', 'Titel'],
  ['lyrics', 'Lyrics'],
  ['mastering', 'Mastering'],
  ['export', 'Export'],
] as const;
type Tab = (typeof TABS)[number][0];

const SAVE_TEXT = { saved: 'Gespeichert', saving: 'Wird gespeichert …', failed: 'Nicht gespeichert' };

export function Editor({ id }: { id: string }) {
  const { project, change, flush, saveState, problem } = useProject(id);
  const [tab, setTab] = useState<Tab>('media');
  const { song, songState } = useSong(id, project?.audio ?? null, project?.canvas.fps ?? 30, flush);
  const { lines, synced } = useLyricLines(project?.lyrics.text ?? '', song?.info.duration ?? 0);
  const [mastered, setMastered] = useState<MasteringReport | null>(null);
  const [listenMastered, setListenMastered] = useState(false);
  const [exporting, setExporting] = useState(false);
  const generator = useGenerator(id, project, song);
  const audio = useRef<HTMLAudioElement>(null);

  const audioPath = listenMastered && mastered ? mastered.wav : project?.audio;
  const seekTo = useRef(0);
  // The project is copied on every change, so only the content tells whether the report is outdated.
  const masteringKey = JSON.stringify([project?.audio, { ...project?.mastering, enabled: null }]);
  useEffect(() => setMastered(null), [masteringKey]);
  useEffect(() => { if (!mastered) setListenMastered(false); }, [mastered]);

  if (!project) {
    return (
      <main className="page">
        <Problem>{problem}</Problem>
        <a href="#">Zu den Projekten</a>
      </main>
    );
  }

  const panels: Record<Tab, () => ReactNode> = {
    media: () => <MediaPanel {...{ id, project, change, songState }} />,
    effect: () => <EffectPanel {...{ project, change }} onCreate={() => setTab('ai')} />,
    ai: () => <AiPanel {...{ project, change, generator }} hasSong={!!song} />,
    visualizer: () => <VisualizerPanel {...{ project, change }} />,
    title: () => <TitlePanel {...{ id, project, change }} />,
    lyrics: () => <LyricsPanel {...{ id, project, change, flush, lines, synced, audio }} duration={song?.info.duration ?? 0} />,
    mastering: () => (
      <MasteringPanel {...{ id, project, change, flush, listenMastered }} report={mastered} onReport={setMastered}
        onListen={(on) => {
          seekTo.current = audio.current?.currentTime ?? 0;
          setListenMastered(on);
        }} />
    ),
    export: () => <ExportPanel {...{ id, project, change, flush, song, setExporting }} onStart={() => audio.current?.pause()} />,
  };

  return (
    <div className="editor">
      <header className="topbar">
        <a href="#" onClick={(event) => {
          if (generator.running && !confirm('Es entstehen gerade Effekte. Trotzdem verlassen?')) event.preventDefault();
          if (exporting && !confirm('Der Export läuft noch und wird abgebrochen. Trotzdem verlassen?')) event.preventDefault();
        }}>Projekte</a>
        <input className="project-title" type="text" value={project.title} maxLength={200} aria-label="Projekttitel" disabled={exporting}
          onChange={(event) => { const { value } = event.target; if (value) change((p) => { p.title = value; }); }} />
        <span className={`save-state ${saveState}`} role="status">{SAVE_TEXT[saveState]}</span>
      </header>
      <nav className="tabs" aria-label="Bereiche">
        {TABS.map(([key, label]) => (
          <button key={key} aria-current={tab === key ? 'true' : undefined} onClick={() => setTab(key)}>
            {label}
            {key === 'ai' && generator.running && <span className="lamp" title="Effekte entstehen" />}
          </button>
        ))}
      </nav>
      <section className="panel" aria-label={TABS.find(([key]) => key === tab)![1]}>
        <Problem>{problem}</Problem>
        {TABS.map(([key]) => (
          // The wish stays typed in and the export keeps running while another section is open.
          (key === tab || key === 'ai' || (key === 'export' && exporting)) && (
            // The server reads the project again at the end of an export, so it must not change meanwhile.
            <fieldset key={key} className="plain" hidden={key !== tab} disabled={exporting && key !== 'export'}>{panels[key]()}</fieldset>
          )
        ))}
      </section>
      <Stage {...{ id, project, lines, audio }} song={song} paused={exporting} />
      <Timeline {...{ audio, song, lines }} offset={project.lyrics.offset} disabled={exporting} />
      <audio ref={audio} preload="auto" src={audioPath ? fileUrl(id, audioPath) : undefined}
        onLoadedMetadata={() => { if (audio.current && seekTo.current) audio.current.currentTime = seekTo.current; seekTo.current = 0; }} />
    </div>
  );
}

function useSong(id: string, audio: string | null, fps: number, flush: () => Promise<void>) {
  const [song, setSong] = useState<Song | null>(null);
  const [songState, setSongState] = useState('');
  useEffect(() => {
    let active = true;
    setSong(null);
    if (!audio) {
      setSongState('');
      return;
    }
    setSongState('Song wird analysiert …');
    (async () => {
      await flush(); // the server reads the song from the saved project
      const info = await api.get<Song['info']>(`/api/projects/${id}/song?fps=${fps}`);
      const analysis = new Float32Array(await api.bytes(`/api/projects/${id}/analysis?fps=${fps}`));
      if (!active) return;
      setSong({ info, analysis });
      setSongState('');
    })().catch((error) => active && setSongState(messageOf(error)));
    return () => { active = false; };
  }, [id, audio, fps, flush]);
  return { song, songState };
}

function useLyricLines(text: string, duration: number) {
  const [result, setResult] = useState<{ lines: LyricLine[]; synced: boolean }>({ lines: [], synced: true });
  useEffect(() => {
    if (!text.trim() || !duration) {
      setResult({ lines: [], synced: true });
      return;
    }
    let active = true;
    const timer = setTimeout(() => {
      api.post<typeof result>('/api/lyrics/lines', { text, duration }).then((value) => active && setResult(value), () => undefined);
    }, 250);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [text, duration]);
  return result;
}

interface StageProps {
  id: string;
  project: NonNullable<ReturnType<typeof useProject>['project']>;
  lines: LyricLine[];
  song: Song | null;
  audio: React.RefObject<HTMLAudioElement | null>;
  paused: boolean;
}

function Stage({ id, project, lines, song, audio, paused }: StageProps) {
  const holder = useRef<HTMLDivElement>(null);
  const worker = useRef<SceneWorker | null>(null);
  const [problem, setProblem] = useState('');
  const { width, height, fps } = project.canvas;
  const shown = useMemo(() => song ?? silentSong(fps), [song, fps]);
  const newest = useRef({ project, lines });
  newest.current = { project, lines };

  const receive = useCallback((message: Parameters<ConstructorParameters<typeof SceneWorker>[3]>[0]) => {
    if (message.type === 'error') setProblem(message.message);
    if (message.type === 'scene') setProblem('');
    if (message.type === 'snapshot') api.upload(`/api/projects/${id}/thumbnail`, message.blob).catch(() => undefined);
  }, [id]);

  // A canvas can be handed to a worker only once, so every format gets a new one.
  useEffect(() => {
    const scale = PREVIEW_LONG_EDGE / Math.max(width, height);
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    holder.current!.replaceChildren(canvas);
    const current = new SceneWorker(id, canvas.transferControlToOffscreen(), shown, receive);
    worker.current = current;
    current.update(newest.current.project, newest.current.lines);
    return () => current.close();
  }, [id, width, height, shown, receive]);

  useEffect(() => { worker.current?.update(project, lines); }, [project, lines]);

  useEffect(() => {
    if (!song) return;
    const timer = setTimeout(() => worker.current?.snapshot(), THUMBNAIL_DELAY_MS);
    return () => clearTimeout(timer);
  }, [project, song]);

  useEffect(() => {
    let request = 0;
    let last = -1;
    const tick = () => {
      const { fps: rate, frameCount } = shown.info;
      const frame = Math.min(frameCount - 1, Math.floor((audio.current?.currentTime ?? 0) * rate + 1e-3));
      if (frame !== last && !paused) {
        last = frame;
        worker.current?.show(frame);
      }
      request = requestAnimationFrame(tick);
    };
    tick();
    return () => cancelAnimationFrame(request);
  }, [shown, audio, paused]);

  return (
    <div className="stage">
      <div className="screen" ref={holder} />
      <Problem>{problem}</Problem>
    </div>
  );
}
