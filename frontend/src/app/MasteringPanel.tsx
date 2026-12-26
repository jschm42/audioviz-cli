import { api, fileUrl } from '../api';
import type { Dynamics, Mastering, Project } from '../project';
import { Check, Group, NumberInput, Problem, Select, useAction } from './fields';
import { MasteringProfiles } from './MasteringProfiles';
import type { Change } from './useProject';

interface Measured {
  integrated: number;
  true_peak: number;
  lra: number;
  integrated_ok: boolean;
  true_peak_ok: boolean;
  lra_ok: boolean;
}

export interface MasteringReport {
  wav: string;
  mp3: string;
  before: Measured;
  after: Measured;
}

interface Props {
  id: string;
  project: Project;
  change: Change;
  flush: () => Promise<void>;
  report: MasteringReport | null;
  onReport: (report: MasteringReport) => void;
  listenMastered: boolean;
  onListen: (on: boolean) => void;
}

const VALUES = [
  ['integrated', 'Lautheit', 'LUFS'],
  ['true_peak', 'Spitzenpegel', 'dBTP'],
  ['lra', 'Dynamikumfang', 'LU'],
] as const;

export function MasteringPanel({ id, project, change, flush, report, onReport, listenMastered, onListen }: Props) {
  const m = project.mastering;
  const { busy, problem, run } = useAction();
  const edit = (work: (mastering: Mastering) => void) => change((p) => work(p.mastering));
  const start = () => run(async () => {
    await flush();
    onReport(await api.post(`/api/projects/${id}/master`));
  });
  return (
    <div className="fields">
      <Check label="Im Video die gemasterte Fassung verwenden" checked={m.enabled} onChange={(v) => edit((d) => { d.enabled = v; })} />
      <MasteringProfiles mastering={m} onApply={(settings) => edit((d) => Object.assign(d, settings))} />
      <Group title="Ziel" open>
        <NumberInput label="Lautheit in LUFS" min={-70} max={-5} step={0.5} value={m.loudnorm.I} hint="Spotify und YouTube spielen mit etwa −14 LUFS ab."
          onChange={(v) => edit((d) => { d.loudnorm.I = v; })} />
        <div className="pair">
          <NumberInput label="Spitzenpegel in dBTP" min={-9} max={0} step={0.1} value={m.loudnorm.TP} onChange={(v) => edit((d) => { d.loudnorm.TP = v; })} />
          <NumberInput label="Dynamikumfang in LU" min={1} max={50} step={0.5} value={m.loudnorm.LRA} onChange={(v) => edit((d) => { d.loudnorm.LRA = v; })} />
        </div>
      </Group>
      <Group title="Tiefen und Höhen beschneiden">
        <div className="pair">
          <NumberInput label="Hochpass in Hz" min={0} max={500} value={m.highpass} onChange={(v) => edit((d) => { d.highpass = v; })} />
          <Select label="Steilheit" value={m.highpass_poles} options={[[1, '6 dB je Oktave'], [2, '12 dB je Oktave']]} onChange={(v) => edit((d) => { d.highpass_poles = v; })} />
        </div>
        <Check label="Tiefpass" checked={m.lowpass !== null} onChange={(v) => edit((d) => { d.lowpass = v ? 18000 : null; })} />
        {m.lowpass !== null && <NumberInput label="Tiefpass in Hz" min={1000} max={22000} value={m.lowpass} onChange={(v) => edit((d) => { d.lowpass = v; })} />}
      </Group>
      <Group title="Kompressor">
        <Select label="Verfahren" value={m.compressor.mode ?? 'compand'} options={[['compand', 'Kennlinie (compand)'], ['acompressor', 'Klassisch (acompressor)']]}
          onChange={(v) => edit((d) => { d.compressor.mode = v; })} />
        <DynamicsFields value={m.compressor} onChange={(work) => edit((d) => work(d.compressor))} />
      </Group>
      <Group title="Expander">
        <Check label="Leise Stellen weiter absenken" checked={m.expander.enabled ?? false} onChange={(v) => edit((d) => { d.expander.enabled = v; })} />
        {m.expander.enabled && <DynamicsFields value={m.expander} onChange={(work) => edit((d) => work(d.expander))} />}
      </Group>
      <Group title="Equalizer">
        <Check label="Equalizer verwenden" checked={m.eq.enabled} onChange={(v) => edit((d) => {
          d.eq.enabled = v;
          if (v && !d.eq.curve?.length) d.eq.curve = [100, 1000, 8000].map((freq) => ({ freq, gain: 0 }));
        })} />
        {m.eq.enabled && m.eq.curve.map((point, i) => (
          <div className="pair eq" key={i}>
            <NumberInput label="Frequenz in Hz" min={20} max={20000} value={point.freq} onChange={(v) => edit((d) => { d.eq.curve[i].freq = v; })} />
            <NumberInput label="Pegel in dB" min={-24} max={24} step={0.5} value={point.gain} onChange={(v) => edit((d) => { d.eq.curve[i].gain = v; })} />
            <button disabled={m.eq.curve.length === 1} aria-label={`Punkt bei ${point.freq} Hz entfernen`} onClick={() => edit((d) => { d.eq.curve.splice(i, 1); })}>Entfernen</button>
          </div>
        ))}
        {m.eq.enabled && <button onClick={() => edit((d) => { d.eq.curve.push({ freq: Math.min(20000, d.eq.curve.at(-1)!.freq * 2), gain: 0 }); })}>Punkt hinzufügen</button>}
      </Group>
      <Group title="Limiter">
        <NumberInput label="Grenze in dB" min={-24} max={0} step={0.1} value={m.limiter.limit_db} onChange={(v) => edit((d) => { d.limiter.limit_db = v; })} />
        <div className="pair">
          <NumberInput label="Ansprechen in ms" min={0.1} max={80} step={0.1} value={m.limiter.attack} onChange={(v) => edit((d) => { d.limiter.attack = v; })} />
          <NumberInput label="Loslassen in ms" min={1} max={8000} value={m.limiter.release} onChange={(v) => edit((d) => { d.limiter.release = v; })} />
        </div>
        <Check label="Pegel danach wieder anheben" checked={m.limiter.auto_level} onChange={(v) => edit((d) => { d.limiter.auto_level = v; })} />
      </Group>
      <Group title="Dateien">
        <Select label="Abtastrate" value={m.sample_rate} options={[[44100, '44,1 kHz'], [48000, '48 kHz'], [96000, '96 kHz']]} onChange={(v) => edit((d) => { d.sample_rate = v; })} />
        <Select label="WAV-Auflösung" value={m.wav.bit_depth} options={[[16, '16 Bit'], [24, '24 Bit'], [32, '32 Bit']]} onChange={(v) => edit((d) => { d.wav.bit_depth = v; })} />
        <Select label="MP3-Bitrate" value={m.bitrate} options={['320k', '256k', '192k', '128k'].map((rate) => [rate, `${parseInt(rate)} kbit/s`] as const)} onChange={(v) => edit((d) => { d.bitrate = v; })} />
      </Group>
      <button className="primary" disabled={busy || !project.audio} onClick={start}>{busy ? 'Wird gemastert …' : 'Mastering ausführen'}</button>
      {!project.audio && <p className="note">Dafür braucht das Projekt einen Song.</p>}
      <Problem>{problem}</Problem>
      {report && (
        <>
          <table>
            <thead><tr><th scope="col">Messwert</th><th scope="col">Vorher</th><th scope="col">Nachher</th></tr></thead>
            <tbody>
              {VALUES.map(([key, label, unit]) => (
                <tr key={key}>
                  <th scope="row">{label}</th>
                  <td>{number(report.before[key])} {unit}</td>
                  <td>{number(report.after[key])} {unit}{!report.after[`${key}_ok`] && <span className="off-target"> neben dem Ziel</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Check label="In der Vorschau gemastert hören" checked={listenMastered} onChange={onListen} />
          <div className="actions">
            <a className="button" href={fileUrl(id, report.wav)} download={`${project.title}.wav`}>WAV herunterladen</a>
            <a className="button" href={fileUrl(id, report.mp3)} download={`${project.title}.mp3`}>MP3 herunterladen</a>
          </div>
        </>
      )}
    </div>
  );
}

const number = (value: number | null) => (value === null ? '–' : value.toLocaleString('de', { maximumFractionDigits: 1 }));

function DynamicsFields({ value, onChange }: { value: Dynamics; onChange: (work: (value: Dynamics) => void) => void }) {
  // The server refuses a noise floor above the threshold, so each limits the other.
  return (
    <>
      <div className="pair">
        <NumberInput label="Schwelle in dB" min={value.noise_floor} max={0} step={0.5} value={value.threshold} onChange={(v) => onChange((d) => { d.threshold = v; })} />
        <NumberInput label="Verhältnis" min={1} max={20} step={0.05} value={value.ratio} onChange={(v) => onChange((d) => { d.ratio = v; })} />
      </div>
      <NumberInput label="Rauschgrenze in dB" min={-90} max={value.threshold} step={0.5} value={value.noise_floor} onChange={(v) => onChange((d) => { d.noise_floor = v; })} />
      <div className="pair">
        <NumberInput label="Ansprechen in ms" min={0.1} max={2000} step={0.1} value={value.attack} onChange={(v) => onChange((d) => { d.attack = v; })} />
        <NumberInput label="Loslassen in ms" min={1} max={9000} value={value.release} onChange={(v) => onChange((d) => { d.release = v; })} />
      </div>
    </>
  );
}
