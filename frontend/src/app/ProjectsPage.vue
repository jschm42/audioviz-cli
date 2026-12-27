<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue';
import { api, fileUrl } from '../api';
import { ProblemText } from './fields';
import ImportConfig from './ImportConfig.vue';
import { openProject } from './navigation';
import ProfileList from './ProfileList.vue';
import { PROFILES_URL, type ProjectProfile } from './projectProfiles';
import { useAction } from './useAction';

interface Entry {
  id: string;
  title: string;
  updated: number;
  thumbnail: boolean;
  error: string | null;
}

const projects = shallowRef<Entry[] | null>(null);
const profiles = shallowRef<ProjectProfile[]>([]);
const title = ref('');
const profile = ref('');
const { busy, problem, run } = useAction();
const load = async () => { projects.value = await api.get('/api/projects'); };
const loadProfiles = async () => {
  profiles.value = await api.get(PROFILES_URL);
  if (!profiles.value.some(({ id }) => id === profile.value)) profile.value = '';
};
onMounted(() => run(() => Promise.all([load(), loadProfiles()])));

const date = (seconds: number) => new Date(seconds * 1000).toLocaleString('en', { dateStyle: 'medium', timeStyle: 'short' });
const create = () => run(async () => {
  openProject((await api.post<{ id: string }>('/api/projects', { title: title.value.trim(), profile: profile.value || null })).id);
});
const duplicate = (entry: Entry) => run(async () => {
  await api.post(`/api/projects/${entry.id}/duplicate`);
  await load();
});
const remove = (entry: Entry) => {
  if (!confirm(`Delete “${entry.title}”? The folder is moved to the subfolder .trash.`)) return;
  run(async () => {
    await api.remove(`/api/projects/${entry.id}`);
    await load();
  });
};
</script>

<template>
  <main class="page">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <h1>Projects</h1>
      <form class="inline-form flex-[0_1_600px]" @submit.prevent="create">
        <input v-model="title" type="text" maxlength="200" placeholder="Song title" aria-label="Song title" />
        <select v-if="profiles.length" v-model="profile" class="tablet:w-auto tablet:max-w-[200px]" aria-label="Project profile">
          <option value="">Without profile</option>
          <option v-for="entry in profiles" :key="entry.id" :value="entry.id">{{ entry.name }}</option>
        </select>
        <button class="btn-primary" :disabled="busy || !title.trim()">Create project</button>
      </form>
    </div>
    <ProblemText :text="problem" />
    <p v-if="projects?.length === 0" class="max-w-[60ch] text-quiet">No projects yet. Enter the title of your song above to create the first one.</p>
    <ul class="cards">
      <li v-for="entry in projects" :key="entry.id" class="grid min-w-0 content-start gap-1.5">
        <a :href="`#/project/${entry.id}`" class="cover">
          <img v-if="entry.thumbnail" :src="`${fileUrl(entry.id, 'cache/thumbnail.jpg')}?v=${entry.updated}`" alt="" />
          <span v-else>No picture yet</span>
        </a>
        <a :href="`#/project/${entry.id}`" class="text-[1.1rem] font-semibold wrap-anywhere text-text no-underline hover:underline">{{ entry.title }}</a>
        <small>{{ date(entry.updated) }}</small>
        <ProblemText :text="entry.error" />
        <div class="actions mt-1">
          <button :disabled="busy || !!entry.error" @click="duplicate(entry)">Duplicate</button>
          <button :disabled="busy" @click="remove(entry)">Delete</button>
        </div>
      </li>
    </ul>
    <ProfileList :profiles="profiles" @change="run(loadProfiles)" />
    <ImportConfig />
  </main>
</template>
