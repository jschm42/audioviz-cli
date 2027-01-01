<script setup lang="ts">
import { computed, onMounted, shallowRef } from 'vue';
import { api } from '../api';
import { dollars, type AiStatus } from './ai';
import { FieldRow, ProblemText, TextField } from './fields';
import { useAction } from './useAction';
import { useOpenProject } from './useProject';
import YouTubeFields from './YouTubeFields.vue';

/** Title, description and tags for the platforms on which the video is published. */
const writing = defineModel<boolean>('writing', { required: true });

const LANGUAGES = ['English', 'German', 'French', 'Spanish', 'Italian', 'Portuguese'];
const { project } = useOpenProject();
const { publishing } = project;
const status = shallowRef<AiStatus | null>(null);
const { busy, problem, run } = useAction();
const loadStatus = async () => { status.value = await api.get<AiStatus>('/api/ai'); };
onMounted(() => run(loadStatus));

const ready = computed(() => status.value?.ready && publishing.about.trim().length >= 3 && publishing.language.trim());
const write = () => {
  const { title, description, tags, hashtags } = publishing.youtube;
  if ((title || description || tags || hashtags) && !confirm('Replace the title, description, hashtags and tags with new ones?')) return;
  run(async () => {
    writing.value = true;
    try {
      const { artist, about, language } = publishing;
      const texts = await api.post<object>('/api/ai/publishing/youtube', { title: project.title, artist, about, language });
      Object.assign(publishing.youtube, texts);
    } finally {
      writing.value = false;
    }
    await loadStatus();
  });
};
</script>

<template>
  <div class="stack">
    <p class="note">Title, description and tags to copy when you upload the video. Type them yourself or let the AI write them.</p>
    <form class="stack" @submit.prevent="write">
      <TextField v-model="publishing.artist" label="Artist" :maxlength="200" />
      <FieldRow v-slot="{ id }" label="What is the song about?" hint="Genre, mood, theme, and who was involved. The AI only uses what you write here.">
        <textarea :id="id" v-model="publishing.about" rows="5" maxlength="4000" placeholder="Melancholic synth-pop about driving home at night after a breakup. Written and sung by me." />
      </FieldRow>
      <TextField v-model="publishing.language" label="Language of the texts" list="text-languages" :maxlength="40" />
      <datalist id="text-languages"><option v-for="language in LANGUAGES" :key="language" :value="language" /></datalist>
      <button class="btn-primary" :disabled="busy || !ready">{{ writing ? 'Writing …' : 'Write texts with AI' }}</button>
    </form>
    <p v-if="writing" class="note" role="status">The AI is writing title, description and tags …</p>
    <ProblemText v-if="status && !status.ready" :text="status.message">{{ ' ' }}<a href="#/admin">Set up access</a></ProblemText>
    <ProblemText :text="problem" />
    <p v-if="status" class="note">
      The project title and the fields above are sent to {{ status.provider }}, never the song or its lyrics. {{ dollars(status.spent) }} of {{ dollars(status.limit) }} used this month.
    </p>
    <FieldRow v-slot="{ id }" label="Your links" hint="Added below every description, for example to your channel or streaming services. Saved in project profiles.">
      <textarea :id="id" v-model="publishing.links" rows="3" maxlength="2000" placeholder="Spotify: https://…" />
    </FieldRow>
    <YouTubeFields />
  </div>
</template>
