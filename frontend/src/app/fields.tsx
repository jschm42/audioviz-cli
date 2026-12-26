import { useId, useState, type ReactNode } from 'react';

interface FieldProps {
  label: string;
  hint?: string;
  children: (id: string) => ReactNode;
  value?: string;
}

function Field({ label, hint, value, children }: FieldProps) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {value !== undefined && <output htmlFor={id}>{value}</output>}
      {children(id)}
      {hint && <small>{hint}</small>}
    </div>
  );
}

interface SliderProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  unit?: string;
  hint?: string;
  /** Shows 0..1 as percent. */
  percent?: boolean;
  onChange: (value: number) => void;
}

export function Slider({ label, value, min, max, step, unit = '', hint, percent, onChange }: SliderProps) {
  const size = step ?? (max - min) / 100;
  const shown = percent
    ? `${Math.round(value * 100)} %`
    : `${value.toLocaleString('de', { maximumFractionDigits: size < 0.1 ? 2 : size < 1 ? 1 : 0 })}${unit && ` ${unit}`}`;
  return (
    <Field label={label} hint={hint} value={shown}>
      {(id) => (
        <input id={id} type="range" min={min} max={max} step={size} value={value}
          onChange={(event) => onChange(event.target.valueAsNumber)} />
      )}
    </Field>
  );
}

interface NumberProps {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  hint?: string;
  onChange: (value: number) => void;
}

/** Reports only valid numbers, so half typed values never reach the project. */
export function NumberInput({ label, value, min, max, step = 1, hint, onChange }: NumberProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const valid = (text: string) => {
    const number = Number(text);
    return text !== '' && number >= min && number <= max && (step !== 2 || number % 2 === 0);
  };
  return (
    <Field label={label} hint={hint}>
      {(id) => (
        <input id={id} type="number" min={min} max={max} step={step} value={draft ?? value}
          aria-invalid={draft !== null && !valid(draft)}
          onChange={(event) => {
            setDraft(event.target.value);
            if (valid(event.target.value)) onChange(Number(event.target.value));
          }}
          onBlur={() => setDraft(null)} />
      )}
    </Field>
  );
}

export function TextInput({ label, value, hint, placeholder, list, onChange }: {
  label: string; value: string; hint?: string; placeholder?: string; list?: string; onChange: (value: string) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      {(id) => <input id={id} type="text" value={value} placeholder={placeholder} list={list} onChange={(e) => onChange(e.target.value)} />}
    </Field>
  );
}

export function Select<T extends string | number>({ label, value, options, hint, onChange }: {
  label: string; value: T; options: readonly (readonly [T, string])[]; hint?: string; onChange: (value: T) => void;
}) {
  return (
    <Field label={label} hint={hint}>
      {(id) => (
        <select id={id} value={value} onChange={(event) => onChange(options[event.target.selectedIndex][0])}>
          {options.map(([key, text]) => <option key={key} value={key}>{text}</option>)}
        </select>
      )}
    </Field>
  );
}

export function ColorInput({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <Field label={label} value={value}>
      {(id) => <input id={id} type="color" value={value} onChange={(event) => onChange(event.target.value)} />}
    </Field>
  );
}

export function Check({ label, checked, hint, disabled, onChange }: {
  label: string; checked: boolean; hint?: string; disabled?: boolean; onChange: (value: boolean) => void;
}) {
  return (
    <label className="check">
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(event) => onChange(event.target.checked)} />
      <span>{label}{hint && <small>{hint}</small>}</span>
    </label>
  );
}

export function Group({ title, open = false, children }: { title: string; open?: boolean; children: ReactNode }) {
  return (
    <details className="group" open={open}>
      <summary>{title}</summary>
      <div className="fields">{children}</div>
    </details>
  );
}

export function FileButton({ label, accept, multiple, disabled, onFiles }: {
  label: string; accept: string; multiple?: boolean; disabled?: boolean; onFiles: (files: File[]) => void;
}) {
  return (
    <label className={`button file${disabled ? ' disabled' : ''}`}>
      {label}
      <input type="file" accept={accept} multiple={multiple} disabled={disabled}
        onChange={(event) => {
          onFiles([...(event.target.files ?? [])]);
          event.target.value = ''; // the same file can be chosen again
        }} />
    </label>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return children ? <p className="problem" role="alert">{children}</p> : null;
}

export const messageOf = (error: unknown) => (error instanceof Error ? error.message : String(error));

/** Runs an action, blocks a second start meanwhile and keeps the error message. */
export function useAction(): { busy: boolean; problem: string; run: (work: () => Promise<unknown>) => void } {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState('');
  const run = (work: () => Promise<unknown>) => {
    setBusy(true);
    setProblem('');
    work().catch((error) => setProblem(messageOf(error))).finally(() => setBusy(false));
  };
  return { busy, problem, run };
}
