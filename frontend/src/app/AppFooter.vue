<script setup lang="ts">
import { defineAsyncComponent, onMounted, ref, shallowRef } from 'vue';
import { api } from '../api';
import type { Package } from './licenses';

/** Mirrors About in clipweaver/studio/about.py. */
interface About {
  version: string;
  packages: Package[];
}

const COPYRIGHT = '© 2025 Jean Schmitz';
// Loaded when it is opened, because the license texts are long.
const AboutDialog = defineAsyncComponent(() => import('./AboutDialog.vue'));

const about = shallowRef<About>({ version: '', packages: [] });
const open = ref(false);
// The footer also works without an answer, the page itself reports that the server is away.
onMounted(async () => { about.value = await api.get<About>('/api/about').catch(() => about.value); });
</script>

<template>
  <footer class="note mt-auto flex flex-wrap items-center justify-center gap-x-4 gap-y-1 border-t border-line px-5 py-3">
    <span>{{ COPYRIGHT }}</span>
    <span v-if="about.version">ClipWeaver {{ about.version }}</span>
    <button class="border-0 bg-transparent p-0 text-accent underline" aria-haspopup="dialog" @click="open = true">About</button>
    <AboutDialog v-if="open" v-bind="about" :copyright="COPYRIGHT" @close="open = false" />
  </footer>
</template>
