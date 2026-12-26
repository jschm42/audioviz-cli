<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue';
import { api } from '../api';
import { NumberField, ProblemText, TextField } from './fields';
import { useAction } from './useAction';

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

const settings = shallowRef<Settings | null>(null);
const values = ref<Values | null>(null);
const saved = ref(false);
const { busy, problem, run } = useAction();
const take = (loaded: Settings) => {
  settings.value = loaded;
  values.value = { ...loaded.values };
};
onMounted(() => run(async () => take(await api.get('/api/settings'))));
const save = () => run(async () => {
  take(await api.put('/api/settings', values.value));
  saved.value = true;
});
</script>

<template>
  <main class="page-narrow">
    <h1>Settings</h1>
    <form v-if="settings && values" class="stack" @submit.prevent="save" @input="saved = false">
      <h2>Folders and programs</h2>
      <p v-if="settings.rootIsFixed" class="note">The projects are in {{ settings.projectsRoot }}. This was set at the start with --projects.</p>
      <TextField v-else v-model="values.project_root_dir" label="Projects folder" :hint="`Currently ${settings.projectsRoot}`" />
      <TextField v-model="values.cover_images_dir" label="Folder with pictures and videos" hint="Every project can use them as a background." />
      <TextField v-model="values.ttf_fonts_dir" label="Folder with fonts" hint="Every project can use these fonts." />
      <TextField v-model="values.ffmpeg" label="FFmpeg" placeholder="ffmpeg" hint="Leave empty if FFmpeg is on the search path." />
      <TextField v-model="values.ffprobe" label="FFprobe" placeholder="ffprobe" />
      <ProblemText v-if="!settings.ffmpegFound" text="FFmpeg was not found. Without it, neither analysis nor export works." />
      <h2>Cost limit</h2>
      <p class="note">You find keys and providers under <a href="#/admin">Admin</a>.</p>
      <NumberField v-model="values.studio_ai_limit_usd" label="At most per month for AI, in US dollars" :min="0" :max="10000" :step="0.5" />
      <div class="actions">
        <button class="btn-primary" :disabled="busy">Save settings</button>
        <span v-if="saved" class="min-w-0 wrap-anywhere" role="status">Saved in {{ settings.configPath }}</span>
      </div>
    </form>
    <ProblemText :text="problem" />
  </main>
</template>
