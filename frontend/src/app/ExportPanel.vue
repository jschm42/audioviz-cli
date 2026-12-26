<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue';
import { api, fileUrl } from '../api';
import type { LyricLine } from '../project';
import { NumberField, ProblemText, SelectField, TextField } from './fields';
import { exportProject, type Song } from './sceneWorker';
import { useAction } from './useAction';
import { plain, useOpenProject } from './useProject';

interface VideoFile {
  name: string;
  path: string;
  bytes: number;
  created: number;
}

const { song } = defineProps<{ song: Song | null }>();
const exporting = defineModel<boolean>('exporting', { required: true });
/** Something here is about to play, so the song has to stop. */
const emit = defineEmits<{ play: [] }>();

const RATES = [128, 192, 256, 320].map((rate) => [rate, `${rate} kbit/s`] as const);
/** The first pictures take longer, so an estimate would be too high. */
const FRAMES_BEFORE_ESTIMATE = 60;

const { id, project, flush } = useOpenProject();
const files = shallowRef<VideoFile[]>([]);
const frame = ref(0);
const remaining = ref('');
const playing = ref('');
const { busy, problem, run } = useAction();
let stop: (() => void) | undefined;

const load = async () => { files.value = await api.get(`/api/projects/${id}/exports`); };
onMounted(() => run(load));
onBeforeUnmount(() => stop?.());
const cancel = () => stop?.();

const megabytes = (bytes: number) => `${(bytes / 1e6).toLocaleString('en', { maximumFractionDigits: 1 })} MB`;
const videoUrl = (file: VideoFile) => fileUrl(id, `exports/${file.name}`);

const render = async (used: Song) => {
  await flush();
  const { duration, frameCount } = used.info;
  const { text } = project.lyrics;
  const lines = text.trim() ? (await api.post<{ lines: LyricLine[] }>('/api/lyrics/lines', { text, duration })).lines : [];
  const started = performance.now();
  await exportProject(id, plain(project), lines, used, (done) => {
    frame.value = done;
    const seconds = ((performance.now() - started) / 1000 / Math.max(done, 1)) * (frameCount - done);
    if (done >= frameCount) remaining.value = 'Adding the sound …';
    else if (done > FRAMES_BEFORE_ESTIMATE) remaining.value = seconds > 90 ? `about ${Math.round(seconds / 60)} minutes left` : `about ${Math.ceil(seconds)} seconds left`;
  }, (cancelExport) => { stop = cancelExport; });
  await load();
};
const start = () => run(async () => {
  if (!song) return;
  emit('play');
  playing.value = '';
  frame.value = 0;
  remaining.value = '';
  exporting.value = true;
  try {
    await render(song);
  } finally {
    stop = undefined;
    exporting.value = false;
  }
});
const show = (file: VideoFile) => {
  emit('play');
  playing.value = playing.value === file.name ? '' : file.name;
};
const remove = (file: VideoFile) => {
  if (!confirm(`Delete ${file.name} permanently?`)) return;
  playing.value = '';
  run(async () => {
    await api.remove(`/api/projects/${id}/exports/${encodeURIComponent(file.name)}`);
    await load();
  });
};
</script>

<template>
  <div class="stack">
    <fieldset class="stack min-w-0" :disabled="exporting">
      <TextField v-model="project.export.filename" label="File name" :placeholder="project.title" :maxlength="120" hint="Leave empty to use the project title." />
      <NumberField v-model="project.export.video_mbit" label="Picture quality in Mbit/s" :min="0.5" :max="100" :step="0.5" hint="10 is enough for Full HD. 35 to 45 is common for 4K." />
      <SelectField v-model="project.export.audio_kbps" label="Sound quality" :options="RATES" />
    </fieldset>
    <p class="note">MP4 with H.264, {{ project.canvas.width }} × {{ project.canvas.height }}, {{ project.canvas.fps }} frames per second, {{ project.mastering.enabled ? 'mastered' : 'original' }} sound.</p>
    <div v-if="exporting" class="grid justify-items-start gap-2 tabular-nums" role="status">
      <progress :max="song?.info.frameCount" :value="frame" aria-label="Export progress" />
      <span>{{ Math.floor((frame / (song?.info.frameCount ?? 1)) * 100) }} % {{ remaining }}</span>
      <button @click="cancel">Cancel</button>
      <small>Keep this tab in the foreground, otherwise the browser slows it down.</small>
    </div>
    <button v-else class="btn-primary" :disabled="busy || !song" @click="start">Export video</button>
    <p v-if="!project.audio" class="note">The project needs a song for this.</p>
    <ProblemText :text="problem" />
    <ul class="grid gap-5">
      <li v-for="file in files" :key="file.name" class="grid gap-2 border-t border-line pt-3.5">
        <strong>{{ file.name }}</strong>
        <small :title="file.path">{{ megabytes(file.bytes) }}, {{ file.path }}</small>
        <video v-if="playing === file.name" class="w-full" :src="videoUrl(file)" controls autoplay />
        <div class="actions">
          <button @click="show(file)">{{ playing === file.name ? 'Close' : 'Watch' }}</button>
          <a class="btn" :href="videoUrl(file)" download>Download</a>
          <button :disabled="busy" @click="remove(file)">Delete</button>
        </div>
      </li>
    </ul>
  </div>
</template>
