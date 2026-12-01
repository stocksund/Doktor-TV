import { useEffect, useState } from 'react';
import { Camera, Check, Link2, LoaderCircle, LogOut, ShieldCheck } from 'lucide-react';
import { Button, Field, Modal } from './ui';
import type { Action, PartyState, Run, Settings } from '../types';

export function CameraDialog({
  open,
  onClose,
  state,
  action,
  run,
  connected,
}: {
  open: boolean;
  onClose: () => void;
  state: PartyState;
  action: Action;
  run: Run;
  connected: boolean;
}) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const { camera } = state;
  useEffect(() => {
    if (!open) {
      setPassword('');
      setCode('');
      setError('');
    }
  }, [open]);

  async function authenticate(verify = false) {
    setBusy(true);
    setError('');
    const secret = verify ? code : password;
    setPassword('');
    setCode('');
    try {
      await action(
        verify ? 'blink/verify' : 'blink/login',
        verify ? { code: secret } : { username: email, password: secret },
      );
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Verbindung fehlgeschlagen.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal open={open} onClose={onClose} title="Bildquelle">
      <div className="source-tabs" role="group" aria-label="Bildquelle wählen">
        <button
          data-source="demo"
          aria-pressed={state.source === 'demo'}
          disabled={busy || !connected}
          onClick={() => void run('source', () => action('source', { source: 'demo' }))}
        >
          Testbild
        </button>
        <button
          data-source="blink"
          aria-pressed={state.source === 'blink'}
          disabled={busy || !connected}
          onClick={() => void run('source', () => action('source', { source: 'blink' }))}
        >
          <Camera size={16} />
          Blink Outdoor
        </button>
      </div>
      {state.source === 'demo' ? (
        <div className="py-5">
          <div className="mb-5 overflow-hidden rounded-md border border-line">
            <img
              src="/demo.svg"
              className="aspect-video w-full object-cover"
              alt="Vorschau des MartinSnap-Testbilds"
            />
          </div>
          <h3 className="mb-2 font-medium">Regie ohne Kamera testen</h3>
          <p className="text-sm leading-relaxed text-muted">
            Einblendungen, Schnappschüsse und Beamer-Ausgabe funktionieren auch mit dem Testbild.
          </p>
          <Button className="mt-6 w-full" onClick={onClose}>
            Zurück zur Regie
          </Button>
        </div>
      ) : (
        <div id="blink-setup">
          <p className="mb-6 mt-5 text-sm leading-relaxed text-muted">
            Blink Outdoor nutzt begrenzte Live-Sitzungen. Zwischen Wiederverbindungen kann das Bild
            kurz aussetzen. Kameraton lässt sich in Regie und Beamer separat einschalten.
          </p>
          {camera.auth === 'two_factor' ? (
            <form
              id="verify-form"
              className="space-y-5"
              onSubmit={(event) => {
                event.preventDefault();
                void authenticate(true);
              }}
            >
              <div className="flex items-center gap-3 text-soft">
                <ShieldCheck size={20} />
                <p className="text-sm">Bestätigungscode von Blink eingeben.</p>
              </div>
              <p className="text-xs leading-relaxed text-muted">
                Nach der Bestätigung wird die Anmeldung auf diesem Gerät für die nächsten Starts
                gespeichert.
              </p>
              <Field label="Bestätigungscode" htmlFor="blink-code">
                <input
                  id="blink-code"
                  className="input font-mono tracking-[.25em]"
                  type="text"
                  autoComplete="one-time-code"
                  inputMode="numeric"
                  pattern="[0-9]{6,8}"
                  minLength={6}
                  maxLength={8}
                  value={code}
                  onChange={(event) => setCode(event.target.value)}
                  placeholder="000000"
                  required
                />
              </Field>
              <Button
                type="submit"
                className="w-full"
                variant="primary"
                disabled={busy || !connected}
              >
                {busy ? <LoaderCircle size={16} className="animate-spin" /> : <Check size={16} />}
                Code bestätigen
              </Button>
              <Button
                id="login-restart"
                variant="quiet"
                disabled={busy || !connected}
                onClick={() => void run('disconnect', () => action('blink/disconnect'))}
              >
                Neu anmelden
              </Button>
            </form>
          ) : camera.auth === 'connected' ? (
            <div id="camera-connected" className="space-y-5">
              <div className="flex items-center gap-2 text-sm text-success">
                <Check size={17} />
                Blink-Konto verbunden
              </div>
              <Field label="Kamera auswählen" htmlFor="camera-select">
                <select
                  id="camera-select"
                  className="input"
                  value={camera.selected || ''}
                  disabled={busy || !connected}
                  onChange={(event) =>
                    void run('camera', () => action('blink/select', { name: event.target.value }))
                  }
                >
                  {!camera.cameras.length && <option value="">Keine Kamera gefunden</option>}
                  {camera.cameras.map((cam) => (
                    <option key={cam.name} value={cam.name}>
                      {cam.name}
                    </option>
                  ))}
                </select>
              </Field>
              {camera.cameras.find((cam) => cam.name === camera.selected)?.battery && (
                <p className="text-sm text-muted">
                  Batterie: {camera.cameras.find((cam) => cam.name === camera.selected)?.battery}
                </p>
              )}
              <Button
                id="camera-start"
                variant="primary"
                className="w-full"
                disabled={!camera.selected || busy || !connected}
                onClick={() =>
                  void run('stream', async () => {
                    await action('stream/start');
                    onClose();
                  })
                }
              >
                <Link2 size={16} />
                Live-Ansicht starten
              </Button>
              <Button
                id="camera-disconnect"
                variant="quiet"
                disabled={busy || !connected}
                onClick={() => void run('disconnect', () => action('blink/disconnect'))}
              >
                <LogOut size={15} />
                Konto trennen
              </Button>
            </div>
          ) : (
            <form
              id="login-form"
              className="space-y-5"
              onSubmit={(event) => {
                event.preventDefault();
                void authenticate();
              }}
            >
              <Field label="E-Mail-Adresse" htmlFor="blink-email">
                <input
                  id="blink-email"
                  className="input"
                  type="email"
                  autoComplete="username"
                  maxLength={254}
                  placeholder="E-Mail deines Blink-Kontos"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  required
                />
              </Field>
              <Field label="Passwort" htmlFor="blink-password">
                <input
                  id="blink-password"
                  className="input"
                  type="password"
                  autoComplete="current-password"
                  maxLength={512}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
              </Field>
              <Button
                type="submit"
                id="login-button"
                className="w-full"
                variant="primary"
                disabled={busy || !connected}
              >
                {busy ? <LoaderCircle size={16} className="animate-spin" /> : <Link2 size={16} />}
                {busy ? 'Verbinden …' : 'Mit Blink verbinden'}
              </Button>
              <p className="text-xs text-muted">
                Passwort und Bestätigungscode werden hier nicht gespeichert. Die bestätigte Sitzung
                wird für die nächsten Starts auf diesem Gerät gemerkt.
              </p>
            </form>
          )}
          {error && (
            <p className="inline-error mt-5" role="alert">
              {error}
            </p>
          )}
          {camera.remember_error && (
            <p className="inline-error mt-5" role="status">
              {camera.remember_error}
            </p>
          )}
          {camera.remembered && (
            <div className="mt-5 border-t border-line pt-4">
              <p className="text-xs leading-relaxed text-muted" id="camera-remembered">
                Anmeldung auf diesem Gerät gespeichert. „Konto trennen“ behält sie für den nächsten
                Start.
              </p>
              <Button
                id="camera-forget"
                variant="quiet"
                className="mt-2 -ml-3"
                disabled={busy || !connected}
                onClick={() => void run('forget', () => action('blink/forget'))}
              >
                <LogOut size={15} />
                Abmelden &amp; Gerät vergessen
              </Button>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}

export function SettingsDialog({
  open,
  onClose,
  settings,
  saveSettings,
  run,
  disabled,
}: {
  open: boolean;
  onClose: () => void;
  settings: Settings;
  saveSettings: (patch: Partial<Settings>) => Promise<unknown>;
  run: Run;
  disabled: boolean;
}) {
  const [name, setName] = useState(settings.graduate);
  const [subtitle, setSubtitle] = useState(settings.subtitle);
  useEffect(() => {
    if (open) {
      setName(settings.graduate);
      setSubtitle(settings.subtitle);
    }
  }, [open, settings.graduate, settings.subtitle]);
  return (
    <Modal open={open} onClose={onClose} title="Name & Titel">
      <form
        id="settings-form"
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          void run('settings', async () => {
            await saveSettings({
              graduate: name.trim() || 'Abschlussfeier',
              subtitle: subtitle.trim(),
            });
            onClose();
          });
        }}
      >
        <p className="text-sm leading-relaxed text-muted">
          Mit „Name &amp; Titel im Bild“ unter Einblendungen kannst du diese Angaben unten links
          ein- oder ausblenden. Die Texte bleiben auch ausgeschaltet gespeichert.
        </p>
        <Field label="Name" htmlFor="graduate-input">
          <input
            id="graduate-input"
            className="input"
            maxLength={48}
            value={name}
            onChange={(event) => setName(event.target.value)}
            required
          />
        </Field>
        <Field label="Titel oder Zusatz (optional)" htmlFor="subtitle-input">
          <input
            id="subtitle-input"
            className="input"
            maxLength={64}
            value={subtitle}
            onChange={(event) => setSubtitle(event.target.value)}
            placeholder="z. B. Abschlussfeier 2026"
          />
        </Field>
        <Button type="submit" variant="primary" className="w-full" disabled={disabled}>
          Übernehmen
        </Button>
      </form>
    </Modal>
  );
}
