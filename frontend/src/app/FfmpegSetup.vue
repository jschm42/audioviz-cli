<script setup lang="ts">
import { nextTick, onMounted, ref, shallowRef, useTemplateRef } from 'vue';
import { api } from '../api';
import { ProblemText, TextField } from './fields';
import { SETTINGS_URL, type Settings } from './settings';
import { useAction } from './useAction';

const emit = defineEmits<{ done: [] }>();

const INSTALL = [
  { system: 'Windows', command: 'winget install Gyan.FFmpeg' },
  { system: 'macOS', command: 'brew install ffmpeg' },
  { system: 'Debian, Ubuntu', command: 'sudo apt install ffmpeg' },
];

const dialog = useTemplateRef<HTMLDialogElement>('dialog');
const settings = shallowRef<Settings | null>(null);
const ffmpeg = ref('');
const ffprobe = ref('');
const { busy, problem, run } = useAction();

// The page behind it reports that the server is away.
onMounted(async () => {
  const loaded = await api.get<Settings>(SETTINGS_URL).catch(() => null);
  if (!loaded || loaded.ffmpegFound) return;
  settings.value = loaded;
  ffmpeg.value = loaded.values.ffmpeg;
  ffprobe.value = loaded.values.ffprobe;
  // The form has to be there first, else the dialog cannot focus anything in it.
  await nextTick();
  dialog.value?.showModal();
});

const check = () => run(async () => {
  // Loaded again, because the settings may have changed in another tab.
  const { values } = await api.get<Settings>(SETTINGS_URL);
  const saved = await api.put<Settings>(SETTINGS_URL, { ...values, ffmpeg: ffmpeg.value, ffprobe: ffprobe.value });
  if (!saved.ffmpegFound) {
    throw new Error(saved.values.ffmpeg
      ? 'This file is not a program that can be started. Enter the path of FFmpeg itself.'
      : 'FFmpeg is still not on the search path. If you have just installed it, restart the studio in a new terminal, or enter its path.');
  }
  dialog.value?.close();
  emit('done');
});
</script>

<template>
  <dialog ref="dialog" class="m-auto max-h-[85vh] w-[min(560px,calc(100vw-2rem))] overflow-y-auto rounded-sm border border-line bg-panel p-6 text-text backdrop:bg-black/60"
    aria-labelledby="ffmpeg-title">
    <form v-if="settings" class="stack" @submit.prevent="check">
      <h2 id="ffmpeg-title">Set up FFmpeg</h2>
      <p>ClipWeaver needs the free program FFmpeg to analyze songs and export videos, but could not find it.</p>
      <section class="grid gap-2">
        <h3 class="font-semibold">Not installed yet?</h3>
        <p>Run the command for your system in a terminal, or download FFmpeg from <a href="https://ffmpeg.org/download.html" target="_blank" rel="noreferrer">ffmpeg.org</a>.</p>
        <dl class="grid gap-x-4 gap-y-1 tablet:grid-cols-[auto_1fr]">
          <template v-for="{ system, command } in INSTALL" :key="system">
            <dt class="text-quiet">{{ system }}</dt>
            <dd><code class="wrap-anywhere select-all">{{ command }}</code></dd>
          </template>
        </dl>
      </section>
      <TextField v-model="ffmpeg" label="Path of FFmpeg" placeholder="ffmpeg"
        hint="For example C:\ffmpeg\bin\ffmpeg.exe. Leave empty if FFmpeg is on the search path." />
      <TextField v-model="ffprobe" label="Path of FFprobe" placeholder="ffprobe"
        hint="Comes with FFmpeg, in the same folder. Only the command line needs it." />
      <ProblemText :text="problem" />
      <div class="actions">
        <button class="btn-primary" :disabled="busy">Save and check</button>
        <button type="button" @click="dialog?.close()">Later</button>
      </div>
    </form>
  </dialog>
</template>
