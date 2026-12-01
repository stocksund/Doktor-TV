import { useEffect, useRef, useState } from 'react';
import { CameraOff, CircleHelp, Scan, X } from 'lucide-react';
import { Button } from './ui';
import type { PartyState } from '../types';
import { PartyOverlay } from './PartyOverlay';
import { AudioControl } from './AudioControl';
import { SideFrame } from './SideFrame';
import { drawConfetti } from '../confetti';

function Confetti({ at, snapshotAt }: { at?: number | null; snapshotAt?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    let frame = 0;
    const canvas = ref.current!;
    if (snapshotAt !== undefined) {
      if (at) drawConfetti(canvas, at, snapshotAt);
      return;
    }
    function burst(event?: Event) {
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      cancelAnimationFrame(frame);
      const start =
        (event as CustomEvent<{ at: number }> | undefined)?.detail?.at ?? at ?? Date.now() / 1000;
      function animate() {
        if (drawConfetti(canvas, start, Date.now() / 1000)) frame = requestAnimationFrame(animate);
      }
      frame = requestAnimationFrame(animate);
    }
    window.addEventListener('martinsnap:confetti', burst);
    if (at && Date.now() / 1000 - at < 220 / 60) burst();
    return () => {
      window.removeEventListener('martinsnap:confetti', burst);
      cancelAnimationFrame(frame);
    };
  }, [at, snapshotAt]);
  return <canvas ref={ref} className="confetti-layer" aria-hidden="true" />;
}

export function Stage({
  state,
  projector,
  now,
  onSetup,
  onHelp,
  onExit,
  snapshotImage,
}: {
  state: PartyState;
  projector: boolean;
  now: number;
  onSetup: () => void;
  onHelp: () => void;
  onExit: () => void;
  snapshotImage?: string;
}) {
  const { camera, settings } = state;
  const demo = state.source === 'demo';
  const live = !demo && camera.status === 'live';
  const [imageError, setImageError] = useState(false);
  const [toolsAwake, setToolsAwake] = useState(true);
  const toolsTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  function wakeTools() {
    if (!projector) return;
    setToolsAwake(true);
    clearTimeout(toolsTimer.current);
    toolsTimer.current = setTimeout(() => setToolsAwake(false), 2800);
  }
  useEffect(() => {
    if (projector) toolsTimer.current = setTimeout(() => setToolsAwake(false), 2800);
    return () => clearTimeout(toolsTimer.current);
  }, [projector]);
  useEffect(() => setImageError(false), [camera.status, camera.selected]);
  const waiting = ['connecting', 'reconnecting'].includes(camera.status);
  const retrySeconds = camera.retry_at ? Math.max(0, Math.ceil(camera.retry_at - now)) : null;
  const remaining = state.challenge_end ? Math.max(0, Math.ceil(state.challenge_end - now)) : null;
  return (
    <section
      id="stage"
      className={`stage effect-${settings.effect} ${demo && !state.demo_playing ? 'paused' : ''} ${projector ? 'stage-projector' : ''} ${snapshotImage ? 'stage-snapshot' : ''}`}
      aria-label={demo ? 'Testbild-Vorschau' : 'Kameravorschau'}
      onPointerMove={wakeTools}
      onPointerDown={wakeTools}
    >
      <div className="stage-media">
        {demo && (
          <div className="test-signal" id="demo-scene">
            <img
              src="/demo.svg"
              className="test-pattern"
              alt="MartinSnap Testbild mit Graustufen und Ausrichtungskreuz, kein Kamerabild"
            />
            <div className="test-center">
              <span className="test-kicker">MARTINSNAP / TESTSIGNAL</span>
              <h2>
                Bild steht.
                <br />
                Hut fehlt noch.
              </h2>
              <span className="test-source">
                {state.demo_playing ? 'Demo aktiv' : 'Demo pausiert'}
                <span>Kein Kamerabild</span>
              </span>
            </div>
            {state.demo_playing && <div className="signal-scan" aria-hidden="true" />}
          </div>
        )}
        {live && !imageError && (
          <img
            id="live-scene"
            className="live-image"
            src={snapshotImage || '/api/stream.mjpeg'}
            alt="Livebild der Blink-Hutkamera"
            onError={() => setImageError(true)}
          />
        )}
      </div>
      <div className="stage-topline">
        <span className={`on-air ${live && !imageError ? 'is-live' : ''}`} id="stage-badge">
          <span />
          {demo ? 'TESTBILD' : live && !imageError ? 'LIVE' : waiting ? 'VERBINDET' : 'OFFLINE'}
        </span>
        <span className="stage-source">{demo ? 'DEMO' : camera.selected || 'BLINK OUTDOOR'}</span>
      </div>
      {state.doctor.enabled && !state.doctor.error && live && !imageError && (
        <span className="doctor-video-badge">GESICHT → DOKTOR</span>
      )}
      {!demo && (!live || imageError) && (
        <div className="stream-placeholder" id="stream-placeholder">
          {waiting ? (
            <Scan size={30} strokeWidth={1.3} className="text-muted" />
          ) : (
            <CameraOff size={30} strokeWidth={1.3} className="text-muted" />
          )}
          <h3>
            {imageError
              ? 'Videobild unterbrochen'
              : waiting
                ? 'Verbindung wird aufgebaut'
                : camera.auth === 'connected'
                  ? 'Kein Livebild'
                  : 'Keine Kamera verbunden'}
          </h3>
          <p>
            {imageError
              ? 'Live-Ansicht stoppen und erneut starten.'
              : retrySeconds !== null
                ? `Neue Blink-Sitzung in ${retrySeconds} Sekunden.`
                : camera.message}
          </p>
          {camera.last_error && !imageError && <p role="status">{camera.last_error}</p>}
          {!waiting && <Button onClick={onSetup}>Kamera einrichten</Button>}
        </div>
      )}
      {(demo || (live && !imageError)) && <SideFrame variant={settings.frame} />}
      {settings.show_identity && (demo || (live && !imageError)) && (
        <div className="lower-third">
          <span className="lower-marker" aria-hidden="true" />
          <div className="lower-copy">
            <h3 id="graduate-name">{settings.graduate}</h3>
            {settings.subtitle && <p>{settings.subtitle}</p>}
          </div>
        </div>
      )}
      {settings.caption && (
        <div id="stage-caption" className="stage-caption">
          {settings.caption}
        </div>
      )}
      <div className="stage-bottomline">
        <span>{demo ? 'VORSCHAU' : 'DOKTOR TV'}</span>
        <span className="tabular-nums">{new Date(now * 1000).toLocaleTimeString('de-DE')}</span>
      </div>
      {projector && !snapshotImage && state.challenge && (
        <div className="projector-challenge" id="projector-challenge">
          <span>AUFGABE</span>
          <h3>{state.challenge.title}</h3>
          <p>{state.challenge.description}</p>
          <strong>
            {remaining === null
              ? state.challenge.duration
              : remaining > 0
                ? `${remaining} s`
                : 'Zeit vorbei'}
          </strong>
        </div>
      )}
      <Confetti at={state.confetti_at} snapshotAt={snapshotImage ? now : undefined} />
      <PartyOverlay state={state} now={now} snapshot={Boolean(snapshotImage)} />
      {projector && !snapshotImage && (
        <div
          className="stage-tools"
          data-awake={toolsAwake}
          role="group"
          aria-label="Beamer-Steuerung"
        >
          <AudioControl state={state} projector />
          <button
            className="stage-tool"
            onClick={onHelp}
            aria-label="Anleitung öffnen"
            aria-keyshortcuts="H"
            title="Anleitung & Tastenkürzel (H)"
          >
            <CircleHelp size={17} />
          </button>
          <button
            className="stage-tool"
            onClick={onExit}
            aria-label="Beamer-Modus verlassen"
            title="Beamer verlassen (Esc)"
          >
            <X size={17} />
          </button>
        </div>
      )}
    </section>
  );
}
