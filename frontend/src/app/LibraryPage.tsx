import { useEffect, useState } from 'react';
import { api } from '../api';
import { dollars } from './AiPanel';
import { EffectCover, type LibraryEntry } from './EffectPanel';
import { FileButton, Problem, messageOf, useAction } from './fields';

export function LibraryPage() {
  const [entries, setEntries] = useState<LibraryEntry[] | null>(null);
  const { busy, problem, run } = useAction();
  const load = async () => setEntries(await api.get('/api/effects'));
  useEffect(() => run(load), []);

  const importFiles = (files: File[]) => run(async () => {
    const failed: string[] = [];
    for (const file of files) {
      try {
        await api.post('/api/effects', JSON.parse(await file.text()));
      } catch (error) {
        failed.push(`${file.name}: ${error instanceof SyntaxError ? 'Das ist kein gültiges JSON.' : messageOf(error)}`);
      }
    }
    await load();
    if (failed.length) throw new Error(failed.join('\n'));
  });
  const remove = ({ effect }: LibraryEntry) => {
    if (!confirm(`„${effect.name}“ löschen? Projekte, die ihn verwenden, behalten ihn.`)) return;
    run(async () => {
      await api.remove(`/api/effects/${effect.id}`);
      await load();
    });
  };
  const exportFile = (entry: LibraryEntry) => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(entry, null, 2)], { type: 'application/json' }));
    Object.assign(document.createElement('a'), { href: url, download: `${entry.effect.id}.json` }).click();
    URL.revokeObjectURL(url);
  };

  return (
    <main className="page">
      <div className="page-head">
        <h1>Effekte</h1>
        <FileButton label="Effektdateien laden" accept=".json" multiple disabled={busy} onFiles={importFiles} />
      </div>
      <Problem>{problem}</Problem>
      {entries?.length === 0 && (
        <p className="empty">Noch keine eigenen Effekte. Sie entstehen im Projekt unter „Effekt mit KI“ und stehen danach allen Projekten zur Verfügung.</p>
      )}
      <ul className="projects">
        {entries?.map((entry) => (
          <li key={entry.effect.id}>
            <div className="cover"><EffectCover {...entry} /></div>
            <strong className="title">{entry.effect.name}</strong>
            {entry.prompt && <details><summary>Beschreibung</summary><p>{entry.prompt}</p>{entry.comment && <p>{entry.comment}</p>}</details>}
            {entry.cost > 0 && <small>{dollars(entry.cost)}</small>}
            <div className="actions">
              <button onClick={() => exportFile(entry)}>Als Datei sichern</button>
              <button disabled={busy} onClick={() => remove(entry)}>Löschen</button>
            </div>
          </li>
        ))}
      </ul>
    </main>
  );
}
