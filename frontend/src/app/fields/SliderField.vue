<script setup lang="ts">
import { computed } from 'vue';
import FieldRow from './FieldRow.vue';

const { min, max, step, unit = '', percent } = defineProps<{
  label: string;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  hint?: string;
  /** Shows 0..1 as percent. */
  percent?: boolean;
}>();
const model = defineModel<number>({ required: true });

const size = computed(() => step ?? (max - min) / 100);
const shown = computed(() => {
  if (percent) return `${Math.round(model.value * 100)}%`;
  const maximumFractionDigits = size.value < 0.1 ? 2 : size.value < 1 ? 1 : 0;
  return `${model.value.toLocaleString('en', { maximumFractionDigits })}${unit === '%' ? unit : unit && ` ${unit}`}`;
});
</script>

<template>
  <FieldRow v-slot="{ id }" :label="label" :hint="hint" :value="shown">
    <input :id="id" type="range" :min="min" :max="max" :step="size" :value="model"
      @input="model = ($event.target as HTMLInputElement).valueAsNumber" />
  </FieldRow>
</template>
