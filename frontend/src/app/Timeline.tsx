import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type RefObject } from 'react';
import type { LyricLine } from '../project';
import type { Song } from './sceneWorker';

const time = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

interface Props {
  audio: RefObject<HTMLAudioElement | null>;
  song: Song | null;
  lines: LyricLine[];
  offset: number;
  disabled: boolean;
}

/** The song as a picture: loudness, beats and lyric lines. Click or drag to jump. */
export function Timeline({ audio, song, lines, offset, disabled }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const head = useRef<HTMLDivElement>(null);
  const clock = useRef<HTMLSpanElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const [playing, setPlaying] = useState(false);
  const [width, setWidth] = useState(0);
  const duration = song?.info.duration ?? 0;

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)));
    observer.observe(track.current!);
    return () => observer.disconnect();
  }, []);

  useEffect(() => { if (canvas.current && width) paint(canvas.current, width, song, lines, offset); }, [song, lines, offset, width]);

  useEffect(() => {
    const player = audio.current;
    if (!player) return;
    const update = () => setPlaying(!player.paused);
    for (const name of ['play', 'pause', 'ended', 'emptied']) player.addEventListener(name, update);
    let request = 0;
    const tick = () => {
      const share = duration ? Math.min(1, player.currentTime / duration) : 0;
      head.current!.style.left = `${share * 100}%`;
      clock.current!.textContent = `${time(player.currentTime)} / ${time(duration)}`;
      track.current!.setAttribute('aria-valuenow', String(Math.round(player.currentTime)));
      track.current!.setAttribute('aria-valuetext', time(player.currentTime));
      request = requestAnimationFrame(tick);
    };
    tick();
    return () => {
      cancelAnimationFrame(request);
      for (const name of ['play', 'pause', 'ended', 'emptied']) player.removeEventListener(name, update);
    };
  }, [audio, duration]);

  const locked = disabled || !song;
  const toggle = () => {
    const player = audio.current;
    if (!player || locked) return;
    if (player.paused) player.play().catch(() => undefined);
    else player.pause();
  };
  const jump = (seconds: number) => {
    if (audio.current && !locked) audio.current.currentTime = Math.min(Math.max(seconds, 0), duration - 0.05);
  };
  const point = (event: PointerEvent<HTMLDivElement>) => {
    if (event.type === 'pointerdown') event.currentTarget.setPointerCapture(event.pointerId);
    if (event.buttons !== 1) return;
    const box = event.currentTarget.getBoundingClientRect();
    jump(((event.clientX - box.left) / box.width) * duration);
  };
  const press = (event: KeyboardEvent) => {
    const now = audio.current?.currentTime ?? 0;
    const moves: Record<string, () => void> = {
      ArrowLeft: () => jump(now - 5), ArrowRight: () => jump(now + 5), Home: () => jump(0), End: () => jump(duration), ' ': toggle,
    };
    if (!moves[event.key]) return;
    event.preventDefault();
    moves[event.key]();
  };

  return (
    <footer className="timeline">
      <button className="play" disabled={locked} onClick={toggle}>{playing ? 'Pause' : 'Abspielen'}</button>
      <span className="clock" ref={clock} />
      <div ref={track} className="track" role="slider" tabIndex={0} aria-label="Position im Song" aria-disabled={locked}
        aria-valuemin={0} aria-valuemax={Math.round(duration)} onPointerDown={point} onPointerMove={point} onKeyDown={press}>
        <canvas ref={canvas} />
        <div className="head" ref={head} />
      </div>
    </footer>
  );
}

function paint(canvas: HTMLCanvasElement, width: number, song: Song | null, lines: LyricLine[], offset: number): void {
  const height = 72;
  const scale = devicePixelRatio;
  canvas.width = width * scale;
  canvas.height = height * scale;
  canvas.style.height = `${height}px`;
  if (!song) return;
  const context = canvas.getContext('2d')!;
  context.scale(scale, scale);
  const style = getComputedStyle(canvas);
  const { stride, scalars } = song.info.layout;
  const { frameCount, duration } = song.info;
  const level = scalars.indexOf('level');
  const beat = scalars.indexOf('beat');
  const middle = 30;

  for (let x = 0; x < width; x += 3) {
    const from = Math.floor((x / width) * frameCount);
    const to = Math.max(from + 1, Math.floor(((x + 3) / width) * frameCount));
    let [loud, hit] = [0, 0];
    for (let frame = from; frame < Math.min(to, frameCount); frame++) {
      loud = Math.max(loud, song.analysis[frame * stride + level]);
      hit = Math.max(hit, song.analysis[frame * stride + beat]);
    }
    const size = Math.max(1, loud * 26);
    context.fillStyle = style.getPropertyValue(hit === 1 ? '--wave-beat' : '--wave');
    context.fillRect(x, middle - size, 2, size * 2);
  }
  context.fillStyle = style.getPropertyValue('--lyrics');
  for (const line of lines) {
    const x = ((line.start + offset) / duration) * width;
    context.fillRect(x, 63, Math.max(1, ((line.end - line.start) / duration) * width - 1), 5);
  }
}
