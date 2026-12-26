<script setup lang="ts">
defineProps<{ title: string; open?: boolean }>();
</script>

<template>
  <details class="border-t border-line pt-3" :open="open">
    <summary class="font-semibold">{{ title }}</summary>
    <div class="stack pt-3.5"><slot /></div>
  </details>
</template>
