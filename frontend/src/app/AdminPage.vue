<script setup lang="ts">
import { onMounted, ref, shallowRef, watch } from 'vue';
import { api } from '../api';
import { dollars, type AiStatus } from './ai';
import { ProblemText } from './fields';
import ProviderCard from './ProviderCard.vue';
import { EMPTY_SETUP, PROVIDERS_URL, type Overview, type Setup } from './providers';
import SetupForm from './SetupForm.vue';
import { useAction } from './useAction';

const overview = shallowRef<Overview | null>(null);
const status = shallowRef<AiStatus | null>(null);
const adding = ref(false);
const { problem, run } = useAction();
onMounted(() => run(async () => { overview.value = await api.get('/api/admin'); }));

watch(overview, async (_, __, onCleanup) => {
  let current = true;
  onCleanup(() => { current = false; });
  status.value = null;
  const answer = await api.get<AiStatus>('/api/ai').catch(() => null);
  if (current) status.value = answer;
});
const add = async (setup: Setup) => {
  overview.value = await api.post<Overview>(PROVIDERS_URL, setup);
  adding.value = false;
};
</script>

<template>
  <main class="page-narrow">
    <h1>Admin</h1>
    <ProblemText :text="problem" />
    <template v-if="overview">
      <section class="stack">
        <h2>Wer schreibt die Effekte?</h2>
        <div role="status" class="wrap-anywhere whitespace-pre-wrap" :class="{ 'text-alarm': status && !status.ready }">{{
          !status ? 'Verbindung wird geprüft …' : status.ready ? `${status.provider} ist bereit, Modell ${status.model}.` : status.message
        }}</div>
        <p v-if="status" class="note">
          Diesen Monat {{ dollars(status.spent) }} von {{ dollars(status.limit) }} verbraucht. Die Grenze steht unter <a href="#/einstellungen">Einstellungen</a>.
        </p>
      </section>
      <ul class="grid gap-6">
        <ProviderCard v-for="provider in overview.providers" :key="provider.id" :provider="provider" :active="provider.id === overview.active"
          @change="(changed) => { overview = changed; }" />
      </ul>
      <section v-if="adding" class="stack">
        <h2>Neuer Endpunkt</h2>
        <SetupForm :start="EMPTY_SETUP" button="Endpunkt anlegen" :save="add" @cancel="adding = false" />
      </section>
      <div v-else class="actions"><button @click="adding = true">OpenAI-kompatiblen Endpunkt hinzufügen</button></div>
      <p class="note wrap-anywhere">
        Die Schlüssel stehen unverschlüsselt in {{ overview.envPath }}. Du kannst die Datei auch selbst bearbeiten, Änderungen gelten sofort.
        Diese Seite zeigt gespeicherte Schlüssel nie an.
      </p>
    </template>
  </main>
</template>
