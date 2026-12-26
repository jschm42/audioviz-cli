<script setup lang="ts">
defineProps<{ label: string; hint?: string; disabled?: boolean }>();
const model = defineModel<boolean>({ required: true });
</script>

<template>
  <label class="flex items-start gap-[9px]">
    <input v-model="model" type="checkbox" :disabled="disabled" />
    <span>{{ label }}<small v-if="hint">{{ hint }}</small></span>
  </label>
</template>
