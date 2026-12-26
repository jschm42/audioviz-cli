<script setup lang="ts" generic="T extends string | number">
import FieldRow from './FieldRow.vue';

defineProps<{ label: string; options: readonly (readonly [T, string])[]; hint?: string }>();
const model = defineModel<T>({ required: true });
</script>

<template>
  <FieldRow v-slot="{ id }" :label="label" :hint="hint">
    <select :id="id" v-model="model">
      <option v-for="[key, text] in options" :key="key" :value="key">{{ text }}</option>
    </select>
  </FieldRow>
</template>
