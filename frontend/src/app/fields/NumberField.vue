<script setup lang="ts">
import FieldRow from './FieldRow.vue';
import NumberInput from './NumberInput.vue';

defineProps<{ label: string; min: number; max: number; step?: number; hint?: string }>();
const model = defineModel<number>({ required: true });
</script>

<template>
  <FieldRow v-slot="{ id }" :label="label" :hint="hint">
    <NumberInput :id="id" v-model="model" :min="min" :max="max" :step="step" />
  </FieldRow>
</template>
