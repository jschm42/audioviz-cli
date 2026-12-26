<script setup lang="ts">
import { onMounted, shallowRef } from 'vue';
import { api } from '../api';
import { dollars } from './ai';
import EffectCover from './EffectCover.vue';
import { FileButton, ProblemText } from './fields';
import type { LibraryEntry } from './library';
import { messageOf, useAction } from './useAction';

const entries = shallowRef<LibraryEntry[] | null>(null);
const { busy, problem, run } = useAction();
const load = async () => { entries.value = await api.get('/api/effects'); };
onMounted(() => run(load));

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
const exportFile = (entry: LibraryEntry) => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(entry, null, 2)], { type: 'application/json' }));
  Object.assign(document.createElement('a'), { href: url, download: `${entry.effect.id}.json` }).click();
  URL.revokeObjectURL(url);
};
const remove = ({ effect }: LibraryEntry) => {
  if (!confirm(`„${effect.name}“ löschen? Projekte, die ihn verwenden, behalten ihn.`)) return;
  run(async () => {
    await api.remove(`/api/effects/${effect.id}`);
    await load();
  });
};
</script>

<template>
  <main class="page">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <h1>Effekte</h1>
      <FileButton label="Effektdateien laden" accept=".json" multiple :disabled="busy" @files="importFiles" />
    </div>
    <ProblemText :text="problem" />
    <p v-if="entries?.length === 0" class="max-w-[60ch] text-quiet">
      Noch keine eigenen Effekte. Sie entstehen im Projekt unter „Effekt mit KI“ und stehen danach allen Projekten zur Verfügung.
    </p>
    <ul class="cards">
      <li v-for="entry in entries" :key="entry.effect.id" class="grid min-w-0 content-start gap-1.5">
        <div class="cover"><EffectCover :effect="entry.effect" :thumbnail="entry.thumbnail" /></div>
        <strong class="text-[1.1rem] font-semibold wrap-anywhere">{{ entry.effect.name }}</strong>
        <details v-if="entry.prompt"><summary>Beschreibung</summary><p>{{ entry.prompt }}</p><p v-if="entry.comment">{{ entry.comment }}</p></details>
        <small v-if="entry.cost > 0">{{ dollars(entry.cost) }}</small>
        <div class="actions mt-1">
          <button @click="exportFile(entry)">Als Datei sichern</button>
          <button :disabled="busy" @click="remove(entry)">Löschen</button>
        </div>
      </li>
    </ul>
  </main>
</template>
