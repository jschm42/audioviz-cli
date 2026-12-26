import { useEffect, useState, type FormEvent } from 'react';
import { api } from '../api';
import { dollars, type AiStatus } from './AiPanel';
import { NumberInput, Problem, TextInput, useAction } from './fields';

interface Values {
  ffmpeg: string;
  ffprobe: string;
  cover_images_dir: string;
  ttf_fonts_dir: string;
  project_root_dir: string;
  studio_ai_limit_usd: number;
}

interface Settings {
  values: Values;
  configPath: string;
  projectsRoot: string;
  rootIsFixed: boolean;
  ffmpegFound: boolean;
  keyStored: boolean;
  keyFromEnvironment: boolean;
}

export function SettingsPage() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [values, setValues] = useState<Values | null>(null);
  const [saved, setSaved] = useState(false);
  const { busy, problem, run } = useAction();
  const take = (loaded: Settings) => {
    setSettings(loaded);
    setValues(loaded.values);
  };
  useEffect(() => run(async () => take(await api.get('/api/settings'))), []);

  if (!settings || !values) return <main className="page"><h1>Einstellungen</h1><Problem>{problem}</Problem></main>;
  const text = (key: Exclude<keyof Values, 'studio_ai_limit_usd'>) => ({
    value: values[key],
    onChange: (value: string) => { setSaved(false); setValues({ ...values, [key]: value }); },
  });
  const save = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      take(await api.put('/api/settings', values));
      setSaved(true);
    });
  };
  return (
    <main className="page narrow">
      <h1>Einstellungen</h1>
      <KeyForm settings={settings} onChange={setSettings} />
      <form className="fields" onSubmit={save}>
        <h2>Ordner und Programme</h2>
        {settings.rootIsFixed
          ? <p className="note">Die Projekte liegen in {settings.projectsRoot}. Das wurde beim Start mit --projects festgelegt.</p>
          : <TextInput label="Projektordner" {...text('project_root_dir')} hint={`Zurzeit ${settings.projectsRoot}`} />}
        <TextInput label="Ordner mit Hintergrundbildern" {...text('cover_images_dir')} hint="Seine Bilder stehen in jedem Projekt zur Auswahl." />
        <TextInput label="Ordner mit Schriften" {...text('ttf_fonts_dir')} hint="Seine Schriften stehen in jedem Projekt zur Auswahl." />
        <TextInput label="FFmpeg" {...text('ffmpeg')} placeholder="ffmpeg" hint="Leer lassen, wenn FFmpeg im Suchpfad liegt." />
        <TextInput label="FFprobe" {...text('ffprobe')} placeholder="ffprobe" />
        {!settings.ffmpegFound && <Problem>FFmpeg wurde nicht gefunden. Ohne FFmpeg gehen weder Analyse noch Export.</Problem>}
        <h2>Kostengrenze</h2>
        <NumberInput label="Höchstens pro Monat für KI, in US-Dollar" min={0} max={10000} step={0.5} value={values.studio_ai_limit_usd}
          onChange={(value) => { setSaved(false); setValues({ ...values, studio_ai_limit_usd: value }); }} />
        <div className="actions">
          <button className="primary" disabled={busy}>Einstellungen speichern</button>
          {saved && <span role="status">Gespeichert in {settings.configPath}</span>}
        </div>
        <Problem>{problem}</Problem>
      </form>
    </main>
  );
}

function KeyForm({ settings, onChange }: { settings: Settings; onChange: (settings: Settings) => void }) {
  const [key, setKey] = useState('');
  const [status, setStatus] = useState<AiStatus | null>(null);
  const { busy, problem, run } = useAction();
  const check = async () => {
    setStatus(null);
    setStatus(await api.get('/api/ai'));
  };
  useEffect(() => run(check), []);
  const store = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      onChange(await api.put('/api/settings/key', { key: key.trim() }));
      setKey('');
      await check();
    });
  };
  const forget = () => run(async () => {
    onChange(await api.remove('/api/settings/key'));
    await check();
  });
  return (
    <section className="fields">
      <h2>Zugang zur Claude API</h2>
      <p role="status" className={status && !status.ready ? 'problem' : undefined}>
        {!status ? 'Zugang wird geprüft …' : status.ready
          ? `Zugang funktioniert. Diesen Monat ${dollars(status.spent)} verbraucht.` : status.message}
      </p>
      {settings.keyStored ? (
        <div className="actions"><span>Es ist ein Schlüssel gespeichert.</span><button disabled={busy} onClick={forget}>Schlüssel löschen</button></div>
      ) : (
        <form className="inline" onSubmit={store}>
          <input type="password" value={key} autoComplete="off" placeholder="sk-ant-…" aria-label="API-Schlüssel" onChange={(event) => setKey(event.target.value)} />
          <button disabled={busy || key.trim().length < 10}>Schlüssel speichern</button>
        </form>
      )}
      <small>
        Der Schlüssel bleibt auf diesem Rechner, unverschlüsselt neben {settings.configPath}. {settings.keyFromEnvironment && !settings.keyStored && 'Zurzeit gilt der Schlüssel aus ANTHROPIC_API_KEY. '}
        Ohne Schlüssel gilt die Anmeldung mit „ant auth login“.
      </small>
      <Problem>{problem}</Problem>
    </section>
  );
}
