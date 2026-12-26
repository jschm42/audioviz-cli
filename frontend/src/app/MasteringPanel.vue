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
  ['integrated', 'Loudness', 'LUFS'],
  ['true_peak', 'True peak', 'dBTP'],
  ['lra', 'Loudness range', 'LU'],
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
const number = (value: number | null) => (value === null ? '–' : value.toLocaleString('en', { maximumFractionDigits: 1 }));
</script>

<template>
  <div class="stack">
    <CheckField v-model="mastering.enabled" label="Use the mastered version in the video" />
    <MasteringProfiles />
    <FieldGroup title="Target" open>
      <NumberField v-model="mastering.loudnorm.I" label="Loudness in LUFS" :min="-70" :max="-5" :step="0.5" hint="Spotify and YouTube play at about −14 LUFS." />
      <div class="pair">
        <NumberField v-model="mastering.loudnorm.TP" label="True peak in dBTP" :min="-9" :max="0" :step="0.1" />
        <NumberField v-model="mastering.loudnorm.LRA" label="Range in LU" :min="1" :max="50" :step="0.5" />
      </div>
    </FieldGroup>
    <FieldGroup title="Cut lows and highs">
      <div class="pair">
        <NumberField v-model="mastering.highpass" label="High-pass in Hz" :min="0" :max="500" />
        <SelectField v-model="mastering.highpass_poles" label="Slope" :options="[[1, '6 dB per octave'], [2, '12 dB per octave']]" />
      </div>
      <CheckField v-model="lowpass" label="Low-pass" />
      <NumberField v-if="mastering.lowpass !== null" v-model="mastering.lowpass" label="Low-pass in Hz" :min="1000" :max="22000" />
    </FieldGroup>
    <FieldGroup title="Compressor">
      <SelectField label="Method" :options="[['compand', 'Transfer curve (compand)'], ['acompressor', 'Classic (acompressor)']]"
        :model-value="mastering.compressor.mode ?? 'compand'" @update:model-value="(mode) => { mastering.compressor.mode = mode; }" />
      <DynamicsFields v-model="mastering.compressor" />
    </FieldGroup>
    <FieldGroup title="Expander">
      <CheckField label="Lower quiet passages further" :model-value="mastering.expander.enabled ?? false" @update:model-value="(on) => { mastering.expander.enabled = on; }" />
      <DynamicsFields v-if="mastering.expander.enabled" v-model="mastering.expander" />
    </FieldGroup>
    <FieldGroup title="Equalizer">
      <CheckField v-model="equalizer" label="Use the equalizer" />
      <template v-if="equalizer">
        <div v-for="(point, i) in mastering.eq.curve" :key="i" class="pair grid-cols-[1fr_1fr_auto]">
          <NumberField v-model="point.freq" label="Frequency in Hz" :min="20" :max="MAX_HZ" />
          <NumberField v-model="point.gain" label="Gain in dB" :min="-24" :max="24" :step="0.5" />
          <button :disabled="mastering.eq.curve.length === 1" :aria-label="`Remove point at ${point.freq} Hz`" @click="mastering.eq.curve.splice(i, 1)">Remove</button>
        </div>
        <button @click="addPoint">Add point</button>
      </template>
    </FieldGroup>
    <FieldGroup title="Limiter">
      <NumberField v-model="mastering.limiter.limit_db" label="Limit in dB" :min="-24" :max="0" :step="0.1" />
      <div class="pair">
        <NumberField v-model="mastering.limiter.attack" label="Attack in ms" :min="0.1" :max="80" :step="0.1" />
        <NumberField v-model="mastering.limiter.release" label="Release in ms" :min="1" :max="8000" />
      </div>
      <CheckField v-model="mastering.limiter.auto_level" label="Raise the level again afterwards" />
    </FieldGroup>
    <FieldGroup title="Files">
      <SelectField v-model="mastering.sample_rate" label="Sample rate" :options="[[44100, '44.1 kHz'], [48000, '48 kHz'], [96000, '96 kHz']]" />
      <SelectField v-model="mastering.wav.bit_depth" label="WAV bit depth" :options="[[16, '16 bit'], [24, '24 bit'], [32, '32 bit']]" />
      <SelectField v-model="mastering.bitrate" label="MP3 bit rate" :options="RATES" />
    </FieldGroup>
    <button class="btn-primary" :disabled="busy || !project.audio" @click="start">{{ busy ? 'Mastering …' : 'Run mastering' }}</button>
    <p v-if="!project.audio" class="note">The project needs a song for this.</p>
    <ProblemText :text="problem" />
    <template v-if="report">
      <table>
        <thead><tr><th scope="col">Measurement</th><th scope="col">Before</th><th scope="col">After</th></tr></thead>
        <tbody>
          <tr v-for="[key, label, unit] in VALUES" :key="key">
            <th scope="row">{{ label }}</th>
            <td>{{ number(report.before[key]) }} {{ unit }}</td>
            <td>{{ number(report.after[key]) }} {{ unit }}<span v-if="!report.after[`${key}_ok`]" class="text-alarm"> off target</span></td>
          </tr>
        </tbody>
      </table>
      <CheckField label="Hear the mastered version in the preview" :model-value="listenMastered" @update:model-value="(on) => emit('listen', on)" />
      <div class="actions">
        <a class="btn" :href="fileUrl(id, report.wav)" :download="`${project.title}.wav`">Download WAV</a>
        <a class="btn" :href="fileUrl(id, report.mp3)" :download="`${project.title}.mp3`">Download MP3</a>
      </div>
    </template>
  </div>
</template>
