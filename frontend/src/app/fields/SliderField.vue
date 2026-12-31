<script setup lang="ts">
import { computed } from 'vue';
import { withoutNoise } from '../../numbers';
import FieldRow from './FieldRow.vue';
import NumberInput from './NumberInput.vue';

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
const factor = computed(() => (percent ? 100 : 1));
const show = (value: number) => withoutNoise(value * factor.value, size.value * factor.value);
const typed = computed({
  get: () => show(model.value),
  set: (value) => { model.value = value / factor.value; },
});
</script>

<template>
  <FieldRow :label="label" :hint="hint">
    <template #value>
      <NumberInput v-model="typed" class="w-15 px-1.5 py-0.5 text-right tabular-nums [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none"
        :aria-label="`${label}, type a value`" :min="show(min)" :max="show(max)" :step="show(size)" />
      <span v-if="percent || unit" class="min-w-3.5 text-quiet">{{ percent ? '%' : unit }}</span>
    </template>
    <template #default="{ id }">
      <input :id="id" type="range" :min="min" :max="max" :step="size" :value="model"
        @input="model = ($event.target as HTMLInputElement).valueAsNumber" />
    </template>
  </FieldRow>
</template>
