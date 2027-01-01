<script setup lang="ts">
import { computed, onMounted, shallowRef } from 'vue';
import { api } from '../api';
import { plainLyrics } from '../publishing';
import { dollars, type AiStatus } from './ai';
import { CheckField, FieldRow, ProblemText, TextField } from './fields';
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

const words = computed(() => plainLyrics(project.lyrics.text));
/** What is sent; the lyrics only if that is switched on. */
const notes = computed(() => {
  const { artist, style, about, language, from_lyrics } = publishing;
  return { title: project.title, artist, style, about, language, lyrics: from_lyrics ? words.value : '' };
});
const ready = computed(() => {
  const { style, about, lyrics, language } = notes.value;
  return status.value?.ready && language.trim() && [style, about, lyrics].some((text) => text.trim());
});
const write = () => {
  const { title, description, tags, hashtags } = publishing.youtube;
  if ((title || description || tags || hashtags) && !confirm('Replace the title, description, hashtags and tags with new ones?')) return;
  run(async () => {
    writing.value = true;
    try {
      const texts = await api.post<object>('/api/ai/publishing/youtube', notes.value);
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
      <FieldRow v-slot="{ id }" label="Style of the music" hint="Genre, mood, instruments and voice. A style prompt from a music generator works too.">
        <textarea :id="id" v-model="publishing.style" rows="3" maxlength="2000" placeholder="Melancholic synth-pop, warm pads, slow beat, female voice" />
      </FieldRow>
      <CheckField v-model="publishing.from_lyrics" label="Use the lyrics" :disabled="!words"
        :hint="words ? `The AI reads what the song is about. The lyrics are then sent to ${status?.provider ?? 'the provider'}.` : 'Add them in the section Lyrics first.'" />
      <FieldRow v-slot="{ id }" label="Notes about the song" hint="Optional if you use the lyrics or describe the style. For example the story behind it and who was involved.">
        <textarea :id="id" v-model="publishing.about" rows="4" maxlength="4000" placeholder="About driving home at night after a breakup. Written and sung by me." />
      </FieldRow>
      <TextField v-model="publishing.language" label="Language of the texts" list="text-languages" :maxlength="40" />
      <datalist id="text-languages"><option v-for="language in LANGUAGES" :key="language" :value="language" /></datalist>
      <button class="btn-primary" :disabled="busy || !ready">{{ writing ? 'Writing …' : 'Write texts with AI' }}</button>
    </form>
    <p v-if="writing" class="note" role="status">The AI is writing title, description and tags …</p>
    <ProblemText v-if="status && !status.ready" :text="status.message">{{ ' ' }}<a href="#/admin">Set up access</a></ProblemText>
    <ProblemText :text="problem" />
    <p v-if="status" class="note">
      The project title and the fields above are sent to {{ status.provider }}, {{ notes.lyrics ? 'together with the lyrics, but never the song itself' : 'not the song or its lyrics' }}. {{ dollars(status.spent) }} of {{ dollars(status.limit) }} used this month.
    </p>
    <FieldRow v-slot="{ id }" label="Your links" hint="Added below every description, for example to your channel or streaming services. Saved in project profiles.">
      <textarea :id="id" v-model="publishing.links" rows="3" maxlength="2000" placeholder="Spotify: https://…" />
    </FieldRow>
    <YouTubeFields />
  </div>
</template>
