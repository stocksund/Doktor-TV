import { useEffect, useState } from 'react';
import {
  Camera,
  ChevronDown,
  CircleHelp,
  ExternalLink,
  Image as ImageIcon,
  Monitor,
  Pause,
  Play,
  Radio,
  Settings2,
  Video,
  WifiOff,
  X,
} from 'lucide-react';
import { useClock, useParty } from './hooks/useParty';
import { Brand, Button } from './components/ui';
import { Stage } from './components/Stage';
import { AudioControl } from './components/AudioControl';
import { Controls, ExtraControls, LiveControls } from './components/Controls';
import { Gallery } from './components/Gallery';
import { CameraDialog, SettingsDialog } from './components/Dialogs';
import { KeyboardHelp } from './components/KeyboardHelp';
import { SHORTCUTS } from './shortcuts';
import { FRAMES } from './components/SideFrame';

export default function App() {
  const { state, connected, pending, action, saveSettings, run, notice, notify, dismiss, offset } =
    useParty();
  const now = useClock(offset);
  const [tab, setTab] = useState<'regie' | 'gallery'>('regie');
  const [dialog, setDialog] = useState<'camera' | 'settings' | null>(null);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [helpTab, setHelpTab] = useState<'guide' | 'shortcuts'>('guide');
  const [projector, setProjector] = useState(
    () => new URLSearchParams(location.search).get('display') === '1',
  );

  useEffect(() => {
    document.body.classList.toggle('projecting', projector);
    return () => document.body.classList.remove('projecting');
  }, [projector]);
  function openProjector() {
    const windowRef = window.open('/?display=1', 'martinsnap-beamer');
    notify(
      windowRef
        ? 'Ausgabe geöffnet. Auf den Beamer ziehen und F11 drücken.'
        : 'Fenster blockiert. Pop-ups für localhost erlauben.',
      !windowRef,
    );
  }
  const capture = () =>
    void run(
      'snapshot',
      () => action('moments'),
      state?.source === 'demo' ? 'Testbild gespeichert.' : 'Schnappschuss gespeichert.',
    );
  const canCapture =
    connected &&
    !pending.has('snapshot') &&
    Boolean(state && (state.source === 'demo' || state.camera.status === 'live'));
  const active =
    state &&
    (state.source === 'demo'
      ? state.demo_playing
      : ['live', 'connecting', 'reconnecting'].includes(state.camera.status));
  const live = state?.source === 'blink' && state.camera.status === 'live';

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      const target = event.target instanceof Element ? event.target : null;
      if (
        event.defaultPrevented ||
        event.isComposing ||
        event.ctrlKey ||
        event.altKey ||
        event.metaKey ||
        event.repeat ||
        dialog ||
        shortcutsOpen ||
        document.querySelector('dialog[open]') ||
        (target instanceof HTMLElement && target.isContentEditable) ||
        target?.closest('input,textarea,select,[role="textbox"]')
      )
        return;
      if (event.key === 'Escape') {
        if (projector) {
          event.preventDefault();
          setProjector(false);
          history.replaceState(null, '', '/');
        }
        return;
      }
      const key = event.key.toUpperCase();
      if (key === 'H' || key === '?') {
        event.preventDefault();
        setHelpTab('shortcuts');
        setShortcutsOpen(true);
        return;
      }
      const command = SHORTCUTS.find((item) => item.key === key);
      if (!command || !connected || !state) return;
      event.preventDefault();
      switch (command.action) {
        case 'frame': {
          const next =
            FRAMES[
              (FRAMES.findIndex((frame) => frame.value === state.settings.frame) + 1) %
                FRAMES.length
            ];
          void run(
            'frame',
            () => saveSettings({ frame: next.value }),
            `Filterrahmen: ${next.label}.`,
          );
          break;
        }
        case 'doctor':
          if (!state.doctor.available && !state.settings.doctor_enabled) {
            notify('Gesichtserkennung ist gerade nicht verfügbar.', true);
            return;
          }
          void run(
            'doctor',
            () => saveSettings({ doctor_enabled: !state.settings.doctor_enabled }),
            `Doktor-Modus ${state.settings.doctor_enabled ? 'ausgeschaltet' : 'eingeschaltet'}.`,
          );
          break;
        case 'identity':
          void run(
            'identity',
            () => saveSettings({ show_identity: !state.settings.show_identity }),
            `Name & Titel ${state.settings.show_identity ? 'ausgeblendet' : 'eingeblendet'}.`,
          );
          break;
        case 'snapshot':
          if (!canCapture) {
            notify('Für ein Foto muss ein Testbild oder ein Livebild verfügbar sein.', true);
            return;
          }
          capture();
          break;
        default:
          void run(command.action, () => action(`party/${command.action}`));
      }
    }
    document.addEventListener('keydown', shortcut);
    return () => document.removeEventListener('keydown', shortcut);
  }, [
    action,
    connected,
    dialog,
    shortcutsOpen,
    projector,
    run,
    state,
    saveSettings,
    notify,
    canCapture,
    capture,
  ]);

  if (!state)
    return (
      <div className="min-h-dvh">
        <header className="topbar">
          <Brand />
        </header>
        <main className="mx-auto max-w-3xl px-6 py-24">
          <h1 className="mb-4 text-2xl font-medium">Regie verbinden</h1>
          <p className="text-muted">
            {notice?.message || 'Verbindung zum lokalen Server wird hergestellt …'}
          </p>
          <Button className="mt-6" onClick={() => location.reload()}>
            Erneut versuchen
          </Button>
        </main>
      </div>
    );

  const controlProps = {
    state,
    now,
    disabled: !connected,
    pending,
    action,
    saveSettings,
    run,
    onSettings: () => setDialog('settings'),
  };

  return (
    <>
      <a href="#main" className="skip-link">
        Zum Inhalt
      </a>
      {!projector && (
        <header className="topbar">
          <Brand />
          <nav aria-label="Hauptnavigation" className="main-nav">
            <button
              aria-current={tab === 'regie' ? 'page' : undefined}
              onClick={() => setTab('regie')}
            >
              <Radio size={16} />
              Regie
            </button>
            <button
              aria-current={tab === 'gallery' ? 'page' : undefined}
              onClick={() => setTab('gallery')}
            >
              <ImageIcon size={16} />
              Galerie
              {state.moments.length > 0 && (
                <span className="nav-count">{state.moments.length}</span>
              )}
            </button>
          </nav>
          <div className="topbar-right">
            <button
              className="icon-button help-button"
              onClick={() => {
                setHelpTab('guide');
                setShortcutsOpen(true);
              }}
              aria-label="Anleitung öffnen"
              aria-keyshortcuts="H"
              title="Anleitung & Tastenkürzel (H)"
            >
              <CircleHelp size={19} />
              <span className="hidden lg:inline text-xs">Anleitung</span>
            </button>
            <span className={`connection ${connected ? 'connected' : ''}`} id="connection">
              {connected ? (
                <>
                  <span />
                  Lokal verbunden
                </>
              ) : (
                <>
                  <WifiOff size={14} />
                  Offline
                </>
              )}
            </span>
            <button
              className="icon-button"
              data-open="settings"
              onClick={() => setDialog('settings')}
              aria-label="Name und Titel bearbeiten"
            >
              <Settings2 size={19} />
            </button>
          </div>
        </header>
      )}

      {projector ? (
        <Stage
          state={state}
          projector
          now={now}
          onSetup={() => setDialog('camera')}
          onHelp={() => {
            setHelpTab('guide');
            setShortcutsOpen(true);
          }}
          onExit={() => {
            setProjector(false);
            history.replaceState(null, '', '/');
          }}
        />
      ) : (
        <main id="main" className="workspace">
          <div className="workspace-heading">
            <div>
              <p className="page-kicker">MARTINSNAP STUDIO</p>
              <h1>{tab === 'regie' ? 'Regie' : 'Galerie'}</h1>
            </div>
            <Button id="projector" onClick={openProjector}>
              <Monitor size={16} />
              <span>Beamer-Ausgabe</span>
              <ExternalLink size={13} className="text-muted" />
            </Button>
          </div>
          {!connected && (
            <div className="offline-banner" role="status">
              <WifiOff size={17} />
              Verbindung zum lokalen Server unterbrochen. Wiederverbindung läuft.
            </div>
          )}
          {tab === 'regie' ? (
            <div className="studio-grid">
              <div className="preview-panel">
                <div className="preview-toolbar">
                  <div className="flex items-center gap-3">
                    <span className="camera-glyph">
                      <Video size={18} strokeWidth={1.5} />
                    </span>
                    <h2>Hutkamera</h2>
                    <span className={`source-indicator ${live ? 'source-live' : ''}`}>
                      {live
                        ? 'Live'
                        : state.source === 'demo'
                          ? 'Demo'
                          : active
                            ? 'Verbindet'
                            : 'Offline'}
                    </span>
                  </div>
                  <button
                    className="source-button"
                    data-open="camera"
                    onClick={() => setDialog('camera')}
                  >
                    {state.source === 'demo'
                      ? 'Testbild'
                      : state.camera.selected || 'Blink Outdoor'}
                    <ChevronDown size={14} />
                  </button>
                </div>
                <Stage
                  state={state}
                  projector={false}
                  now={now}
                  onSetup={() => setDialog('camera')}
                  onHelp={() => {
                    setHelpTab('guide');
                    setShortcutsOpen(true);
                  }}
                  onExit={() => {}}
                />
                <div className="transport">
                  <div className="flex items-center gap-2">
                    <Button
                      id="stream-toggle"
                      variant={active ? 'default' : 'primary'}
                      disabled={!connected || pending.has('stream')}
                      onClick={() =>
                        void run('stream', () => action(`stream/${active ? 'stop' : 'start'}`))
                      }
                    >
                      {active ? <Pause size={15} /> : <Play size={15} />}
                      {state.source === 'demo'
                        ? active
                          ? 'Pausieren'
                          : 'Abspielen'
                        : active
                          ? 'Stoppen'
                          : 'Live starten'}
                    </Button>
                    <Button
                      id="snapshot"
                      aria-keyshortcuts="P"
                      aria-label="Schnappschuss aufnehmen"
                      disabled={!canCapture}
                      onClick={capture}
                    >
                      <Camera size={16} />
                      <span className="hidden sm:inline">Schnappschuss</span>
                    </Button>
                  </div>
                  <span className="transport-meta">
                    {state.source === 'demo' ? 'Testsignal' : 'Blink Outdoor'}
                    <span className="meta-divider" />
                    16:9
                    <span className="meta-divider" />
                    Ton optional
                  </span>
                </div>
                <AudioControl state={state} />
                <div className="source-note">
                  <CircleHelp size={14} />
                  <p>
                    {state.source === 'demo'
                      ? 'Testbild aktiv. Für das Kamerabild eine Blink-Kamera verbinden.'
                      : state.camera.message}
                  </p>
                  <button onClick={() => setDialog('camera')}>
                    {state.source === 'demo' ? 'Kamera verbinden' : 'Bildquelle'}
                  </button>
                </div>
              </div>
              <LiveControls {...controlProps} />
              <Controls {...controlProps} />
              <ExtraControls {...controlProps} />
              <div className="studio-gallery">
                <Gallery
                  moments={state.moments}
                  onAll={() => setTab('gallery')}
                  capture={capture}
                  action={action}
                  run={run}
                  disabled={!connected || pending.has('delete')}
                  captureDisabled={!canCapture}
                />
              </div>
            </div>
          ) : (
            <Gallery
              moments={state.moments}
              full
              capture={capture}
              action={action}
              run={run}
              disabled={!connected || pending.has('delete')}
              captureDisabled={!canCapture}
            />
          )}
          <footer className="workspace-footer">
            <span>
              MartinSnap<span className="footer-divider">/</span>Abschlussfeier
            </span>
            <span>
              Privat auf diesem Rechner<span className="footer-divider">·</span>
              <span className="font-mono tabular-nums">
                {new Date(now * 1000).toLocaleTimeString('de-DE')}
              </span>
            </span>
          </footer>
        </main>
      )}

      <KeyboardHelp
        open={shortcutsOpen}
        initialTab={helpTab}
        onClose={() => setShortcutsOpen(false)}
      />
      <CameraDialog
        open={dialog === 'camera'}
        onClose={() => setDialog(null)}
        state={state}
        action={action}
        run={run}
        connected={connected}
      />
      <SettingsDialog
        open={dialog === 'settings'}
        onClose={() => setDialog(null)}
        settings={state.settings}
        saveSettings={saveSettings}
        run={run}
        disabled={!connected || pending.has('settings')}
      />
      {notice && (
        <div
          id="toast"
          role={notice.error ? 'alert' : 'status'}
          className={`toast ${notice.error ? 'toast-error' : ''}`}
        >
          <span>{notice.message}</span>
          <button onClick={dismiss} aria-label="Meldung schließen">
            <X size={15} />
          </button>
        </div>
      )}
    </>
  );
}
