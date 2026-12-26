<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from 'vue';
import { api } from '../api';
import type { Mastering } from '../project';
import { FieldRow, ProblemText } from './fields';
import { useAction } from './useAction';
import { plain, useOpenProject } from './useProject';

interface Profile {
  id: string;
  name: string;
  description: string;
  settings: Omit<Mastering, 'enabled'>;
  built_in: boolean;
}

const URL = '/api/mastering/profiles';

const { mastering } = useOpenProject().project;
const profiles = shallowRef<Profile[]>([]);
const chosen = ref('');
const name = ref('');
const { busy, problem, run } = useAction();
const load = async () => { profiles.value = await api.get(URL); };
onMounted(() => run(load));

/** The same text for the same settings, whatever the order of the keys. */
const fingerprint = (value: unknown): string => JSON.stringify(value, (key, item) => {
  if (key === 'enabled' && item === false) return undefined; // the same as leaving it out
  return item && typeof item === 'object' && !Array.isArray(item)
    ? Object.fromEntries(Object.entries(item).sort(([a], [b]) => (a < b ? -1 : 1))) : item;
});
const settings = computed((): Profile['settings'] => {
  const { enabled: _, ...rest } = plain(mastering);
  return rest;
});
const active = computed(() => {
  const now = fingerprint(settings.value);
  const matching = profiles.value.filter((profile) => fingerprint(profile.settings) === now);
  return matching.find((profile) => profile.id === chosen.value) ?? matching[0];
});
const base = computed(() => profiles.value.find((profile) => profile.id === chosen.value));
const groups = computed(() => [
  { label: 'Mitgeliefert', profiles: profiles.value.filter((profile) => profile.built_in) },
  { label: 'Von dir', profiles: profiles.value.filter((profile) => !profile.built_in) },
].filter((group) => group.profiles.length));

const store = (label: string, description: string) => run(async () => {
  const saved = await api.post<Profile>(URL, { name: label, description, settings: settings.value });
  await load();
  chosen.value = saved.id;
  name.value = '';
});
const saveNew = () => {
  const label = name.value.trim();
  const same = profiles.value.find((profile) => !profile.built_in && profile.name.toLowerCase() === label.toLowerCase());
  if (same && !confirm(`Dein Profil „${same.name}“ mit den jetzigen Werten überschreiben?`)) return;
  store(label, same?.description ?? '');
};
const choose = (event: Event) => {
  const profile = profiles.value.find((entry) => entry.id === (event.target as HTMLSelectElement).value);
  if (!profile) return;
  chosen.value = profile.id;
  Object.assign(mastering, plain(profile.settings));
};
const remove = (profile: Profile) => {
  if (!confirm(`Profil „${profile.name}“ löschen? Die Werte in deinen Projekten bleiben.`)) return;
  run(async () => {
    await api.remove(`${URL}/${profile.id}`);
    await load();
  });
};
</script>

<template>
  <section class="stack" aria-label="Mastering-Profile">
    <FieldRow v-slot="{ id }" label="Profil" :hint="active ? active.description : 'Die Werte unten passen zu keinem Profil. Du kannst sie als eigenes speichern.'">
      <select :id="id" :value="active?.id ?? ''" :disabled="busy" @change="choose">
        <option v-if="!active" value="">{{ base ? `${base.name}, geändert` : 'Eigene Einstellungen' }}</option>
        <optgroup v-for="group in groups" :key="group.label" :label="group.label">
          <option v-for="profile in group.profiles" :key="profile.id" :value="profile.id">{{ profile.name }}</option>
        </optgroup>
      </select>
    </FieldRow>
    <button v-if="active && !active.built_in" :disabled="busy" @click="remove(active)">Profil löschen</button>
    <button v-if="!active && base && !base.built_in" :disabled="busy" @click="store(base.name, base.description)">„{{ base.name }}“ aktualisieren</button>
    <form v-if="!active" class="inline-form" @submit.prevent="saveNew">
      <input v-model="name" type="text" maxlength="60" placeholder="Name des Profils" aria-label="Name des Profils" />
      <button :disabled="busy || !name.trim()">Als Profil speichern</button>
    </form>
    <ProblemText :text="problem" />
  </section>
</template>
