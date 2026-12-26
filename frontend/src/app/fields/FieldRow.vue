<script setup lang="ts">
import { useId } from 'vue';

defineProps<{ label: string; hint?: string; value?: string }>();
const id = useId();
</script>

<template>
  <div class="grid min-w-0 grid-cols-[1fr_auto] gap-x-2 gap-y-0.5 [&>:not(label,output)]:col-span-full">
    <label :for="id" class="min-w-0">{{ label }}</label>
    <output v-if="value !== undefined" :for="id" class="text-quiet tabular-nums">{{ value }}</output>
    <slot :id="id" />
    <small v-if="hint">{{ hint }}</small>
  </div>
</template>
