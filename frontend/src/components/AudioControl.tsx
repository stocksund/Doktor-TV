import { useEffect, useRef, useState } from 'react';
import { SlidersHorizontal, Volume2, VolumeX } from 'lucide-react';
import { Button } from './ui';
import type { PartyState } from '../types';

export function AudioControl({
  state,
  projector = false,
}: {
  state: PartyState;
  projector?: boolean;
}) {
  const audio = useRef<HTMLAudioElement>(null);
  const controls = useRef<HTMLDivElement>(null);
  const wanted = useRef(false);
  const attempt = useRef(0);
  const [enabled, setEnabled] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [status, setStatus] = useState<'off' | 'connecting' | 'playing' | 'blocked' | 'error'>(
    'off',
  );
  const [volume, setVolume] = useState(() => {
    try {
      const saved = localStorage.getItem('doktor-tv-volume');
      const value = saved === null ? 70 : Number(saved);
      return Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 70;
    } catch {
      return 70;
    }
  });
  const live = state.source === 'blink' && state.camera.status === 'live';
  const generation = state.camera.audio?.generation ?? 0;
  useEffect(() => {
    if (!projector || !expanded) return;
    function closeOutside(event: PointerEvent) {
      if (event.target instanceof Node && !controls.current?.contains(event.target))
        setExpanded(false);
    }
    document.addEventListener('pointerdown', closeOutside);
    return () => document.removeEventListener('pointerdown', closeOutside);
  }, [projector, expanded]);
  function release() {
    attempt.current++;
    const element = audio.current;
    if (!element) return;
    element.pause();
    element.removeAttribute('src');
    element.load();
  }
  function start() {
    const element = audio.current;
    if (!element || !live) return;
    const token = ++attempt.current;
    element.src = `/api/audio.mp3?session=${generation}&attempt=${token}`;
    element.volume = volume / 100;
    setStatus('connecting');
    void element.play().catch((error: DOMException) => {
      if (attempt.current !== token) return;
      setStatus(error.name === 'NotAllowedError' ? 'blocked' : 'error');
    });
  }
  useEffect(() => {
    if (wanted.current && live) start();
    return release;
    // Playback follows the camera session; volume and buttons update it directly.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [live, generation]);
  useEffect(() => {
    if (audio.current) audio.current.volume = volume / 100;
    try {
      localStorage.setItem('doktor-tv-volume', String(volume));
    } catch {
      /* Storage is optional. */
    }
  }, [volume]);
  function toggle() {
    wanted.current = !wanted.current;
    setEnabled(wanted.current);
    if (wanted.current) start();
    else {
      release();
      setStatus('off');
    }
  }
  const message = !live
    ? state.source === 'demo'
      ? 'Das Testbild hat keinen Ton.'
      : 'Für Kameraton die Live-Ansicht starten.'
    : !enabled
      ? 'Ton aus · nur in diesem Fenster'
      : status === 'playing'
        ? volume === 0
          ? 'Lautstärke 0 %'
          : 'Kameraton aktiv'
        : status === 'blocked'
          ? 'Browser blockiert den Ton. Bitte „Ton starten“ drücken.'
          : status === 'error'
            ? state.camera.audio?.message || 'Kein Kameraton empfangen. Erneut versuchen.'
            : 'Tonverbindung wird aufgebaut …';
  return (
    <div
      ref={controls}
      className={`audio-control ${projector ? 'audio-projector' : ''}`}
      aria-label="Kameraton"
      onKeyDown={(event) => {
        if (event.key === 'Escape' && expanded) {
          event.preventDefault();
          event.stopPropagation();
          setExpanded(false);
        }
      }}
    >
      <audio
        ref={audio}
        preload="none"
        onPlaying={() => {
          if (wanted.current) setStatus('playing');
        }}
        onError={() => {
          if (wanted.current && live) setStatus('error');
        }}
        onEnded={() => {
          if (wanted.current && live) setStatus('error');
        }}
      />
      <Button
        id="audio-toggle"
        className={projector ? 'stage-tool' : ''}
        variant={projector ? 'quiet' : 'default'}
        aria-label={enabled ? 'Ton ausschalten' : 'Ton einschalten'}
        title={enabled ? 'Ton ausschalten' : 'Ton einschalten'}
        disabled={!live && !enabled}
        aria-pressed={enabled}
        onClick={toggle}
      >
        {enabled ? <Volume2 size={16} /> : <VolumeX size={16} />}
        <span className={projector ? 'sr-only' : ''}>
          {enabled ? 'Ton ausschalten' : 'Ton einschalten'}
        </span>
      </Button>
      {projector && (
        <button
          className="stage-tool"
          type="button"
          aria-label="Audioeinstellungen"
          title="Lautstärke und Audiostatus"
          aria-expanded={expanded}
          aria-controls="audio-options"
          onClick={() => setExpanded(!expanded)}
        >
          <SlidersHorizontal size={16} />
        </button>
      )}
      {(!projector || expanded) && (
        <div id="audio-options" className="audio-options">
          <label className="audio-volume">
            <span>Lautstärke</span>
            <input
              type="range"
              min="0"
              max="100"
              value={volume}
              aria-label="Lautstärke"
              onChange={(event) => setVolume(Number(event.target.value))}
            />
            <output>{volume} %</output>
          </label>
          {enabled && live && (status === 'blocked' || status === 'error') && (
            <Button onClick={start}>Ton starten</Button>
          )}
          <span className="audio-status" role="status">
            {message}
          </span>
        </div>
      )}
      {projector && !expanded && (
        <span className="sr-only" role="status">
          {message}
        </span>
      )}
    </div>
  );
}
