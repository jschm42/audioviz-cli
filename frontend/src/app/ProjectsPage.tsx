import { useEffect, useState, type FormEvent } from 'react';
import { api, fileUrl } from '../api';
import { Problem, useAction } from './fields';

interface Entry {
  id: string;
  title: string;
  updated: number;
  thumbnail: boolean;
  error: string | null;
}

const open = (id: string) => { location.hash = `/projekt/${id}`; };
const date = (seconds: number) =>
  new Date(seconds * 1000).toLocaleString('de', { dateStyle: 'medium', timeStyle: 'short' });

export function ProjectsPage() {
  const [projects, setProjects] = useState<Entry[] | null>(null);
  const [title, setTitle] = useState('');
  const { busy, problem, run } = useAction();
  const load = async () => setProjects(await api.get<Entry[]>('/api/projects'));
  useEffect(() => run(load), []);

  const create = (event: FormEvent) => {
    event.preventDefault();
    run(async () => open((await api.post<{ id: string }>('/api/projects', { title: title.trim() })).id));
  };
  const remove = (entry: Entry) => {
    if (!confirm(`„${entry.title}“ löschen? Der Ordner wird in den Unterordner .trash verschoben.`)) return;
    run(async () => {
      await api.remove(`/api/projects/${entry.id}`);
      await load();
    });
  };
  const duplicate = (entry: Entry) => run(async () => {
    await api.post(`/api/projects/${entry.id}/duplicate`);
    await load();
  });

  return (
    <main className="page">
      <div className="page-head">
        <h1>Projekte</h1>
        <form className="inline" onSubmit={create}>
          <input type="text" value={title} maxLength={200} placeholder="Titel des Songs" aria-label="Titel des Songs"
            onChange={(event) => setTitle(event.target.value)} />
          <button className="primary" disabled={busy || !title.trim()}>Projekt anlegen</button>
        </form>
      </div>
      <Problem>{problem}</Problem>
      {projects?.length === 0 && (
        <p className="empty">Noch kein Projekt. Gib oben den Titel deines Songs ein, um das erste anzulegen.</p>
      )}
      <ul className="projects">
        {projects?.map((entry) => (
          <li key={entry.id}>
            <a href={`#/projekt/${entry.id}`} className="cover">
              {entry.thumbnail
                ? <img src={`${fileUrl(entry.id, 'cache/thumbnail.jpg')}?v=${entry.updated}`} alt="" />
                : <span>Noch kein Bild</span>}
            </a>
            <a href={`#/projekt/${entry.id}`} className="title">{entry.title}</a>
            <small>{date(entry.updated)}</small>
            {entry.error && <Problem>{entry.error}</Problem>}
            <div className="actions">
              <button disabled={busy || !!entry.error} onClick={() => duplicate(entry)}>Duplizieren</button>
              <button disabled={busy} onClick={() => remove(entry)}>Löschen</button>
            </div>
          </li>
        ))}
      </ul>
      <ImportConfig />
    </main>
  );
}

function ImportConfig() {
  const [configs, setConfigs] = useState<string[]>([]);
  const [path, setPath] = useState('');
  const [result, setResult] = useState<{ id: string; warnings: string[] } | null>(null);
  const { busy, problem, run } = useAction();
  useEffect(() => run(async () => setConfigs(await api.get('/api/configs'))), []);

  const start = (event: FormEvent) => {
    event.preventDefault();
    run(async () => {
      const imported = await api.post<{ id: string; warnings: string[] }>('/api/projects/import', { path });
      if (imported.warnings.length) setResult(imported);
      else open(imported.id);
    });
  };
  return (
    <section className="import">
      <h2>JSON-Konfiguration übernehmen</h2>
      <p>Macht aus einer Konfiguration der Kommandozeile ein Studio-Projekt. Die alte Datei bleibt unverändert.</p>
      <form className="inline" onSubmit={start}>
        <input type="text" list="configs" value={path} placeholder="Pfad zur JSON-Datei" aria-label="Pfad zur JSON-Datei"
          onChange={(event) => setPath(event.target.value)} />
        <datalist id="configs">{configs.map((entry) => <option key={entry} value={entry} />)}</datalist>
        <button disabled={busy || !path.trim()}>Übernehmen</button>
      </form>
      {configs.length > 0 && <small>{configs.length} gefunden im Projektordner, siehe Vorschläge im Eingabefeld.</small>}
      <Problem>{problem}</Problem>
      {result && (
        <div className="notice">
          <p>Übernommen, bis auf:</p>
          <ul>{result.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>
          <button className="primary" onClick={() => open(result.id)}>Projekt öffnen</button>
        </div>
      )}
    </section>
  );
}
