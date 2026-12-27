<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { api } from '../api';

/** Files from the folder named in the settings. */
const { kind } = defineProps<{ kind: 'background' | 'image' | 'font'; label: string; disabled: boolean }>();
const emit = defineEmits<{ choose: [name: string] }>();

const names = ref<string[]>([]);
onMounted(async () => { names.value = await api.get<string[]>(`/api/shared/${kind}`).catch(() => []); });

const choose = (event: Event) => {
  const select = event.target as HTMLSelectElement;
  const name = select.value;
  select.value = '';
  emit('choose', name);
};
</script>

<template>
  <select v-if="names.length" :disabled="disabled" :aria-label="label" @change="choose">
    <option value="">From the folder in the settings …</option>
    <option v-for="name in names" :key="name">{{ name }}</option>
  </select>
</template>
