<script setup lang="ts">
defineProps<{ text?: string | null }>();
</script>

<template>
  <p v-if="text" class="wrap-anywhere whitespace-pre-wrap text-alarm" role="alert">{{ text }}<slot /></p>
</template>
