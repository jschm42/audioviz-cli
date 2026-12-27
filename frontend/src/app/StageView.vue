<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue';
import { api } from '../api';
import { silentSong, type LyricLine } from '../project';
import { SHORT_SIZE } from '../shorts';
import type { FromWorker } from '../worker';
import { ProblemText } from './fields';
import { SceneWorker, type Song } from './sceneWorker';
import { plain, useOpenProject } from './useProject';

const PREVIEW_LONG_EDGE = 960;
const THUMBNAIL_DELAY_MS = 3000;

const { lines, song, audio, paused, portrait } = defineProps<{
  lines: LyricLine[];
  song: Song | null;
  audio: HTMLAudioElement | null;
  paused: boolean;
  /** Shows the picture as a Short instead of in the format of the project. */
  portrait: boolean;
}>();
const { id, project } = useOpenProject();

const holder = useTemplateRef<HTMLDivElement>('holder');
const problem = ref('');
const size = computed(() => (portrait ? SHORT_SIZE : project.canvas));
const shown = computed(() => song ?? silentSong(project.canvas.fps));
let worker: SceneWorker | null = null;
let lastFrame = -1;
let request = 0;

const receive = (message: FromWorker) => {
  if (message.type === 'error') problem.value = message.message;
  if (message.type === 'scene') problem.value = '';
  if (message.type === 'snapshot') api.upload(`/api/projects/${id}/thumbnail`, message.blob).catch(() => undefined);
};
const draw = () => worker?.update(plain(project), lines);
const tick = () => {
  const { fps, frameCount } = shown.value.info;
  const frame = Math.min(frameCount - 1, Math.floor((audio?.currentTime ?? 0) * fps + 1e-3));
  if (frame !== lastFrame && !paused) {
    lastFrame = frame;
    worker?.show(frame);
  }
  request = requestAnimationFrame(tick);
};

onMounted(() => {
  // A canvas can be handed to a worker only once, so every format gets a new one.
  watch([() => size.value.width, () => size.value.height, shown], ([width, height, current], _, onCleanup) => {
    const scale = PREVIEW_LONG_EDGE / Math.max(width, height);
    const canvas = document.createElement('canvas');
    canvas.className = 'max-h-full max-w-full min-h-0 min-w-0';
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    holder.value!.replaceChildren(canvas);
    const created = new SceneWorker(id, canvas.transferControlToOffscreen(), current, receive);
    onCleanup(() => created.close());
    worker = created;
    lastFrame = -1;
    draw();
  }, { immediate: true });
  watch([project, () => lines], draw, { deep: true });
  tick();
});
onBeforeUnmount(() => cancelAnimationFrame(request));

watch([project, () => song, () => portrait], (_, __, onCleanup) => {
  if (!song || portrait) return;
  const timer = setTimeout(() => worker?.snapshot(), THUMBNAIL_DELAY_MS);
  onCleanup(() => clearTimeout(timer));
}, { deep: true, immediate: true });
</script>

<template>
  <div class="flex min-h-0 flex-col gap-2.5 bg-stage p-2 wide:p-5">
    <div ref="holder" class="grid min-h-0 flex-1 place-items-center" />
    <ProblemText :text="problem" />
  </div>
</template>
