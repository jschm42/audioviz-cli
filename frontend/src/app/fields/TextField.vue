<script setup lang="ts">
import FieldRow from './FieldRow.vue';

defineProps<{ label: string; hint?: string; placeholder?: string; list?: string; maxlength?: number }>();
const model = defineModel<string>({ required: true });
</script>

<template>
  <FieldRow v-slot="{ id }" :label="label" :hint="hint">
    <input :id="id" v-model="model" type="text" :placeholder="placeholder" :list="list" :maxlength="maxlength" />
  </FieldRow>
</template>
