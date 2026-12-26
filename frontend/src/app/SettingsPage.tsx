import { useEffect, useState, type FormEvent } from 'react';
import { api } from '../api';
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
      <form className="fields" onSubmit={save}>
        <h2>Ordner und Programme</h2>
        {settings.rootIsFixed
          ? <p className="note">Die Projekte liegen in {settings.projectsRoot}. Das wurde beim Start mit --projects festgelegt.</p>
          : <TextInput label="Projektordner" {...text('project_root_dir')} hint={`Zurzeit ${settings.projectsRoot}`} />}
        <TextInput label="Ordner mit Bildern und Videos" {...text('cover_images_dir')} hint="Sie stehen in jedem Projekt als Hintergrund zur Auswahl." />
        <TextInput label="Ordner mit Schriften" {...text('ttf_fonts_dir')} hint="Seine Schriften stehen in jedem Projekt zur Auswahl." />
        <TextInput label="FFmpeg" {...text('ffmpeg')} placeholder="ffmpeg" hint="Leer lassen, wenn FFmpeg im Suchpfad liegt." />
        <TextInput label="FFprobe" {...text('ffprobe')} placeholder="ffprobe" />
        {!settings.ffmpegFound && <Problem>FFmpeg wurde nicht gefunden. Ohne FFmpeg gehen weder Analyse noch Export.</Problem>}
        <h2>Kostengrenze</h2>
        <p className="note">Schlüssel und Anbieter stehen unter <a href="#/admin">Admin</a>.</p>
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
