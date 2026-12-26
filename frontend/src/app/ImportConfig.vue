<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue';
import { api } from '../api';
import { ProblemText } from './fields';
import { openProject } from './navigation';
import { useAction } from './useAction';

interface Imported {
  id: string;
  warnings: string[];
}

const configs = shallowRef<string[]>([]);
const path = ref('');
const result = shallowRef<Imported | null>(null);
const { busy, problem, run } = useAction();
onMounted(() => run(async () => { configs.value = await api.get('/api/configs'); }));

const start = () => run(async () => {
  const imported = await api.post<Imported>('/api/projects/import', { path: path.value });
  if (imported.warnings.length) result.value = imported;
  else openProject(imported.id);
});
</script>

<template>
  <section class="grid max-w-[640px] gap-3 border-t border-line pt-6">
    <h2>JSON-Konfiguration übernehmen</h2>
    <p>Macht aus einer Konfiguration der Kommandozeile ein Studio-Projekt. Die alte Datei bleibt unverändert.</p>
    <form class="inline-form" @submit.prevent="start">
      <input v-model="path" type="text" list="configs" placeholder="Pfad zur JSON-Datei" aria-label="Pfad zur JSON-Datei" />
      <datalist id="configs"><option v-for="entry in configs" :key="entry" :value="entry" /></datalist>
      <button :disabled="busy || !path.trim()">Übernehmen</button>
    </form>
    <small v-if="configs.length">{{ configs.length }} gefunden im Projektordner, siehe Vorschläge im Eingabefeld.</small>
    <ProblemText :text="problem" />
    <div v-if="result" class="grid justify-items-start gap-2.5 bg-panel p-4">
      <p>Übernommen, bis auf:</p>
      <ul class="list-disc pl-[18px]"><li v-for="warning in result.warnings" :key="warning">{{ warning }}</li></ul>
      <button class="btn-primary" @click="openProject(result.id)">Projekt öffnen</button>
    </div>
  </section>
</template>
