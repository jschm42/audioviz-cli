<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue';
import type { LyricLine } from '../project';
import type { Song } from './sceneWorker';

/** The song as a picture: loudness, beats and lyric lines. Click or drag to jump. */
const { audio, song, lines, offset, disabled } = defineProps<{
  audio: HTMLAudioElement | null;
  song: Song | null;
  lines: LyricLine[];
  offset: number;
  disabled: boolean;
}>();
const emit = defineEmits<{ seek: [seconds: number] }>();

const EVENTS = ['play', 'pause', 'ended', 'emptied'];
const JUMP_SECONDS = 5;

const canvas = useTemplateRef<HTMLCanvasElement>('canvas');
const track = useTemplateRef<HTMLDivElement>('track');
const playing = ref(false);
const position = ref(0);
const width = ref(0);
const duration = computed(() => song?.info.duration ?? 0);
const locked = computed(() => disabled || !song);
let request = 0;

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

const observer = new ResizeObserver(([entry]) => { width.value = Math.round(entry.contentRect.width); });
const tick = () => {
  position.value = audio?.currentTime ?? 0;
  request = requestAnimationFrame(tick);
};
onMounted(() => {
  observer.observe(track.value!);
  tick();
});
onBeforeUnmount(() => {
  observer.disconnect();
  cancelAnimationFrame(request);
});
watch(() => audio, (player, _, onCleanup) => {
  if (!player) return;
  const update = () => { playing.value = !player.paused; };
  for (const name of EVENTS) player.addEventListener(name, update);
  onCleanup(() => { for (const name of EVENTS) player.removeEventListener(name, update); });
}, { immediate: true });
watch([() => song, () => lines, () => offset, width], () => {
  if (canvas.value && width.value) paint(canvas.value, width.value);
}, { flush: 'post' });

const toggle = () => {
  if (!audio || locked.value) return;
  if (audio.paused) audio.play().catch(() => undefined);
  else audio.pause();
};
const jump = (seconds: number) => {
  if (!locked.value) emit('seek', Math.min(Math.max(seconds, 0), duration.value - 0.05));
};
const point = (event: PointerEvent) => {
  const target = event.currentTarget as HTMLElement;
  if (event.type === 'pointerdown') target.setPointerCapture(event.pointerId);
  if (event.buttons !== 1) return;
  const box = target.getBoundingClientRect();
  jump(((event.clientX - box.left) / box.width) * duration.value);
};
const press = (event: KeyboardEvent) => {
  const now = audio?.currentTime ?? 0;
  const moves: Record<string, () => void> = {
    ArrowLeft: () => jump(now - JUMP_SECONDS),
    ArrowRight: () => jump(now + JUMP_SECONDS),
    Home: () => jump(0),
    End: () => jump(duration.value),
    ' ': toggle,
  };
  if (!moves[event.key]) return;
  event.preventDefault();
  moves[event.key]();
};

function paint(target: HTMLCanvasElement, size: number): void {
  const height = 72;
  const scale = devicePixelRatio;
  target.width = size * scale;
  target.height = height * scale;
  target.style.height = `${height}px`;
  if (!song) return;
  const context = target.getContext('2d')!;
  context.scale(scale, scale);
  const style = getComputedStyle(target);
  const { layout: { stride, scalars }, frameCount } = song.info;
  const level = scalars.indexOf('level');
  const beat = scalars.indexOf('beat');
  const middle = 30;

  for (let x = 0; x < size; x += 3) {
    const from = Math.floor((x / size) * frameCount);
    const to = Math.max(from + 1, Math.floor(((x + 3) / size) * frameCount));
    let [loud, hit] = [0, 0];
    for (let frame = from; frame < Math.min(to, frameCount); frame++) {
      loud = Math.max(loud, song.analysis[frame * stride + level]);
      hit = Math.max(hit, song.analysis[frame * stride + beat]);
    }
    const bar = Math.max(1, loud * 26);
    context.fillStyle = style.getPropertyValue(hit === 1 ? '--color-wave-beat' : '--color-wave');
    context.fillRect(x, middle - bar, 2, bar * 2);
  }
  context.fillStyle = style.getPropertyValue('--color-lyrics');
  for (const line of lines) {
    const x = ((line.start + offset) / duration.value) * size;
    context.fillRect(x, 63, Math.max(1, ((line.end - line.start) / duration.value) * size - 1), 5);
  }
}
</script>

<template>
  <footer class="grid grid-cols-[auto_auto_minmax(0,1fr)] items-center gap-2.5 border-t border-ground bg-panel px-3 py-2 wide:grid-cols-[110px_auto_minmax(0,1fr)] wide:gap-4 wide:px-5 wide:py-2.5">
    <button class="focus-visible:-outline-offset-2" :disabled="locked" @click="toggle">{{ playing ? 'Pause' : 'Abspielen' }}</button>
    <span class="min-w-[6.2em] tabular-nums">{{ clock(position) }} / {{ clock(duration) }}</span>
    <div ref="track" class="relative h-[72px] cursor-pointer touch-none aria-disabled:cursor-default aria-disabled:bg-ground aria-disabled:opacity-60"
      role="slider" tabindex="0" aria-label="Position im Song" :aria-disabled="locked" aria-valuemin="0" :aria-valuemax="Math.round(duration)"
      :aria-valuenow="Math.round(position)" :aria-valuetext="clock(position)" @pointerdown="point" @pointermove="point" @keydown="press">
      <canvas ref="canvas" class="w-full" />
      <div class="pointer-events-none absolute inset-y-0 -ml-px w-0.5 bg-text" :style="{ left: `${duration ? Math.min(1, position / duration) * 100 : 0}%` }" />
    </div>
  </footer>
</template>
