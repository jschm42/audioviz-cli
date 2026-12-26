<script setup lang="ts">
import type { Package } from './licenses';

defineProps<{ title: string; packages: Package[] }>();
</script>

<template>
  <section class="grid gap-2">
    <h3 class="font-semibold">{{ title }}</h3>
    <ul class="grid gap-2">
      <li v-for="entry in packages" :key="entry.name" class="border-t border-line pt-2">
        <div class="flex flex-wrap justify-between gap-x-4">
          <span><a :href="entry.url" target="_blank" rel="noreferrer">{{ entry.name }}</a> {{ entry.version }}</span>
          <span class="text-quiet">{{ entry.license }}</span>
        </div>
        <details v-if="entry.text" class="note">
          <summary>License text</summary>
          <p class="mt-2 max-h-60 overflow-y-auto bg-ground p-3 wrap-anywhere whitespace-pre-wrap" tabindex="0">{{ entry.text }}</p>
        </details>
      </li>
    </ul>
  </section>
</template>
