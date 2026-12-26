<script setup lang="ts">
import type { Effect } from '../effects';

/** The picture of an effect, or its colours if there is none. */
defineProps<{ effect: Effect; thumbnail?: string }>();
</script>

<template>
  <img v-if="thumbnail" :src="`data:image/jpeg;base64,${thumbnail}`" alt="" />
  <span v-else class="flex size-full">
    <i v-for="(color, i) in effect.palette" :key="i" class="flex-1" :style="{ background: color }" />
  </span>
</template>
