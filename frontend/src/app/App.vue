<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue';
import AdminPage from './AdminPage.vue';
import EditorPage from './EditorPage.vue';
import LibraryPage from './LibraryPage.vue';
import ProjectsPage from './ProjectsPage.vue';
import SettingsPage from './SettingsPage.vue';

const PAGES = [
  { route: '', label: 'Projekte', page: ProjectsPage },
  { route: '/effekte', label: 'Effekte', page: LibraryPage },
  { route: '/einstellungen', label: 'Einstellungen', page: SettingsPage },
  { route: '/admin', label: 'Admin', page: AdminPage },
];

const route = ref(location.hash.slice(1));
const update = () => { route.value = location.hash.slice(1); };
addEventListener('hashchange', update);
onUnmounted(() => removeEventListener('hashchange', update));

const project = computed(() => route.value.match(/^\/projekt\/([\w-]+)$/)?.[1]);
const current = computed(() => PAGES.find((entry) => entry.route === route.value) ?? PAGES[0]);
</script>

<template>
  <EditorPage v-if="project" :id="project" :key="project" />
  <div v-else>
    <header class="topbar">
      <strong class="flex items-center gap-2.5 text-[1.1rem]"><img class="size-8" src="/logo.svg" alt="" />ClipWeaver</strong>
      <nav class="flex gap-[18px]">
        <a v-for="{ route: target, label } in PAGES" :key="target" class="topbar-link" :href="`#${target}`"
          :aria-current="target === current.route ? 'page' : undefined">{{ label }}</a>
      </nav>
    </header>
    <component :is="current.page" />
  </div>
</template>
