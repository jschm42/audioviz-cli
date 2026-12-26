<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue';
import { api } from '../api';
import { dollars, type AiStatus } from './ai';
import { CheckField, FieldRow, ProblemText, SelectField } from './fields';
import { messageOf } from './useAction';
import type { Generator } from './useGenerator';
import { plain, useOpenProject } from './useProject';
import VariantCard from './VariantCard.vue';

const { generator, hasSong } = defineProps<{ generator: Generator; hasSong: boolean }>();
const { running, variants, problem: failure, start, cancel } = generator;

const { project } = useOpenProject();
const status = shallowRef<AiStatus | null>(null);
const problem = ref('');
const wish = ref('');
const mode = ref<'new' | 'change'>('new');
const count = ref(2);
const review = ref(true);
const ownPicture = ref(false);

// Again after every run, because it cost something.
watch(running, async () => {
  try {
    status.value = await api.get<AiStatus>('/api/ai');
  } catch (error) {
    problem.value = messageOf(error);
  }
}, { immediate: true });

const effect = computed(() => (mode.value === 'change' ? project.effect : null));
const canReview = computed(() => status.value?.images ?? true);
const reviews = computed({
  get: () => canReview.value && review.value,
  set: (on) => { review.value = on; },
});
const submit = () => start({
  wish: wish.value.trim(),
  count: effect.value ? 1 : count.value,
  effect: plain(effect.value),
  review: reviews.value,
  ownPicture: reviews.value && ownPicture.value,
});
</script>

<template>
  <div class="stack">
    <form class="stack" @submit.prevent="submit">
      <SelectField v-if="project.effect" v-model="mode" label="Task" :options="[['new', 'Invent a new effect'], ['change', `Change “${project.effect.name}”`]]" />
      <FieldRow v-slot="{ id }" :label="effect ? 'What should be different?' : 'What should it look like?'">
        <textarea :id="id" v-model="wish" rows="5" maxlength="4000"
          :placeholder="effect ? 'Slower, and colder colors.' : 'Wet asphalt at night, lights reflected in puddles, the bass makes waves.'" />
      </FieldRow>
      <SelectField v-if="!effect" v-model="count" label="Variants" hint="Each variant goes in a different direction and is charged separately."
        :options="[[1, 'One'], [2, 'Two'], [3, 'Three'], [4, 'Four']]" />
      <CheckField v-model="reviews" label="Show the result to the AI" :disabled="!canReview"
        :hint="canReview ? 'It gets three stills and makes improvements. This takes one more call per variant.' : 'The chosen model cannot see pictures.'" />
      <CheckField v-if="reviews && project.background.clips.length" v-model="ownPicture" label="Use my background for this"
        :hint="`Your first picture or video is then in the stills sent to ${status?.provider ?? 'the provider'}. Otherwise a drawn test picture is the background.`" />
      <button v-if="running" type="button" @click="cancel">Cancel</button>
      <button v-else class="btn-primary" :disabled="!hasSong || !status?.ready || wish.trim().length < 3">{{ effect ? 'Change effect' : 'Create effect' }}</button>
    </form>
    <p v-if="!hasSong" class="note">First choose a song under “Song and background”. Every effect is tested with it.</p>
    <ProblemText v-if="status && !status.ready" :text="status.message">{{ ' ' }}<a href="#/admin">Set up access</a></ProblemText>
    <p v-if="status" class="note">
      <template v-if="status.model">{{ status.provider }}, model {{ status.model }}. </template>{{ dollars(status.spent) }} of {{ dollars(status.limit) }} used this month.
    </p>
    <ProblemText :text="problem || failure" />
    <p v-if="running && !variants.length" class="note" role="status">The AI is thinking of different directions …</p>
    <ul class="grid gap-5">
      <VariantCard v-for="variant in variants" :key="variant.key" :variant="variant"
        :in-use="!!variant.outcome?.effect && project.effect?.id === variant.outcome.effect.id" @use="project.effect = plain(variant.outcome!.effect)" />
    </ul>
  </div>
</template>
