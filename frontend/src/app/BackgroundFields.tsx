import { useEffect, useState } from 'react';
import { api, fileUrl } from '../api';
import { isVideo, type Clip } from '../project';
import { ACCEPT, type PanelProps } from './panels';
import { Check, ColorInput, FileButton, NumberInput, Problem, Select, Slider, useAction } from './fields';

const NEW_PICTURE_SECONDS = 8;
const NEW_EXCERPT_SECONDS = 10;
const SECONDS = { min: 0.2, max: 3600, step: 0.1 };

export function BackgroundFields({ id, project, change }: PanelProps & { id: string }) {
  const { background } = project;
  const { clips } = background;
  const [shared, setShared] = useState<string[]>([]);
  const { busy, problem, run } = useAction();
  useEffect(() => { api.get<string[]>('/api/shared/background').then(setShared, () => undefined); }, []);

  const add = (path: string) => change((p) => {
    p.background.clips.push({ src: path, duration: isVideo(path) ? null : NEW_PICTURE_SECONDS });
  });
  // One after the other, so that they end up in the order they were chosen in.
  const upload = (files: File[]) => run(async () => {
    for (const file of files) {
      const url = `/api/projects/${id}/upload/background?name=${encodeURIComponent(file.name)}`;
      add((await api.upload<{ path: string }>(url, file)).path);
    }
  });
  const copy = (name: string) => run(async () => {
    add((await api.post<{ path: string }>(`/api/projects/${id}/shared`, { kind: 'background', name })).path);
  });
  const pictures = clips.filter((clip) => !isVideo(clip.src));
  return (
    <section className="fields" aria-label="Hintergrund">
      <div className="media-field">
        <span className="label">Hintergrund</span>
        <span className="file-name">
          {busy ? 'Wird übernommen …' : !clips.length ? 'Noch keine Bilder oder Videos'
            : clips.length > 1 ? 'Läuft der Reihe nach und beginnt von vorn, bis der Song endet.' : ''}
        </span>
        <div className="actions">
          <FileButton label="Bilder oder Videos hinzufügen" accept={ACCEPT.background} multiple disabled={busy} onFiles={upload} />
        </div>
        {shared.length > 0 && (
          <select value="" disabled={busy} aria-label="Hintergrund aus dem Ordner hinzufügen" onChange={(event) => copy(event.target.value)}>
            <option value="">Aus dem eingestellten Ordner …</option>
            {shared.map((name) => <option key={name}>{name}</option>)}
          </select>
        )}
        <Problem>{problem}</Problem>
      </div>
      {clips.length > 0 && (
        <ol className="clips">
          {clips.map((clip, i) => (
            <ClipRow key={`${i} ${clip.src}`} url={fileUrl(id, clip.src)} clip={clip} first={i === 0} last={i === clips.length - 1}
              onEdit={(duration) => change((p) => { p.background.clips[i].duration = duration; })}
              onMove={(by) => change((p) => { p.background.clips.splice(i + by, 0, ...p.background.clips.splice(i, 1)); })}
              onRemove={() => change((p) => { p.background.clips.splice(i, 1); })} />
          ))}
        </ol>
      )}
      {pictures.length > 1 && (
        <NumberInput label="Alle Bilder so viele Sekunden zeigen" {...SECONDS} value={pictures[0].duration ?? NEW_PICTURE_SECONDS}
          onChange={(value) => change((p) => {
            for (const clip of p.background.clips) if (!isVideo(clip.src)) clip.duration = value;
          })} />
      )}
      {(clips.length > 1 || clips.length > pictures.length) && (
        <Slider label="Überblendung" unit="s" min={0} max={5} step={0.1} value={background.transition}
          hint="0 schneidet hart. Eine Überblendung dauert höchstens halb so lang wie der kürzeste Teil."
          onChange={(value) => change((p) => { p.background.transition = value; })} />
      )}
      {clips.length > 0 && (
        <>
          <Select label="Einpassen" value={background.fit}
            options={[['cover', 'Fläche füllen, Rand abschneiden'], ['contain', 'Ganz zeigen, Rand einfärben']]}
            onChange={(fit) => change((p) => { p.background.fit = fit; })} />
          <Slider label="Helligkeit" percent min={0} max={1} value={background.brightness}
            onChange={(value) => change((p) => { p.background.brightness = value; })} />
        </>
      )}
      <ColorInput label="Hintergrundfarbe" value={background.color} onChange={(value) => change((p) => { p.background.color = value; })} />
    </section>
  );
}

function ClipRow({ url, clip, first, last, onEdit, onMove, onRemove }: {
  url: string; clip: Clip; first: boolean; last: boolean;
  onEdit: (duration: number | null) => void; onMove: (by: -1 | 1) => void; onRemove: () => void;
}) {
  const name = clip.src.replace('assets/', '');
  const video = isVideo(clip.src);
  return (
    <li>
      {video ? <video src={url} muted preload="metadata" /> : <img src={url} alt="" loading="lazy" />}
      <div>
        <span className="file-name">{name}</span>
        {video && (
          <Check label="In voller Länge" checked={clip.duration === null} onChange={(whole) => onEdit(whole ? null : NEW_EXCERPT_SECONDS)} />
        )}
        {(video ? clip.duration !== null : !(first && last)) && (
          <NumberInput label="Sekunden" {...SECONDS} value={clip.duration ?? NEW_PICTURE_SECONDS} onChange={onEdit} />
        )}
        <div className="actions">
          <button disabled={first} aria-label={`${name} nach oben`} title="Nach oben" onClick={() => onMove(-1)}>↑</button>
          <button disabled={last} aria-label={`${name} nach unten`} title="Nach unten" onClick={() => onMove(1)}>↓</button>
          <button aria-label={`${name} entfernen`} onClick={onRemove}>Entfernen</button>
        </div>
      </div>
    </li>
  );
}
