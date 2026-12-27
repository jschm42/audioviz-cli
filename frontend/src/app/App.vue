<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue';
import AdminPage from './AdminPage.vue';
import AppFooter from './AppFooter.vue';
import BrandLogo from './BrandLogo.vue';
import EditorPage from './EditorPage.vue';
import FfmpegSetup from './FfmpegSetup.vue';
import LibraryPage from './LibraryPage.vue';
import ProjectsPage from './ProjectsPage.vue';
import SettingsPage from './SettingsPage.vue';

const PAGES = [
  { route: '', label: 'Projects', page: ProjectsPage },
  { route: '/effects', label: 'Effects', page: LibraryPage },
  { route: '/settings', label: 'Settings', page: SettingsPage },
  { route: '/admin', label: 'Admin', page: AdminPage },
];

const route = ref(location.hash.slice(1));
const update = () => { route.value = location.hash.slice(1); };
addEventListener('hashchange', update);
onUnmounted(() => removeEventListener('hashchange', update));

const project = computed(() => route.value.match(/^\/project\/([\w-]+)$/)?.[1]);
const current = computed(() => PAGES.find((entry) => entry.route === route.value) ?? PAGES[0]);
// Pages load again after the setup, because what they show may have failed or changed.
const setups = ref(0);
</script>

<template>
  <EditorPage v-if="project" :id="project" :key="`${project}-${setups}`" />
  <div v-else class="flex min-h-screen flex-col">
    <header class="topbar">
      <BrandLogo />
      <nav class="flex gap-[18px]">
        <a v-for="{ route: target, label } in PAGES" :key="target" class="topbar-link" :href="`#${target}`"
          :aria-current="target === current.route ? 'page' : undefined">{{ label }}</a>
      </nav>
    </header>
    <component :is="current.page" :key="setups" class="w-full" />
    <AppFooter />
  </div>
  <FfmpegSetup @done="setups++" />
</template>
