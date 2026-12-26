<script setup lang="ts">
import FieldRow from './FieldRow.vue';

defineProps<{ label: string }>();
const model = defineModel<string>({ required: true });
</script>

<template>
  <FieldRow v-slot="{ id }" :label="label" :value="model">
    <input :id="id" v-model="model" type="color" />
  </FieldRow>
</template>
