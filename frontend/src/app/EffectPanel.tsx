import { useEffect, useState } from 'react';
import { AUDIO_SOURCES, type AudioSource } from '../analysis';
import { api } from '../api';
import { EFFECTS, SYNC_TEST, type Effect } from '../effects';
import type { Project } from '../project';
import { Problem, Select, Slider, TextInput, useAction } from './fields';
import type { Change } from './useProject';

/** Mirrors LibraryEntry in clipweaver/studio/library.py. */
export interface LibraryEntry {
  effect: Effect;
  prompt: string;
  comment: string;
  cost: number;
  created: number;
  thumbnail: string;
}

const SOURCES: Record<AudioSource, string> = {
  level: 'Lautstärke', bass: 'Bässe', mid: 'Mitten', treble: 'Höhen', onset: 'Anschläge', beat: 'Beat',
};
const SOURCE_OPTIONS: [AudioSource | '', string][] = [['', 'Nichts'], ...AUDIO_SOURCES.map((key): [AudioSource, string] => [key, SOURCES[key]])];

/** The picture of an effect, or its colours if there is none. */
export function EffectCover({ effect, thumbnail }: { effect: Effect; thumbnail?: string }) {
  if (thumbnail) return <img src={`data:image/jpeg;base64,${thumbnail}`} alt="" />;
  return <span className="swatches">{effect.palette.map((color, i) => <i key={i} style={{ background: color }} />)}</span>;
}

export function EffectPanel({ project, change, onCreate }: { project: Project; change: Change; onCreate: () => void }) {
  const [library, setLibrary] = useState<LibraryEntry[]>([]);
  const [savedName, setSavedName] = useState('');
  const { busy, problem, run } = useAction();
  useEffect(() => run(async () => setLibrary(await api.get('/api/effects'))), []);

  const { effect } = project;
  const edit = (work: (effect: Effect) => void) => change((p) => { if (p.effect) work(p.effect); });
  const choose = (next: Effect | null) => change((p) => { p.effect = structuredClone(next); });
  const choices: { effect: Effect; thumbnail?: string }[] = [...library, ...[...EFFECTS, SYNC_TEST].map((builtIn) => ({ effect: builtIn }))];
  const save = () => run(async () => {
    const entry = await api.post<LibraryEntry>('/api/effects', { effect });
    edit((draft) => { draft.id = entry.effect.id; });
    setLibrary(await api.get('/api/effects'));
    setSavedName(entry.effect.name);
  });

  return (
    <div className="fields">
      <div className="gallery">
        <button aria-pressed={!effect} onClick={() => choose(null)}><span className="none" />Kein Effekt</button>
        {choices.map((choice) => (
          <button key={choice.effect.id} aria-pressed={effect?.id === choice.effect.id} onClick={() => choose(choice.effect)}>
            <EffectCover {...choice} />{choice.effect.name}
          </button>
        ))}
      </div>
      <button onClick={onCreate}>Neuen Effekt mit KI erzeugen</button>
      <Problem>{problem}</Problem>
      {effect && (
        <>
          <Slider label="Deckkraft des Effekts" percent min={0} max={1} value={project.effect_opacity}
            onChange={(value) => change((p) => { p.effect_opacity = value; })} />
          <Select label="Mischung mit dem Bild" value={effect.blend} options={[['normal', 'Überdecken'], ['screen', 'Aufhellen']]}
            onChange={(blend) => edit((e) => { e.blend = blend; })} />
          <div className="field">
            <span className="label">Farben</span>
            <div className="palette">
              {effect.palette.map((color, i) => (
                <input key={i} type="color" value={color} aria-label={`Farbe ${i + 1}`}
                  onChange={(event) => { const { value } = event.target; edit((e) => { e.palette[i] = value; }); }} />
              ))}
            </div>
          </div>
          {Object.entries(effect.params).map(([key, param]) => (
            <fieldset className="param" key={key}>
              <legend>{param.label}</legend>
              <Slider label="Wert" min={param.min} max={param.max} value={param.value}
                onChange={(value) => edit((e) => { e.params[key].value = value; })} />
              <div className="pair">
                <Select label="Folgt der Musik" value={param.mod?.source ?? ''} options={SOURCE_OPTIONS}
                  onChange={(source) => edit((e) => {
                    if (source) e.params[key].mod = { source, amount: param.mod?.amount ?? (param.max - param.min) / 2 };
                    else delete e.params[key].mod;
                  })} />
                {param.mod && (
                  <Slider label="Stärke" min={param.min - param.max} max={param.max - param.min} value={param.mod.amount}
                    onChange={(amount) => edit((e) => { e.params[key].mod!.amount = amount; })} />
                )}
              </div>
            </fieldset>
          ))}
          <TextInput label="Name des Effekts" value={effect.name}
            hint="Mit diesem Namen lassen sich deine Einstellungen als eigener Effekt für andere Projekte sichern."
            onChange={(name) => { setSavedName(''); edit((e) => { e.name = name; }); }} />
          <button disabled={busy || !effect.name.trim()} onClick={save}>Als eigenen Effekt sichern</button>
          {savedName && <p className="note" role="status">„{savedName}“ steht jetzt unter Effekte.</p>}
        </>
      )}
    </div>
  );
}
