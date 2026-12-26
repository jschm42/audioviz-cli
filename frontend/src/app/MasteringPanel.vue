<script setup lang="ts">
import { computed } from 'vue';
import { api, fileUrl } from '../api';
import DynamicsFields from './DynamicsFields.vue';
import { CheckField, FieldGroup, NumberField, ProblemText, SelectField } from './fields';
import type { MasteringReport } from './mastering';
import MasteringProfiles from './MasteringProfiles.vue';
import { useAction } from './useAction';
import { useOpenProject } from './useProject';

defineProps<{ listenMastered: boolean }>();
const report = defineModel<MasteringReport | null>('report', { required: true });
const emit = defineEmits<{ listen: [on: boolean] }>();

const VALUES = [
  ['integrated', 'Lautheit', 'LUFS'],
  ['true_peak', 'Spitzenpegel', 'dBTP'],
  ['lra', 'Dynamikumfang', 'LU'],
] as const;
const RATES = ['320k', '256k', '192k', '128k'].map((rate) => [rate, `${parseInt(rate)} kbit/s`] as const);
const NEW_LOWPASS_HZ = 18000;
const NEW_CURVE_HZ = [100, 1000, 8000];
const MAX_HZ = 20000;

const { id, project, flush } = useOpenProject();
const { mastering } = project;
const { busy, problem, run } = useAction();

const lowpass = computed({
  get: () => mastering.lowpass !== null,
  set: (on) => { mastering.lowpass = on ? NEW_LOWPASS_HZ : null; },
});
const equalizer = computed({
  get: () => mastering.eq.enabled,
  set: (on) => {
    mastering.eq.enabled = on;
    if (on && !mastering.eq.curve?.length) mastering.eq.curve = NEW_CURVE_HZ.map((freq) => ({ freq, gain: 0 }));
  },
});
const addPoint = () => {
  const { curve } = mastering.eq;
  curve.push({ freq: Math.min(MAX_HZ, curve.at(-1)!.freq * 2), gain: 0 });
};
const start = () => run(async () => {
  await flush();
  report.value = await api.post<MasteringReport>(`/api/projects/${id}/master`);
});
const number = (value: number | null) => (value === null ? '–' : value.toLocaleString('de', { maximumFractionDigits: 1 }));
</script>

<template>
  <div class="stack">
    <CheckField v-model="mastering.enabled" label="Im Video die gemasterte Fassung verwenden" />
    <MasteringProfiles />
    <FieldGroup title="Ziel" open>
      <NumberField v-model="mastering.loudnorm.I" label="Lautheit in LUFS" :min="-70" :max="-5" :step="0.5" hint="Spotify und YouTube spielen mit etwa −14 LUFS ab." />
      <div class="pair">
        <NumberField v-model="mastering.loudnorm.TP" label="Spitzenpegel in dBTP" :min="-9" :max="0" :step="0.1" />
        <NumberField v-model="mastering.loudnorm.LRA" label="Dynamikumfang in LU" :min="1" :max="50" :step="0.5" />
      </div>
    </FieldGroup>
    <FieldGroup title="Tiefen und Höhen beschneiden">
      <div class="pair">
        <NumberField v-model="mastering.highpass" label="Hochpass in Hz" :min="0" :max="500" />
        <SelectField v-model="mastering.highpass_poles" label="Steilheit" :options="[[1, '6 dB je Oktave'], [2, '12 dB je Oktave']]" />
      </div>
      <CheckField v-model="lowpass" label="Tiefpass" />
      <NumberField v-if="mastering.lowpass !== null" v-model="mastering.lowpass" label="Tiefpass in Hz" :min="1000" :max="22000" />
    </FieldGroup>
    <FieldGroup title="Kompressor">
      <SelectField label="Verfahren" :options="[['compand', 'Kennlinie (compand)'], ['acompressor', 'Klassisch (acompressor)']]"
        :model-value="mastering.compressor.mode ?? 'compand'" @update:model-value="(mode) => { mastering.compressor.mode = mode; }" />
      <DynamicsFields v-model="mastering.compressor" />
    </FieldGroup>
    <FieldGroup title="Expander">
      <CheckField label="Leise Stellen weiter absenken" :model-value="mastering.expander.enabled ?? false" @update:model-value="(on) => { mastering.expander.enabled = on; }" />
      <DynamicsFields v-if="mastering.expander.enabled" v-model="mastering.expander" />
    </FieldGroup>
    <FieldGroup title="Equalizer">
      <CheckField v-model="equalizer" label="Equalizer verwenden" />
      <template v-if="equalizer">
        <div v-for="(point, i) in mastering.eq.curve" :key="i" class="pair grid-cols-[1fr_1fr_auto]">
          <NumberField v-model="point.freq" label="Frequenz in Hz" :min="20" :max="MAX_HZ" />
          <NumberField v-model="point.gain" label="Pegel in dB" :min="-24" :max="24" :step="0.5" />
          <button :disabled="mastering.eq.curve.length === 1" :aria-label="`Punkt bei ${point.freq} Hz entfernen`" @click="mastering.eq.curve.splice(i, 1)">Entfernen</button>
        </div>
        <button @click="addPoint">Punkt hinzufügen</button>
      </template>
    </FieldGroup>
    <FieldGroup title="Limiter">
      <NumberField v-model="mastering.limiter.limit_db" label="Grenze in dB" :min="-24" :max="0" :step="0.1" />
      <div class="pair">
        <NumberField v-model="mastering.limiter.attack" label="Ansprechen in ms" :min="0.1" :max="80" :step="0.1" />
        <NumberField v-model="mastering.limiter.release" label="Loslassen in ms" :min="1" :max="8000" />
      </div>
      <CheckField v-model="mastering.limiter.auto_level" label="Pegel danach wieder anheben" />
    </FieldGroup>
    <FieldGroup title="Dateien">
      <SelectField v-model="mastering.sample_rate" label="Abtastrate" :options="[[44100, '44,1 kHz'], [48000, '48 kHz'], [96000, '96 kHz']]" />
      <SelectField v-model="mastering.wav.bit_depth" label="WAV-Auflösung" :options="[[16, '16 Bit'], [24, '24 Bit'], [32, '32 Bit']]" />
      <SelectField v-model="mastering.bitrate" label="MP3-Bitrate" :options="RATES" />
    </FieldGroup>
    <button class="btn-primary" :disabled="busy || !project.audio" @click="start">{{ busy ? 'Wird gemastert …' : 'Mastering ausführen' }}</button>
    <p v-if="!project.audio" class="note">Dafür braucht das Projekt einen Song.</p>
    <ProblemText :text="problem" />
    <template v-if="report">
      <table>
        <thead><tr><th scope="col">Messwert</th><th scope="col">Vorher</th><th scope="col">Nachher</th></tr></thead>
        <tbody>
          <tr v-for="[key, label, unit] in VALUES" :key="key">
            <th scope="row">{{ label }}</th>
            <td>{{ number(report.before[key]) }} {{ unit }}</td>
            <td>{{ number(report.after[key]) }} {{ unit }}<span v-if="!report.after[`${key}_ok`]" class="text-alarm"> neben dem Ziel</span></td>
          </tr>
        </tbody>
      </table>
      <CheckField label="In der Vorschau gemastert hören" :model-value="listenMastered" @update:model-value="(on) => emit('listen', on)" />
      <div class="actions">
        <a class="btn" :href="fileUrl(id, report.wav)" :download="`${project.title}.wav`">WAV herunterladen</a>
        <a class="btn" :href="fileUrl(id, report.mp3)" :download="`${project.title}.mp3`">MP3 herunterladen</a>
      </div>
    </template>
  </div>
</template>
