<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue';
import { api, fileUrl } from '../api';
import type { LyricLine } from '../project';
import { framesOf, SHORT_SIZE } from '../shorts';
import { CheckField, NumberField, ProblemText, SelectField, TextField } from './fields';
import { exportProject, type ExportPart, type Song } from './sceneWorker';
import ShortsFields from './ShortsFields.vue';
import { useAction } from './useAction';
import { plain, useOpenProject } from './useProject';

interface VideoFile {
  name: string;
  path: string;
  bytes: number;
  created: number;
  /** Name of the subtitles next to it. */
  srt: string | null;
}

const { song } = defineProps<{ song: Song | null; position: () => number }>();
const exporting = defineModel<boolean>('exporting', { required: true });
const portrait = defineModel<boolean>('portrait', { required: true });
const emit = defineEmits<{
  /** Something here is about to play, so the song has to stop. */
  play: [];
  seek: [seconds: number];
}>();

const RATES = [128, 192, 256, 320].map((rate) => [rate, `${rate} kbit/s`] as const);
/** The first pictures take longer, so an estimate would be too high. */
const FRAMES_BEFORE_ESTIMATE = 60;

const { id, project, flush } = useOpenProject();
const files = shallowRef<VideoFile[]>([]);
const frame = ref(0);
const total = ref(1);
const current = ref('');
const remaining = ref('');
const playing = ref('');
const { busy, problem, run } = useAction();
let stop: (() => void) | undefined;
let cancelled = false;

const load = async () => { files.value = await api.get(`/api/projects/${id}/exports`); };
onMounted(() => run(load));
onBeforeUnmount(() => stop?.());
const cancel = () => {
  cancelled = true;
  stop?.();
};

const megabytes = (bytes: number) => `${(bytes / 1e6).toLocaleString('en', { maximumFractionDigits: 1 })} MB`;
const exportUrl = (name: string) => fileUrl(id, `exports/${name}`);

/** The whole song, or the Shorts with these indexes. */
const partsOf = ({ info: { fps, frameCount } }: Song, shorts: number[] | null): ExportPart[] => {
  if (!shorts) return [{ ...project.canvas, first: 0, count: frameCount, short: null }];
  return shorts.map((index) => {
    const frames = framesOf(project.export.shorts[index], fps, frameCount);
    if (!frames.count) throw new Error(`Short ${index + 1} starts after the end of the song. Choose an earlier start.`);
    return { ...SHORT_SIZE, ...frames, short: index + 1 };
  });
};

const render = async (used: Song, shorts: number[] | null) => {
  const parts = partsOf(used, shorts);
  await flush();
  const { duration } = used.info;
  const { text } = project.lyrics;
  const lines = text.trim() ? (await api.post<{ lines: LyricLine[] }>('/api/lyrics/lines', { text, duration })).lines : [];
  for (const part of parts) {
    if (cancelled) break;
    current.value = part.short ? `Short ${part.short}: ` : '';
    await renderPart(used, lines, part);
    await load();
  }
};
const renderPart = async (used: Song, lines: LyricLine[], part: ExportPart) => {
  const started = performance.now();
  frame.value = 0;
  total.value = part.count;
  remaining.value = '';
  await exportProject(id, plain(project), lines, used, part, (done) => {
    frame.value = done;
    const seconds = ((performance.now() - started) / 1000 / Math.max(done, 1)) * (part.count - done);
    if (done >= part.count) remaining.value = 'Adding the sound …';
    else if (done > FRAMES_BEFORE_ESTIMATE) remaining.value = seconds > 90 ? `about ${Math.round(seconds / 60)} minutes left` : `about ${Math.ceil(seconds)} seconds left`;
  }, (cancelExport) => { stop = cancelExport; });
};
const start = (shorts: number[] | null) => run(async () => {
  if (!song) return;
  emit('play');
  playing.value = '';
  cancelled = false;
  exporting.value = true;
  try {
    await render(song, shorts);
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
  if (!confirm(`Delete ${file.name}${file.srt ? ' and its SRT file' : ''} permanently?`)) return;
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
      <CheckField v-model="project.export.srt" label="Save lyrics as SRT file" hint="Subtitles to upload next to the video, for example on YouTube. Works even if the lyrics are not shown in the picture." />
    </fieldset>
    <p class="note">MP4 with H.264, {{ project.canvas.width }} × {{ project.canvas.height }}, {{ project.canvas.fps }} frames per second, {{ project.mastering.enabled ? 'mastered' : 'original' }} sound at 48 kHz.</p>
    <div v-if="exporting" class="sticky top-0 z-10 grid justify-items-start gap-2 bg-panel py-2 tabular-nums" role="status">
      <progress :max="total" :value="frame" aria-label="Export progress" />
      <span>{{ current }}{{ Math.floor((frame / total) * 100) }} % {{ remaining }}</span>
      <button @click="cancel">Cancel</button>
      <small>Keep this tab in the foreground, otherwise the browser slows it down.</small>
    </div>
    <button v-else class="btn-primary" :disabled="busy || !song" @click="start(null)">Export video</button>
    <p v-if="!project.audio" class="note">The project needs a song for this.</p>
    <ProblemText :text="problem" />
    <ShortsFields v-model:preview="portrait" :position="position" :disabled="busy || exporting || !song" @export="start" @seek="emit('seek', $event)" />
    <ul class="grid gap-5">
      <li v-for="file in files" :key="file.name" class="grid gap-2 border-t border-line pt-3.5">
        <strong class="wrap-anywhere">{{ file.name }}</strong>
        <small :title="file.path">{{ megabytes(file.bytes) }}, {{ file.path }}</small>
        <video v-if="playing === file.name" class="w-full" :src="exportUrl(file.name)" controls autoplay />
        <div class="actions">
          <button @click="show(file)">{{ playing === file.name ? 'Close' : 'Watch' }}</button>
          <a class="btn" :href="exportUrl(file.name)" download>Download</a>
          <a v-if="file.srt" class="btn" :href="exportUrl(file.srt)" download>Download SRT</a>
          <button :disabled="busy" @click="remove(file)">Delete</button>
        </div>
      </li>
    </ul>
  </div>
</template>
