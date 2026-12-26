<script setup lang="ts">
import { computed, ref, shallowRef, useTemplateRef, watch } from 'vue';
import { fileUrl } from '../api';
import AiPanel from './AiPanel.vue';
import EffectPanel from './EffectPanel.vue';
import ExportPanel from './ExportPanel.vue';
import { ProblemText } from './fields';
import LyricsPanel from './LyricsPanel.vue';
import MasteringPanel from './MasteringPanel.vue';
import type { MasteringReport } from './mastering';
import MediaPanel from './MediaPanel.vue';
import StageView from './StageView.vue';
import TimelineBar from './TimelineBar.vue';
import TitlePanel from './TitlePanel.vue';
import { useGenerator } from './useGenerator';
import { provideProject, useProject } from './useProject';
import { useLyricLines, useSong } from './useSong';
import VisualizerPanel from './VisualizerPanel.vue';

const TABS = [
  ['media', 'Song und Hintergrund'],
  ['effect', 'Effekt'],
  ['ai', 'Effekt mit KI'],
  ['visualizer', 'Visualizer'],
  ['title', 'Titel'],
  ['lyrics', 'Lyrics'],
  ['mastering', 'Mastering'],
  ['export', 'Export'],
] as const;
type Tab = (typeof TABS)[number][0];

const SAVE_TEXT = { saved: 'Gespeichert', saving: 'Wird gespeichert …', failed: 'Nicht gespeichert' };

const { id } = defineProps<{ id: string }>();
const { project, flush, saveState, problem } = useProject(id);
// The panels are only shown once the project is loaded.
provideProject({ id, get project() { return project.value!; }, flush });

const tab = ref<Tab>('media');
const { song, songState } = useSong(id, project, flush);
const { lines, synced } = useLyricLines(project, song);
const generator = useGenerator(id, project, song);
const generating = generator.running;
const exporting = ref(false);
const audio = useTemplateRef<HTMLAudioElement>('audio');
const pause = () => audio.value?.pause();
const seek = (seconds: number) => { if (audio.value) audio.value.currentTime = seconds; };

const mastered = shallowRef<MasteringReport | null>(null);
const listenMastered = ref(false);
let resumeAt = 0;
const audioUrl = computed(() => {
  const path = listenMastered.value && mastered.value ? mastered.value.wav : project.value?.audio;
  return path ? fileUrl(id, path) : undefined;
});
// The report is outdated when the song or a setting changes.
watch(() => JSON.stringify([project.value?.audio, { ...project.value?.mastering, enabled: null }]), () => {
  mastered.value = null;
  listenMastered.value = false;
});
const listen = (on: boolean) => {
  resumeAt = audio.value?.currentTime ?? 0;
  listenMastered.value = on;
};
const resume = () => {
  if (resumeAt) seek(resumeAt);
  resumeAt = 0;
};

const shown = (key: Tab) =>
  // The wish stays typed in and the export keeps running while another section is open.
  key === tab.value || key === 'ai' || (key === 'export' && exporting.value);
const rename = (event: Event) => {
  const input = event.target as HTMLInputElement;
  if (input.value) project.value!.title = input.value;
  else input.value = project.value!.title;
};
const leave = (event: Event) => {
  if (generating.value && !confirm('Es entstehen gerade Effekte. Trotzdem verlassen?')) event.preventDefault();
  if (exporting.value && !confirm('Der Export läuft noch und wird abgebrochen. Trotzdem verlassen?')) event.preventDefault();
};
</script>

<template>
  <main v-if="!project" class="page">
    <ProblemText :text="problem" />
    <a href="#">Zu den Projekten</a>
  </main>
  <!-- Narrow windows show the preview on top, so the order differs from the reading order. -->
  <div v-else class="grid h-dvh grid-cols-1 grid-rows-[auto_38dvh_auto_auto_minmax(0,1fr)] *:min-w-0 wide:grid-cols-[158px_370px_minmax(0,1fr)] wide:grid-rows-[auto_minmax(0,1fr)_auto]">
    <header class="topbar wide:col-span-3">
      <a class="topbar-link" href="#" @click="leave">Projekte</a>
      <input class="min-w-0 flex-[0_1_420px]! border-transparent! bg-transparent! text-[1.1rem] font-semibold hover:border-line! hover:bg-ground! focus:border-line! focus:bg-ground!"
        type="text" :value="project.title" maxlength="200" aria-label="Projekttitel" :disabled="exporting" @input="rename" />
      <span class="ml-auto text-[0.87rem]" :class="saveState === 'failed' ? 'text-alarm' : 'text-quiet'" role="status">{{ SAVE_TEXT[saveState] }}</span>
    </header>
    <nav class="order-3 flex overflow-x-auto wide:order-none wide:flex-col wide:overflow-auto wide:py-3" aria-label="Bereiche">
      <button v-for="[key, label] in TABS" :key="key" :aria-current="tab === key ? 'true' : undefined"
        class="rounded-none border-0 border-b-3 border-transparent bg-transparent py-[9px] text-left whitespace-nowrap text-quiet focus-visible:-outline-offset-2 enabled:hover:border-transparent enabled:hover:text-text aria-[current]:border-accent! aria-[current]:bg-panel aria-[current]:text-text wide:border-b-0 wide:border-l-3 wide:pr-2 wide:pl-[17px] wide:whitespace-normal"
        @click="tab = key">
        {{ label }}
        <span v-if="key === 'ai' && generating" class="ml-2 inline-block size-2 rounded-full bg-accent" title="Effekte entstehen" />
      </button>
    </nav>
    <section class="order-4 overflow-y-auto bg-panel p-5 [scrollbar-gutter:stable] wide:order-none" :aria-label="TABS.find(([key]) => key === tab)![1]">
      <ProblemText :text="problem" />
      <template v-for="[key] in TABS" :key="key">
        <!-- The server reads the project again at the end of an export, so it must not change meanwhile. -->
        <fieldset v-if="shown(key)" v-show="key === tab" class="min-w-0" :disabled="exporting && key !== 'export'">
          <MediaPanel v-if="key === 'media'" :song-state="songState" />
          <EffectPanel v-else-if="key === 'effect'" @create="tab = 'ai'" />
          <AiPanel v-else-if="key === 'ai'" :generator="generator" :has-song="!!song" />
          <VisualizerPanel v-else-if="key === 'visualizer'" />
          <TitlePanel v-else-if="key === 'title'" />
          <LyricsPanel v-else-if="key === 'lyrics'" :lines="lines" :synced="synced" :audio="audio" :duration="song?.info.duration ?? 0" @seek="seek" />
          <MasteringPanel v-else-if="key === 'mastering'" v-model:report="mastered" :listen-mastered="listenMastered" @listen="listen" />
          <ExportPanel v-else v-model:exporting="exporting" :song="song" @play="pause" />
        </fieldset>
      </template>
    </section>
    <StageView class="order-1 wide:order-none" :lines="lines" :song="song" :audio="audio" :paused="exporting" />
    <TimelineBar class="order-2 wide:order-none wide:col-span-3" :audio="audio" :song="song" :lines="lines" :offset="project.lyrics.offset" :disabled="exporting" @seek="seek" />
    <audio ref="audio" preload="auto" :src="audioUrl" @loadedmetadata="resume" />
  </div>
</template>
