<script setup lang="ts">
import FieldRow from './FieldRow.vue';

const { type = 'text' } = defineProps<{
  label: string;
  hint?: string;
  placeholder?: string;
  list?: string;
  type?: 'text' | 'password';
  minlength?: number;
  maxlength?: number;
  required?: boolean;
  autocomplete?: string;
  autocapitalize?: string;
}>();
const model = defineModel<string>({ required: true });
</script>

<template>
  <FieldRow v-slot="{ id }" :label="label" :hint="hint">
    <input :id="id" v-model="model" :type="type" :placeholder="placeholder" :list="list" :minlength="minlength" :maxlength="maxlength"
      :required="required" :autocomplete="autocomplete" :autocapitalize="autocapitalize" />
  </FieldRow>
</template>
