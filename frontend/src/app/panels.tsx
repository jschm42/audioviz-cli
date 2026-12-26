import { useEffect, useState } from 'react';
import { api } from '../api';
import type { Project, TextStyle } from '../project';
import { Check, ColorInput, FileButton, Group, NumberInput, Problem, Select, Slider, useAction } from './fields';
import type { Change } from './useProject';

interface PanelProps {
  project: Project;
  change: Change;
}

type Kind = 'audio' | 'background' | 'font';
const ACCEPT: Record<Kind, string> = {
  audio: '.wav,.mp3,.flac,.m4a,.ogg,.aac',
  background: '.png,.jpg,.jpeg,.webp',
  font: '.ttf,.otf,.woff2',
};

/** Choose a file from this computer or from the folder named in the settings. */
export function MediaField({ id, kind, label, value, empty, onChange }: {
  id: string; kind: Kind; label: string; value: string | null; empty: string; onChange: (path: string | null) => void;
}) {
  const [shared, setShared] = useState<string[]>([]);
  const { busy, problem, run } = useAction();
  useEffect(() => {
    if (kind !== 'audio') api.get<string[]>(`/api/shared/${kind}`).then(setShared, () => undefined);
  }, [kind]);
  const upload = (file: File) => run(async () => {
    const url = `/api/projects/${id}/upload/${kind}?name=${encodeURIComponent(file.name)}`;
    onChange((await api.upload<{ path: string }>(url, file)).path);
  });
  const copy = (name: string) => run(async () => {
    onChange((await api.post<{ path: string }>(`/api/projects/${id}/shared`, { kind, name })).path);
  });
  return (
    <div className="media-field">
      <span className="label">{label}</span>
      <span className="file-name">{busy ? 'Wird übernommen …' : value ? value.replace('assets/', '') : empty}</span>
      <div className="actions">
        <FileButton label={value ? 'Andere Datei' : 'Datei wählen'} accept={ACCEPT[kind]} disabled={busy}
          onFiles={([file]) => file && upload(file)} />
        {value && <button disabled={busy} onClick={() => onChange(null)}>Entfernen</button>}
      </div>
      {shared.length > 0 && (
        <select value="" disabled={busy} aria-label={`${label} aus dem Ordner wählen`} onChange={(event) => copy(event.target.value)}>
          <option value="">Aus dem eingestellten Ordner …</option>
          {shared.map((name) => <option key={name}>{name}</option>)}
        </select>
      )}
      <Problem>{problem}</Problem>
    </div>
  );
}

const FORMATS = [
  ['1920x1080', 'Querformat 1920 × 1080'],
  ['1280x720', 'Querformat 1280 × 720'],
  ['2560x1440', 'Querformat 2560 × 1440'],
  ['3840x2160', 'Querformat 3840 × 2160 (4K)'],
  ['1080x1920', 'Hochformat 1080 × 1920'],
  ['1080x1350', 'Hochformat 1080 × 1350'],
  ['1080x1080', 'Quadrat 1080 × 1080'],
  ['', 'Eigene Größe'],
] as const;

export function MediaPanel({ id, project, change, songState }: PanelProps & { id: string; songState: string }) {
  const { background, canvas } = project;
  const size = `${canvas.width}x${canvas.height}`;
  const known = FORMATS.some(([key]) => key === size);
  const [custom, setCustom] = useState(!known);
  return (
    <div className="fields">
      <MediaField id={id} kind="audio" label="Song" value={project.audio} empty="Noch kein Song"
        onChange={(path) => change((p) => { p.audio = path; })} />
      {songState && <p className="note" role="status">{songState}</p>}
      <MediaField id={id} kind="background" label="Hintergrundbild" value={background.image} empty="Kein Bild"
        onChange={(path) => change((p) => { p.background.image = path; })} />
      {background.image && (
        <>
          <Select label="Bild einpassen" value={background.fit}
            options={[['cover', 'Fläche füllen, Rand abschneiden'], ['contain', 'Ganz zeigen, Rand einfärben']]}
            onChange={(fit) => change((p) => { p.background.fit = fit; })} />
          <Slider label="Helligkeit des Bildes" percent min={0} max={1} value={background.brightness}
            onChange={(value) => change((p) => { p.background.brightness = value; })} />
        </>
      )}
      <ColorInput label="Hintergrundfarbe" value={background.color} onChange={(value) => change((p) => { p.background.color = value; })} />
      <Select label="Format" value={custom ? '' : size} options={FORMATS}
        onChange={(value) => {
          setCustom(value === '');
          const [width, height] = value.split('x').map(Number);
          if (value) change((p) => Object.assign(p.canvas, { width, height }));
        }} />
      {custom && (
        <div className="pair">
          <NumberInput label="Breite" min={128} max={3840} step={2} value={canvas.width} onChange={(value) => change((p) => { p.canvas.width = value; })} />
          <NumberInput label="Höhe" min={128} max={3840} step={2} value={canvas.height} onChange={(value) => change((p) => { p.canvas.height = value; })} />
        </div>
      )}
      <Select label="Bilder pro Sekunde" value={canvas.fps} options={[24, 25, 30, 50, 60].map((fps) => [fps, String(fps)] as const)}
        onChange={(value) => change((p) => { p.canvas.fps = value; })} />
    </div>
  );
}

export function TextStyleFields({ id, style, onChange }: {
  id: string; style: TextStyle; onChange: (edit: (style: TextStyle) => void) => void;
}) {
  return (
    <>
      <div className="pair">
        <Slider label="Größe" unit="%" min={1} max={25} step={0.5} value={style.size} onChange={(v) => onChange((s) => { s.size = v; })} />
        <ColorInput label="Farbe" value={style.color} onChange={(v) => onChange((s) => { s.color = v; })} />
      </div>
      <div className="pair">
        <Slider label="Waagerecht" percent min={0} max={1} value={style.x} onChange={(v) => onChange((s) => { s.x = v; })} />
        <Slider label="Senkrecht" percent min={0} max={1} value={style.y} onChange={(v) => onChange((s) => { s.y = v; })} />
      </div>
      <Select label="Ausrichtung" value={style.align} options={[['left', 'Linksbündig'], ['center', 'Zentriert'], ['right', 'Rechtsbündig']]}
        onChange={(v) => onChange((s) => { s.align = v; })} />
      <MediaField id={id} kind="font" label="Schriftdatei" value={style.font} empty="Standardschrift" onChange={(path) => onChange((s) => { s.font = path; })} />
      <Check label="Fett" checked={style.bold} onChange={(v) => onChange((s) => { s.bold = v; })} />
      <Group title="Schatten">
        <Slider label="Deckkraft" percent min={0} max={1} value={style.shadow_opacity} onChange={(v) => onChange((s) => { s.shadow_opacity = v; })} />
        <ColorInput label="Farbe" value={style.shadow_color} onChange={(v) => onChange((s) => { s.shadow_color = v; })} />
        <Slider label="Weichheit" unit="%" min={0} max={200} value={style.shadow_blur} onChange={(v) => onChange((s) => { s.shadow_blur = v; })} />
        <div className="pair">
          <Slider label="Versatz waagerecht" unit="%" min={-50} max={50} value={style.shadow_x} onChange={(v) => onChange((s) => { s.shadow_x = v; })} />
          <Slider label="Versatz senkrecht" unit="%" min={-50} max={50} value={style.shadow_y} onChange={(v) => onChange((s) => { s.shadow_y = v; })} />
        </div>
      </Group>
      <Group title="Rand">
        <Slider label="Breite" unit="%" min={0} max={30} step={0.5} value={style.border_width} onChange={(v) => onChange((s) => { s.border_width = v; })} />
        <ColorInput label="Farbe" value={style.border_color} onChange={(v) => onChange((s) => { s.border_color = v; })} />
      </Group>
      <Group title="Kasten hinter dem Text">
        <Check label="Kasten zeigen" checked={style.box} onChange={(v) => onChange((s) => { s.box = v; })} />
        <ColorInput label="Farbe" value={style.box_color} onChange={(v) => onChange((s) => { s.box_color = v; })} />
        <Slider label="Deckkraft" percent min={0} max={1} value={style.box_opacity} onChange={(v) => onChange((s) => { s.box_opacity = v; })} />
        <Slider label="Innenabstand" unit="%" min={0} max={200} value={style.box_padding} onChange={(v) => onChange((s) => { s.box_padding = v; })} />
      </Group>
    </>
  );
}

export function TitlePanel({ id, project, change }: PanelProps & { id: string }) {
  const { text } = project;
  return (
    <div className="fields">
      <Check label="Text einblenden" checked={text.enabled} onChange={(v) => change((p) => { p.text.enabled = v; })} />
      <div className="field">
        <label htmlFor="title-text">Text</label>
        <textarea id="title-text" rows={2} value={text.content} maxLength={2000}
          onChange={(event) => { const { value } = event.target; change((p) => { p.text.content = value; }); }} />
        <small>{'{title}'} steht für den Projekttitel.</small>
      </div>
      <TextStyleFields id={id} style={text.style} onChange={(edit) => change((p) => edit(p.text.style))} />
    </div>
  );
}

export function VisualizerPanel({ project, change }: PanelProps) {
  const look = project.visualizer;
  const set = <K extends keyof typeof look>(key: K) => (value: (typeof look)[K]) => change((p) => { p.visualizer[key] = value; });
  const bars = look.style === 'bars' || look.style === 'mirror';
  return (
    <div className="fields">
      <Check label="Visualizer einblenden" hint="Zeigt Frequenzen oder Wellenform über dem Effekt." checked={look.enabled} onChange={set('enabled')} />
      <Select label="Darstellung" value={look.style} onChange={set('style')}
        options={[['bars', 'Balken'], ['mirror', 'Balken, gespiegelt'], ['line', 'Wellenlinie'], ['area', 'Wellenfläche']]} />
      <div className="pair">
        <ColorInput label="Farbe links" value={look.color} onChange={set('color')} />
        <ColorInput label="Farbe rechts" value={look.color_end} onChange={set('color_end')} />
      </div>
      <Slider label="Deckkraft" percent min={0} max={1} value={look.opacity} onChange={set('opacity')} />
      <Slider label="Ausschlag" min={0.1} max={5} step={0.1} value={look.gain} onChange={set('gain')} />
      {look.style !== 'area' && <Slider label={bars ? 'Balkenbreite' : 'Linienstärke'} percent min={0.05} max={1} value={look.thickness} onChange={set('thickness')} />}
      <div className="pair">
        <Slider label="Breite" percent min={0.05} max={1} value={look.width} onChange={set('width')} />
        <Slider label="Höhe" percent min={0.02} max={1} value={look.height} onChange={set('height')} />
      </div>
      <div className="pair">
        <Slider label="Mitte waagerecht" percent min={0} max={1} value={look.x} onChange={set('x')} />
        <Slider label="Mitte senkrecht" percent min={0} max={1} value={look.y} onChange={set('y')} />
      </div>
    </div>
  );
}
