import { useEffect, useState, type FormEvent } from 'react';
import { api } from '../api';
import type { Project } from '../project';
import { Check, Problem, Select, messageOf } from './fields';
import type { Generator, Variant } from './useGenerator';
import type { Change } from './useProject';

export interface AiStatus {
  provider: string;
  images: boolean;
  model: string;
  spent: number;
  limit: number;
  ready: boolean;
  message: string;
}

export const dollars = (value: number) => `${value.toLocaleString('de', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} $`;

interface Props {
  project: Project;
  change: Change;
  generator: Generator;
  hasSong: boolean;
}

export function AiPanel({ project, change, generator, hasSong }: Props) {
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [problem, setProblem] = useState('');
  const [wish, setWish] = useState('');
  const [mode, setMode] = useState<'new' | 'change'>('new');
  const [count, setCount] = useState(2);
  const [review, setReview] = useState(true);
  const [ownPicture, setOwnPicture] = useState(false);
  const { running, variants } = generator;
  useEffect(() => {
    api.get<AiStatus>('/api/ai').then(setStatus, (error) => setProblem(messageOf(error)));
  }, [running]);

  const effect = mode === 'change' ? project.effect : null;
  const canReview = status?.images ?? true;
  const start = (event: FormEvent) => {
    event.preventDefault();
    generator.start({ wish: wish.trim(), count: effect ? 1 : count, effect, review: canReview && review, ownPicture: canReview && review && ownPicture });
  };
  return (
    <div className="fields">
      <form className="fields" onSubmit={start}>
        {project.effect && (
          <Select label="Aufgabe" value={mode} onChange={setMode}
            options={[['new', 'Neuen Effekt erfinden'], ['change', `„${project.effect.name}“ ändern`]]} />
        )}
        <div className="field">
          <label htmlFor="wish">{effect ? 'Was soll anders werden?' : 'Wie soll es aussehen?'}</label>
          <textarea id="wish" rows={5} value={wish} maxLength={4000} onChange={(event) => setWish(event.target.value)}
            placeholder={effect ? 'Langsamer, und die Farben kälter.' : 'Nasser Asphalt bei Nacht, Lichter spiegeln sich in Pfützen, der Bass schlägt Wellen.'} />
        </div>
        {!effect && (
          <Select label="Varianten" value={count} onChange={setCount} hint="Jede Variante geht in eine andere Richtung und kostet einzeln."
            options={[[1, 'Eine'], [2, 'Zwei'], [3, 'Drei'], [4, 'Vier']]} />
        )}
        <Check label="Der KI das Ergebnis zeigen" checked={canReview && review} disabled={!canReview} onChange={setReview}
          hint={!canReview ? 'Das gewählte Modell kann keine Bilder sehen.' : 'Sie bekommt drei Standbilder und bessert nach. Das macht einen Aufruf mehr je Variante.'} />
        {canReview && review && project.background.clips.length > 0 && (
          <Check label="Dafür meinen Hintergrund verwenden" checked={ownPicture} onChange={setOwnPicture}
            hint={`Dein erstes Bild oder Video ist dann in den Standbildern, die an ${status?.provider ?? 'den Anbieter'} gehen. Sonst dient ein gezeichnetes Testbild als Hintergrund.`} />
        )}
        {running
          ? <button type="button" onClick={generator.cancel}>Abbrechen</button>
          : <button className="primary" disabled={!hasSong || !status?.ready || wish.trim().length < 3}>{effect ? 'Effekt ändern' : 'Effekt erzeugen'}</button>}
      </form>
      {!hasSong && <p className="note">Lege zuerst unter „Song und Hintergrund“ einen Song fest. Jeder Effekt wird mit ihm geprüft.</p>}
      {status && !status.ready && <Problem>{status.message} <a href="#/admin">Zugang einrichten</a></Problem>}
      {status && <p className="note">{status.model && `${status.provider}, Modell ${status.model}. `}Diesen Monat {dollars(status.spent)} von {dollars(status.limit)} verbraucht.</p>}
      <Problem>{problem || generator.problem}</Problem>
      {running && variants.length === 0 && <p className="note" role="status">Die KI überlegt sich verschiedene Richtungen …</p>}
      <ul className="variants">
        {variants.map((variant) => (
          <VariantCard key={variant.key} variant={variant} inUse={!!variant.outcome?.effect && project.effect?.id === variant.outcome.effect.id}
            onUse={() => change((p) => { p.effect = structuredClone(variant.outcome!.effect); })} />
        ))}
      </ul>
    </div>
  );
}

function VariantCard({ variant, inUse, onUse }: { variant: Variant; inUse: boolean; onUse: () => void }) {
  const { outcome, direction, cost } = variant;
  const effect = outcome?.effect;
  const price = cost > 0 && <small>{dollars(cost)}</small>;
  if (!outcome || !effect) {
    return (
      <li>
        {direction && <p>{direction}</p>}
        {variant.problem && <Problem>{variant.problem}</Problem>}
        {outcome && <Problem>{outcome.status === 'unusable' ? 'Der Shader läuft auch nach den Korrekturen nicht. Versuche es noch einmal oder beschreibe den Wunsch anders.' : outcome.first_error}</Problem>}
        {!outcome && !variant.problem && <p className="working" role="status">{variant.step}</p>}
        {price}
      </li>
    );
  }
  return (
    <li>
      <strong>{effect.name}</strong>
      <div className="stills">
        {outcome.report?.stills.map(([caption, data], i) => (
          <img key={caption} src={`data:image/jpeg;base64,${data}`} alt={['Leise Stelle', 'Laute Stelle', 'Beat'][i]} />
        ))}
      </div>
      <p>{outcome.comment}</p>
      {outcome.report?.findings.map((finding) => <Problem key={finding}>{finding}</Problem>)}
      <div className="actions">
        <button className="primary" disabled={inUse} onClick={onUse}>{inUse ? 'Im Projekt' : 'Übernehmen'}</button>
        {price}
      </div>
    </li>
  );
}
