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
    <span>{{ provider.env_name }} is stored.</span>
    <button :disabled="busy" @click="emit('forget')">Delete key</button>
  </div>
  <form v-else class="stack" @submit.prevent="store">
    <div class="inline-form">
      <input v-model="key" type="password" autocomplete="off" :placeholder="provider.env_name" :aria-label="`Key for ${provider.name}`" />
      <button :disabled="busy || !key.trim()">Save key</button>
    </div>
    <small v-if="provider.key_source === 'environment'">Currently {{ provider.env_name }} from the environment of this computer is used.</small>
    <small v-else-if="!provider.fixed">Servers on your own computer usually need no key.</small>
  </form>
</template>
