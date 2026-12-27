<script setup lang="ts">
/** `compact` leaves the name out in narrow windows. */
defineProps<{ compact?: boolean }>();
</script>

<template>
  <a class="flex shrink-0 items-center gap-2.5 text-[1.1rem] font-bold text-text no-underline" href="#">
    <img class="size-8" src="/logo.svg" alt="" />
    <span :class="{ 'sr-only wide:not-sr-only': compact }">ClipWeaver</span>
  </a>
</template>
