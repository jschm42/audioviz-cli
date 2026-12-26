<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue';
import { api, fileUrl } from '../api';
import { ProblemText } from './fields';
import ImportConfig from './ImportConfig.vue';
import { openProject } from './navigation';
import { useAction } from './useAction';

interface Entry {
  id: string;
  title: string;
  updated: number;
  thumbnail: boolean;
  error: string | null;
}

const projects = shallowRef<Entry[] | null>(null);
const title = ref('');
const { busy, problem, run } = useAction();
const load = async () => { projects.value = await api.get('/api/projects'); };
onMounted(() => run(load));

const date = (seconds: number) => new Date(seconds * 1000).toLocaleString('de', { dateStyle: 'medium', timeStyle: 'short' });
const create = () => run(async () => {
  openProject((await api.post<{ id: string }>('/api/projects', { title: title.value.trim() })).id);
});
const duplicate = (entry: Entry) => run(async () => {
  await api.post(`/api/projects/${entry.id}/duplicate`);
  await load();
});
const remove = (entry: Entry) => {
  if (!confirm(`„${entry.title}“ löschen? Der Ordner wird in den Unterordner .trash verschoben.`)) return;
  run(async () => {
    await api.remove(`/api/projects/${entry.id}`);
    await load();
  });
};
</script>

<template>
  <main class="page">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <h1>Projekte</h1>
      <form class="inline-form flex-[0_1_440px]" @submit.prevent="create">
        <input v-model="title" type="text" maxlength="200" placeholder="Titel des Songs" aria-label="Titel des Songs" />
        <button class="btn-primary" :disabled="busy || !title.trim()">Projekt anlegen</button>
      </form>
    </div>
    <ProblemText :text="problem" />
    <p v-if="projects?.length === 0" class="max-w-[60ch] text-quiet">Noch kein Projekt. Gib oben den Titel deines Songs ein, um das erste anzulegen.</p>
    <ul class="cards">
      <li v-for="entry in projects" :key="entry.id" class="grid min-w-0 content-start gap-1.5">
        <a :href="`#/projekt/${entry.id}`" class="cover">
          <img v-if="entry.thumbnail" :src="`${fileUrl(entry.id, 'cache/thumbnail.jpg')}?v=${entry.updated}`" alt="" />
          <span v-else>Noch kein Bild</span>
        </a>
        <a :href="`#/projekt/${entry.id}`" class="text-[1.1rem] font-semibold wrap-anywhere text-text no-underline hover:underline">{{ entry.title }}</a>
        <small>{{ date(entry.updated) }}</small>
        <ProblemText :text="entry.error" />
        <div class="actions mt-1">
          <button :disabled="busy || !!entry.error" @click="duplicate(entry)">Duplizieren</button>
          <button :disabled="busy" @click="remove(entry)">Löschen</button>
        </div>
      </li>
    </ul>
    <ImportConfig />
  </main>
</template>
