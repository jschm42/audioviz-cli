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
    <h1>Einstellungen</h1>
    <form v-if="settings && values" class="stack" @submit.prevent="save" @input="saved = false">
      <h2>Ordner und Programme</h2>
      <p v-if="settings.rootIsFixed" class="note">Die Projekte liegen in {{ settings.projectsRoot }}. Das wurde beim Start mit --projects festgelegt.</p>
      <TextField v-else v-model="values.project_root_dir" label="Projektordner" :hint="`Zurzeit ${settings.projectsRoot}`" />
      <TextField v-model="values.cover_images_dir" label="Ordner mit Bildern und Videos" hint="Sie stehen in jedem Projekt als Hintergrund zur Auswahl." />
      <TextField v-model="values.ttf_fonts_dir" label="Ordner mit Schriften" hint="Seine Schriften stehen in jedem Projekt zur Auswahl." />
      <TextField v-model="values.ffmpeg" label="FFmpeg" placeholder="ffmpeg" hint="Leer lassen, wenn FFmpeg im Suchpfad liegt." />
      <TextField v-model="values.ffprobe" label="FFprobe" placeholder="ffprobe" />
      <ProblemText v-if="!settings.ffmpegFound" text="FFmpeg wurde nicht gefunden. Ohne FFmpeg gehen weder Analyse noch Export." />
      <h2>Kostengrenze</h2>
      <p class="note">Schlüssel und Anbieter stehen unter <a href="#/admin">Admin</a>.</p>
      <NumberField v-model="values.studio_ai_limit_usd" label="Höchstens pro Monat für KI, in US-Dollar" :min="0" :max="10000" :step="0.5" />
      <div class="actions">
        <button class="btn-primary" :disabled="busy">Einstellungen speichern</button>
        <span v-if="saved" class="min-w-0 wrap-anywhere" role="status">Gespeichert in {{ settings.configPath }}</span>
      </div>
    </form>
    <ProblemText :text="problem" />
  </main>
</template>
