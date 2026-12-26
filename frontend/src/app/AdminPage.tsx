import { useEffect, useId, useState, type FormEvent } from 'react';
import { api } from '../api';
import { dollars, type AiStatus } from './AiPanel';
import { Check, NumberInput, Problem, TextInput, useAction } from './fields';

interface Setup {
  name: string;
  base_url: string;
  model: string;
  input_price: number;
  output_price: number;
  images: boolean;
}

interface Provider extends Setup {
  id: string;
  fixed: boolean;
  env_name: string;
  key_source: 'file' | 'environment' | '';
}

interface Overview {
  envPath: string;
  active: string;
  providers: Provider[];
}

interface Model {
  id: string;
  input_price?: number;
  output_price?: number;
  images?: boolean;
}

const URL = '/api/admin/providers';
const KNOWN: [string, string][] = [
  ['OpenAI', 'https://api.openai.com/v1'],
  ['Ollama auf diesem Rechner', 'http://localhost:11434/v1'],
  ['LM Studio auf diesem Rechner', 'http://localhost:1234/v1'],
];
const EMPTY: Setup = { name: '', base_url: '', model: '', input_price: 0, output_price: 0, images: true };
const ABOUT: Record<string, string> = {
  anthropic: 'Direkt bei Anthropic. Ohne Schlüssel gilt die Anmeldung mit „ant auth login“.',
  openrouter: 'Ein Schlüssel für Modelle vieler Hersteller. Abgerechnet wird, was OpenRouter meldet.',
};

const setupOf = ({ name, base_url, model, input_price, output_price, images }: Setup): Setup =>
  ({ name, base_url, model, input_price, output_price, images });

export function AdminPage() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [adding, setAdding] = useState(false);
  const { problem, run } = useAction();
  useEffect(() => run(async () => setOverview(await api.get('/api/admin'))), []);
  useEffect(() => {
    if (!overview) return;
    let current = true;
    setStatus(null);
    api.get<AiStatus>('/api/ai').then((value) => current && setStatus(value), () => undefined);
    return () => { current = false; };
  }, [overview]);

  return (
    <main className="page narrow">
      <h1>Admin</h1>
      <Problem>{problem}</Problem>
      {overview && (
        <>
          <section className="fields">
            <h2>Wer schreibt die Effekte?</h2>
            <div role="status" className={status && !status.ready ? 'problem' : undefined}>
              {!status ? 'Verbindung wird geprüft …' : status.ready
                ? `${status.provider} ist bereit, Modell ${status.model}.` : status.message}
            </div>
            {status && <p className="note">Diesen Monat {dollars(status.spent)} von {dollars(status.limit)} verbraucht. Die Grenze steht unter <a href="#/einstellungen">Einstellungen</a>.</p>}
          </section>
          <ul className="providers">
            {overview.providers.map((provider) => (
              <ProviderCard key={provider.id} provider={provider} active={provider.id === overview.active} onChange={setOverview} />
            ))}
          </ul>
          {adding ? (
            <section className="fields">
              <h2>Neuer Endpunkt</h2>
              <SetupForm start={EMPTY} button="Endpunkt anlegen" onCancel={() => setAdding(false)}
                onSave={async (setup) => {
                  setOverview(await api.post<Overview>(URL, setup));
                  setAdding(false);
                }} />
            </section>
          ) : (
            <div className="actions"><button onClick={() => setAdding(true)}>OpenAI-kompatiblen Endpunkt hinzufügen</button></div>
          )}
          <p className="note">
            Die Schlüssel stehen unverschlüsselt in {overview.envPath}. Du kannst die Datei auch selbst bearbeiten, Änderungen gelten sofort.
            Diese Seite zeigt gespeicherte Schlüssel nie an.
          </p>
        </>
      )}
    </main>
  );
}

function ProviderCard({ provider, active, onChange }: {
  provider: Provider; active: boolean; onChange: (overview: Overview) => void;
}) {
  const url = `${URL}/${provider.id}`;
  const [editing, setEditing] = useState(false);
  const [check, setCheck] = useState<{ ready: boolean; message: string } | null>(null);
  const { busy, problem, run } = useAction();
  const act = (work: () => Promise<Overview>) => run(async () => {
    setCheck(null);
    onChange(await work());
  });
  const remove = () => {
    if (confirm(`„${provider.name}“ entfernen? Der Schlüssel ${provider.env_name} wird dabei aus der .env gelöscht.`)) act(() => api.remove(url));
  };
  return (
    <li className="fields">
      <label className="check">
        <input type="radio" name="provider" checked={active} disabled={busy} onChange={() => act(() => api.put('/api/admin/active', { id: provider.id }))} />
        <strong>{provider.name}</strong>
      </label>
      <p className="note">{ABOUT[provider.id] ?? provider.base_url}</p>
      {!editing && <p>{provider.model ? `Modell: ${provider.model}` : 'Noch kein Modell gewählt.'}</p>}
      {editing && (
        <SetupForm start={setupOf(provider)} modelsUrl={`${url}/models`} onlyModel={provider.fixed} button="Speichern"
          onCancel={() => setEditing(false)}
          onSave={async (setup) => {
            onChange(await api.put<Overview>(url, setup));
            setCheck(null);
            setEditing(false);
          }} />
      )}
      <KeyFields provider={provider} busy={busy}
        onStore={(key) => act(() => api.put(`${url}/key`, { key }))}
        onForget={() => { if (confirm(`Schlüssel ${provider.env_name} aus der .env löschen?`)) act(() => api.remove(`${url}/key`)); }} />
      <div className="actions">
        {provider.id !== 'anthropic' && !editing && <button disabled={busy} onClick={() => setEditing(true)}>{provider.fixed ? 'Modell wählen' : 'Bearbeiten'}</button>}
        <button disabled={busy} onClick={() => run(async () => { setCheck(null); setCheck(await api.get(`${url}/check`)); })}>Verbindung prüfen</button>
        {!provider.fixed && <button disabled={busy} onClick={remove}>Entfernen</button>}
      </div>
      {check && (check.ready ? <p role="status">Verbindung steht.</p> : <Problem>{check.message}</Problem>)}
      <Problem>{problem}</Problem>
    </li>
  );
}

function KeyFields({ provider, busy, onStore, onForget }: {
  provider: Provider; busy: boolean; onStore: (key: string) => void; onForget: () => void;
}) {
  const [key, setKey] = useState('');
  const store = (event: FormEvent) => {
    event.preventDefault();
    onStore(key.trim());
    setKey('');
  };
  if (provider.key_source === 'file') {
    return (
      <div className="actions">
        <span>{provider.env_name} ist gespeichert.</span>
        <button disabled={busy} onClick={onForget}>Schlüssel löschen</button>
      </div>
    );
  }
  return (
    <form className="fields" onSubmit={store}>
      <div className="inline">
        <input type="password" value={key} autoComplete="off" placeholder={provider.env_name} aria-label={`Schlüssel für ${provider.name}`}
          onChange={(event) => setKey(event.target.value)} />
        <button disabled={busy || !key.trim()}>Schlüssel speichern</button>
      </div>
      {provider.key_source === 'environment' && <small>Zurzeit gilt {provider.env_name} aus der Umgebung dieses Rechners.</small>}
      {!provider.key_source && !provider.fixed && <small>Server auf dem eigenen Rechner brauchen meist keinen Schlüssel.</small>}
    </form>
  );
}

function SetupForm({ start, modelsUrl, onlyModel, button, onSave, onCancel }: {
  start: Setup; modelsUrl?: string; onlyModel?: boolean; button: string;
  onSave: (setup: Setup) => Promise<void>; onCancel: () => void;
}) {
  const [setup, setSetup] = useState(start);
  const [models, setModels] = useState<Model[]>([]);
  const [note, setNote] = useState('');
  const { busy, problem, run } = useAction();
  const list = useId();
  useEffect(() => {
    if (modelsUrl) api.get<Model[]>(modelsUrl).then(setModels, (error: Error) => setNote(error.message));
  }, [modelsUrl]);
  const set = (values: Partial<Setup>) => setSetup((old) => ({ ...old, ...values }));
  const known = models.find((model) => model.id === setup.model);
  const modelHint = known?.input_price !== undefined
    ? `${dollars(known.input_price)} je Million Token Eingabe, ${dollars(known.output_price!)} je Million Token Ausgabe. ${known.images ? 'Kann Bilder sehen.' : 'Kann keine Bilder sehen und prüft sein Ergebnis deshalb nicht.'}`
    : models.length ? `${models.length} Modelle zur Auswahl, tippe zum Suchen.` : note || undefined;
  return (
    <form className="fields" onSubmit={(event) => { event.preventDefault(); run(() => onSave(setup)); }}>
      {!onlyModel && (
        <>
          <TextInput label="Adresse" value={setup.base_url} placeholder="https://…/v1" list={`${list}-urls`}
            hint={start.base_url ? 'Bei einem Wechsel zu einem anderen Server wird der gespeicherte Schlüssel gelöscht.' : undefined}
            onChange={(base_url) => {
              const preset = KNOWN.find(([, address]) => address === base_url);
              set({ base_url, ...(preset && !setup.name ? { name: preset[0].split(' auf ')[0] } : {}) });
            }} />
          <datalist id={`${list}-urls`}>{KNOWN.map(([name, address]) => <option key={address} value={address}>{name}</option>)}</datalist>
          <TextInput label="Name" value={setup.name} onChange={(name) => set({ name })} />
        </>
      )}
      <TextInput label="Modell" value={setup.model} list={list} hint={modelHint} onChange={(model) => set({ model })} />
      <datalist id={list}>{models.map((model) => <option key={model.id} value={model.id} />)}</datalist>
      {!onlyModel && (
        <>
          <div className="pair">
            <NumberInput label="Eingabe, $ je Mio. Token" min={0} max={10000} step={0.01} value={setup.input_price} onChange={(input_price) => set({ input_price })} />
            <NumberInput label="Ausgabe, $ je Mio. Token" min={0} max={10000} step={0.01} value={setup.output_price} onChange={(output_price) => set({ output_price })} />
          </div>
          <p className="note">Aus diesen Preisen rechnet das Studio den Verbrauch. Bei 0 zählt der Anbieter als kostenlos und die Monatsgrenze greift nicht.</p>
          <Check label="Das Modell kann Bilder sehen" checked={setup.images} onChange={(images) => set({ images })}
            hint="Dann bekommt es Standbilder seines Effekts und bessert nach." />
        </>
      )}
      <div className="actions">
        <button className="primary" disabled={busy}>{button}</button>
        <button type="button" onClick={onCancel}>Abbrechen</button>
      </div>
      <Problem>{problem}</Problem>
    </form>
  );
}
