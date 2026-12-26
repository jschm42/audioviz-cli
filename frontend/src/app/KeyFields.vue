<script setup lang="ts">
import { ref } from 'vue';
import type { Provider } from './providers';

defineProps<{ provider: Provider; busy: boolean }>();
const emit = defineEmits<{ store: [key: string]; forget: [] }>();

const key = ref('');
const store = () => {
  emit('store', key.value.trim());
  key.value = '';
};
</script>

<template>
  <div v-if="provider.key_source === 'file'" class="actions">
    <span>{{ provider.env_name }} ist gespeichert.</span>
    <button :disabled="busy" @click="emit('forget')">Schlüssel löschen</button>
  </div>
  <form v-else class="stack" @submit.prevent="store">
    <div class="inline-form">
      <input v-model="key" type="password" autocomplete="off" :placeholder="provider.env_name" :aria-label="`Schlüssel für ${provider.name}`" />
      <button :disabled="busy || !key.trim()">Schlüssel speichern</button>
    </div>
    <small v-if="provider.key_source === 'environment'">Zurzeit gilt {{ provider.env_name }} aus der Umgebung dieses Rechners.</small>
    <small v-else-if="!provider.fixed">Server auf dem eigenen Rechner brauchen meist keinen Schlüssel.</small>
  </form>
</template>
