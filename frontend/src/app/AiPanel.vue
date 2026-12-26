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
      <SelectField v-if="project.effect" v-model="mode" label="Aufgabe" :options="[['new', 'Neuen Effekt erfinden'], ['change', `„${project.effect.name}“ ändern`]]" />
      <FieldRow v-slot="{ id }" :label="effect ? 'Was soll anders werden?' : 'Wie soll es aussehen?'">
        <textarea :id="id" v-model="wish" rows="5" maxlength="4000"
          :placeholder="effect ? 'Langsamer, und die Farben kälter.' : 'Nasser Asphalt bei Nacht, Lichter spiegeln sich in Pfützen, der Bass schlägt Wellen.'" />
      </FieldRow>
      <SelectField v-if="!effect" v-model="count" label="Varianten" hint="Jede Variante geht in eine andere Richtung und kostet einzeln."
        :options="[[1, 'Eine'], [2, 'Zwei'], [3, 'Drei'], [4, 'Vier']]" />
      <CheckField v-model="reviews" label="Der KI das Ergebnis zeigen" :disabled="!canReview"
        :hint="canReview ? 'Sie bekommt drei Standbilder und bessert nach. Das macht einen Aufruf mehr je Variante.' : 'Das gewählte Modell kann keine Bilder sehen.'" />
      <CheckField v-if="reviews && project.background.clips.length" v-model="ownPicture" label="Dafür meinen Hintergrund verwenden"
        :hint="`Dein erstes Bild oder Video ist dann in den Standbildern, die an ${status?.provider ?? 'den Anbieter'} gehen. Sonst dient ein gezeichnetes Testbild als Hintergrund.`" />
      <button v-if="running" type="button" @click="cancel">Abbrechen</button>
      <button v-else class="btn-primary" :disabled="!hasSong || !status?.ready || wish.trim().length < 3">{{ effect ? 'Effekt ändern' : 'Effekt erzeugen' }}</button>
    </form>
    <p v-if="!hasSong" class="note">Lege zuerst unter „Song und Hintergrund“ einen Song fest. Jeder Effekt wird mit ihm geprüft.</p>
    <ProblemText v-if="status && !status.ready" :text="status.message">{{ ' ' }}<a href="#/admin">Zugang einrichten</a></ProblemText>
    <p v-if="status" class="note">
      <template v-if="status.model">{{ status.provider }}, Modell {{ status.model }}. </template>Diesen Monat {{ dollars(status.spent) }} von {{ dollars(status.limit) }} verbraucht.
    </p>
    <ProblemText :text="problem || failure" />
    <p v-if="running && !variants.length" class="note" role="status">Die KI überlegt sich verschiedene Richtungen …</p>
    <ul class="grid gap-5">
      <VariantCard v-for="variant in variants" :key="variant.key" :variant="variant"
        :in-use="!!variant.outcome?.effect && project.effect?.id === variant.outcome.effect.id" @use="project.effect = plain(variant.outcome!.effect)" />
    </ul>
  </div>
</template>
