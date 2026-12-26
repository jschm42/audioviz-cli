import { useEffect, useState, type FormEvent } from 'react';
import { api } from '../api';
import type { Mastering } from '../project';
import { Problem, useAction } from './fields';

interface Profile {
  id: string;
  name: string;
  description: string;
  settings: Omit<Mastering, 'enabled'>;
  built_in: boolean;
}

const URL = '/api/mastering/profiles';

/** The same text for the same settings, whatever the order of the keys. */
const fingerprint = (value: unknown): string => JSON.stringify(value, (key, item) => {
  if (key === 'enabled' && item === false) return undefined; // the same as leaving it out
  return item && typeof item === 'object' && !Array.isArray(item)
    ? Object.fromEntries(Object.entries(item).sort(([a], [b]) => (a < b ? -1 : 1))) : item;
});

export function MasteringProfiles({ mastering, onApply }: {
  mastering: Mastering; onApply: (settings: Profile['settings']) => void;
}) {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [chosen, setChosen] = useState('');
  const [name, setName] = useState('');
  const { busy, problem, run } = useAction();
  const load = async () => setProfiles(await api.get(URL));
  useEffect(() => run(load), []);

  const { enabled: _, ...settings } = mastering;
  const now = fingerprint(settings);
  const matching = profiles.filter((profile) => fingerprint(profile.settings) === now);
  const active = matching.find((profile) => profile.id === chosen) ?? matching[0];
  const base = profiles.find((profile) => profile.id === chosen);
  const store = ({ name: label, description }: { name: string; description: string }) => run(async () => {
    const saved = await api.post<Profile>(URL, { name: label, description, settings });
    await load();
    setChosen(saved.id);
    setName('');
  });
  const saveNew = (event: FormEvent) => {
    event.preventDefault();
    const same = profiles.find((profile) => !profile.built_in && profile.name.toLowerCase() === name.trim().toLowerCase());
    if (same && !confirm(`Dein Profil „${same.name}“ mit den jetzigen Werten überschreiben?`)) return;
    store({ name: name.trim(), description: same?.description ?? '' });
  };
  const choose = (id: string) => {
    const profile = profiles.find((entry) => entry.id === id);
    if (!profile) return;
    setChosen(id);
    onApply(structuredClone(profile.settings));
  };
  const own = profiles.filter((profile) => !profile.built_in);
  const options = (list: Profile[]) => list.map(({ id, name: label }) => <option key={id} value={id}>{label}</option>);
  return (
    <section className="fields" aria-label="Mastering-Profile">
      <div className="field">
        <label htmlFor="mastering-profile">Profil</label>
        <select id="mastering-profile" value={active?.id ?? ''} disabled={busy} onChange={(event) => choose(event.target.value)}>
          {!active && <option value="">{base ? `${base.name}, geändert` : 'Eigene Einstellungen'}</option>}
          <optgroup label="Mitgeliefert">{options(profiles.filter((profile) => profile.built_in))}</optgroup>
          {own.length > 0 && <optgroup label="Von dir">{options(own)}</optgroup>}
        </select>
        <small>{active ? active.description : 'Die Werte unten passen zu keinem Profil. Du kannst sie als eigenes speichern.'}</small>
      </div>
      {active && !active.built_in && (
        <button disabled={busy} onClick={() => {
          if (confirm(`Profil „${active.name}“ löschen? Die Werte in deinen Projekten bleiben.`)) {
            run(async () => { await api.remove(`${URL}/${active.id}`); await load(); });
          }
        }}>Profil löschen</button>
      )}
      {!active && base && !base.built_in && (
        <button disabled={busy} onClick={() => store(base)}>„{base.name}“ aktualisieren</button>
      )}
      {!active && (
        <form className="inline" onSubmit={saveNew}>
          <input type="text" value={name} maxLength={60} placeholder="Name des Profils" aria-label="Name des Profils" onChange={(event) => setName(event.target.value)} />
          <button disabled={busy || !name.trim()}>Als Profil speichern</button>
        </form>
      )}
      <Problem>{problem}</Problem>
    </section>
  );
}
