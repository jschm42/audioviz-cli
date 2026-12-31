<script setup lang="ts">
import { onMounted, ref, shallowRef, watch } from 'vue';
import { api } from '../api';
import { dollars, type AiStatus } from './ai';
import { ProblemText } from './fields';
import ProviderCard from './ProviderCard.vue';
import { EMPTY_SETUP, PROVIDERS_URL, type Overview, type Setup } from './providers';
import { session } from './session';
import SetupForm from './SetupForm.vue';
import { useAction } from './useAction';
import UserList from './UserList.vue';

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
        <h2>Who writes the effects?</h2>
        <div role="status" class="wrap-anywhere whitespace-pre-wrap" :class="{ 'text-alarm': status && !status.ready }">{{
          !status ? 'Checking the connection …' : status.ready ? `${status.provider} is ready, model ${status.model}.` : status.message
        }}</div>
        <p v-if="status" class="note">
          {{ dollars(status.spent) }} of {{ dollars(status.limit) }} used this month. You can change the limit in the <a href="#/settings">settings</a>.
        </p>
      </section>
      <ul class="grid gap-6">
        <ProviderCard v-for="provider in overview.providers" :key="provider.id" :provider="provider" :active="provider.id === overview.active"
          @change="(changed) => { overview = changed; }" />
      </ul>
      <section v-if="adding" class="stack">
        <h2>New endpoint</h2>
        <SetupForm :start="EMPTY_SETUP" button="Create endpoint" :save="add" @cancel="adding = false" />
      </section>
      <div v-else class="actions"><button @click="adding = true">Add an OpenAI-compatible endpoint</button></div>
      <p class="note wrap-anywhere">
        The keys are stored unencrypted in {{ overview.envPath }}. You can also edit the file yourself, changes apply immediately.
        This page never shows stored keys.
      </p>
    </template>
    <UserList v-if="session?.required" />
  </main>
</template>
