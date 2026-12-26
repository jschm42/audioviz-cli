<script setup lang="ts">
import { ref } from 'vue';
import FieldRow from './FieldRow.vue';

/** Reports only valid numbers, so half typed values never reach the project. */
const { min, max, step = 1 } = defineProps<{ label: string; min: number; max: number; step?: number; hint?: string }>();
const model = defineModel<number>({ required: true });

const draft = ref<string | null>(null);
const valid = (text: string) => {
  const number = Number(text);
  return text !== '' && number >= min && number <= max && (step !== 2 || number % 2 === 0);
};
const type = (event: Event) => {
  const text = (event.target as HTMLInputElement).value;
  draft.value = text;
  if (valid(text)) model.value = Number(text);
};
</script>

<template>
  <FieldRow v-slot="{ id }" :label="label" :hint="hint">
    <input :id="id" type="number" :min="min" :max="max" :step="step" :value="draft ?? model"
      :aria-invalid="draft !== null && !valid(draft)" @input="type" @blur="draft = null" />
  </FieldRow>
</template>
