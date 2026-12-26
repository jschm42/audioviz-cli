<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue';
import { api } from '../api';
import { ProblemText } from './fields';
import KeyFields from './KeyFields.vue';
import { PROVIDERS_URL, setupOf, type Overview, type Provider, type Setup } from './providers';
import SetupForm from './SetupForm.vue';
import { useAction } from './useAction';

const { provider, active } = defineProps<{ provider: Provider; active: boolean }>();
const emit = defineEmits<{ change: [overview: Overview] }>();

const ABOUT: Record<string, string> = {
  anthropic: 'Direkt bei Anthropic. Ohne Schlüssel gilt die Anmeldung mit „ant auth login“.',
  openrouter: 'Ein Schlüssel für Modelle vieler Hersteller. Abgerechnet wird, was OpenRouter meldet.',
};

const url = computed(() => `${PROVIDERS_URL}/${provider.id}`);
const editing = ref(false);
const check = shallowRef<{ ready: boolean; message: string } | null>(null);
const { busy, problem, run } = useAction();

const act = (work: () => Promise<Overview>) => run(async () => {
  check.value = null;
  emit('change', await work());
});
const activate = () => { if (!active) act(() => api.put('/api/admin/active', { id: provider.id })); };
const save = async (setup: Setup) => {
  emit('change', await api.put<Overview>(url.value, setup));
  check.value = null;
  editing.value = false;
};
const storeKey = (key: string) => act(() => api.put(`${url.value}/key`, { key }));
const forgetKey = () => {
  if (confirm(`Schlüssel ${provider.env_name} aus der .env löschen?`)) act(() => api.remove(`${url.value}/key`));
};
const testConnection = () => run(async () => {
  check.value = null;
  check.value = await api.get(`${url.value}/check`);
});
const remove = () => {
  if (confirm(`„${provider.name}“ entfernen? Der Schlüssel ${provider.env_name} wird dabei aus der .env gelöscht.`)) act(() => api.remove(url.value));
};
</script>

<template>
  <li class="stack gap-2.5 border-t border-line pt-[18px]">
    <label class="flex items-start gap-[9px]">
      <!-- Only the server's answer moves the dot, so a refused change is not shown as done. -->
      <input type="radio" name="provider" :checked="active" :disabled="busy" @click.prevent="activate" />
      <strong>{{ provider.name }}</strong>
    </label>
    <p class="note wrap-anywhere">{{ ABOUT[provider.id] ?? provider.base_url }}</p>
    <SetupForm v-if="editing" :start="setupOf(provider)" :models-url="`${url}/models`" :only-model="provider.fixed" button="Speichern"
      :save="save" @cancel="editing = false" />
    <p v-else class="wrap-anywhere">{{ provider.model ? `Modell: ${provider.model}` : 'Noch kein Modell gewählt.' }}</p>
    <KeyFields :provider="provider" :busy="busy" @store="storeKey" @forget="forgetKey" />
    <div class="actions">
      <button v-if="provider.id !== 'anthropic' && !editing" :disabled="busy" @click="editing = true">{{ provider.fixed ? 'Modell wählen' : 'Bearbeiten' }}</button>
      <button :disabled="busy" @click="testConnection">Verbindung prüfen</button>
      <button v-if="!provider.fixed" :disabled="busy" @click="remove">Entfernen</button>
    </div>
    <p v-if="check?.ready" role="status">Verbindung steht.</p>
    <ProblemText v-else :text="check?.message" />
    <ProblemText :text="problem" />
  </li>
</template>
