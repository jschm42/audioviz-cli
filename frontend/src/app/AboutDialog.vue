<script setup lang="ts">
import { onMounted, useTemplateRef } from 'vue';
import { bundledFonts, bundledPackages, type Package } from './licenses';
import PackageList from './PackageList.vue';

defineProps<{ version: string; copyright: string; packages: Package[] }>();
const emit = defineEmits<{ close: [] }>();

const PROGRAMS: Package[] = [
  { name: 'FFmpeg', version: '', license: 'LGPL or GPL, depending on the build', url: 'https://ffmpeg.org/' },
  { name: 'Whisper', version: 'speech recognition models by OpenAI', license: 'MIT', url: 'https://github.com/openai/whisper' },
];

const dialog = useTemplateRef<HTMLDialogElement>('dialog');
onMounted(() => dialog.value?.showModal());
</script>

<template>
  <dialog ref="dialog" class="m-auto max-h-[85vh] w-[min(640px,calc(100vw-2rem))] overflow-y-auto rounded-sm border border-line bg-panel p-6 text-text backdrop:bg-black/60"
    aria-labelledby="about-title" @close="emit('close')">
    <div class="grid gap-6">
      <header class="flex items-center gap-4">
        <img class="size-12" src="/logo.svg" alt="" />
        <div class="flex-1">
          <h2 id="about-title">About ClipWeaver</h2>
          <p v-if="version" class="text-quiet">Version {{ version }}</p>
        </div>
        <button autofocus @click="dialog?.close()">Close</button>
      </header>
      <div class="grid gap-2">
        <p>ClipWeaver turns a song into a music video.</p>
        <p>{{ copyright }}. Released under the <a href="https://github.com/jschm42/clipweaver/blob/main/LICENSE" target="_blank" rel="noreferrer">MIT License</a>.</p>
        <p><a href="https://github.com/jschm42/clipweaver" target="_blank" rel="noreferrer">Source code on GitHub</a></p>
      </div>
      <section class="grid gap-5">
        <div class="grid gap-1">
          <h2>Acknowledgements</h2>
          <p class="text-quiet">ClipWeaver builds on the work of these projects, and of those they use in turn. Thank you!</p>
        </div>
        <PackageList title="In the browser" :packages="bundledPackages" />
        <PackageList title="Fonts" :packages="bundledFonts" />
        <PackageList v-if="packages.length" title="On the server" :packages="packages" />
        <PackageList title="Programs and models" :packages="PROGRAMS" />
      </section>
    </div>
  </dialog>
</template>
