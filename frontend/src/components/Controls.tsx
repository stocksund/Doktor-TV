import { useEffect, useState } from 'react';
import {
  Check,
  Clock3,
  Dices,
  PartyPopper,
  Play,
  RotateCw,
  SlidersHorizontal,
  X,
} from 'lucide-react';
import { Button, Field } from './ui';
import type { Action, Effect, Frame, PartyState, Run, Settings } from '../types';
import { FRAMES } from './SideFrame';
import { timecode } from '../hooks/useParty';
import { DoctorControl } from './DoctorControl';
import { FunControl, LogoControl } from './FunControl';
import { AutoPhotoControl } from './AutoPhotoControl';

const effects: { value: Effect; label: string }[] = [
  { value: 'original', label: 'Original' },
  { value: 'mono', label: 'S/W' },
  { value: 'retro', label: 'Analog' },
  { value: 'disco', label: 'Disco' },
  { value: 'night', label: 'Nachtsicht' },
  { value: 'dream', label: 'Traumwelt' },
  { value: 'comic', label: 'Comic' },
];

interface ControlProps {
  state: PartyState;
  now: number;
  disabled: boolean;
  pending: Set<string>;
  action: Action;
  saveSettings: (patch: Partial<Settings>) => Promise<unknown>;
  run: Run;
  onSettings: () => void;
}

export function Controls({
  state,
  disabled,
  pending,
  saveSettings,
  run,
  onSettings,
}: ControlProps) {
  const [caption, setCaption] = useState(state.settings.caption);
  useEffect(() => setCaption(state.settings.caption), [state.settings.caption]);
  return (
    <div className="design-controls" aria-label="Bildgestaltung">
      <section className="control-section" aria-label="Einblendungen">
        <div className="mb-6 flex items-center justify-between">
          <h2>Einblendungen</h2>
          <SlidersHorizontal size={16} className="text-muted" />
        </div>
        <button className="identity-button" onClick={onSettings}>
          <span className="identity-avatar">
            {state.settings.graduate.slice(0, 1).toUpperCase()}
          </span>
          <span className="min-w-0 flex-1">
            <strong className="block truncate font-medium">{state.settings.graduate}</strong>
            <span className="block truncate text-sm text-muted">
              {state.settings.subtitle || 'Name & Titel bearbeiten'}
            </span>
          </span>
          <span className="text-xs text-muted">Ändern</span>
        </button>
        <div className="mt-4 flex items-center justify-between gap-3">
          <label htmlFor="identity-toggle" className="text-sm text-soft">
            Name &amp; Titel im Bild
          </label>
          <button
            id="identity-toggle"
            type="button"
            role="switch"
            aria-label="Name & Titel im Bild"
            aria-keyshortcuts="N"
            title="Name & Titel im Bild (N)"
            aria-checked={state.settings.show_identity}
            className="toggle-switch"
            disabled={disabled || pending.has('identity')}
            onClick={() =>
              void run('identity', () =>
                saveSettings({ show_identity: !state.settings.show_identity }),
              )
            }
          >
            <span />
          </button>
        </div>
        <p className="mt-2 text-xs leading-relaxed text-muted">
          {state.settings.show_identity
            ? 'Auf dem Bild und dem Beamer eingeblendet.'
            : 'Ausgeblendet. Name und Titel bleiben gespeichert.'}
        </p>
        <form
          id="caption-form"
          className="mt-6 space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            void run(
              'caption',
              () => saveSettings({ caption: caption.trim() }),
              'Einblendung aktualisiert.',
            );
          }}
        >
          <Field label="Nachricht auf dem Bild" htmlFor="caption-input">
            <textarea
              id="caption-input"
              className="input resize-none"
              rows={2}
              maxLength={100}
              placeholder="Dein Text …"
              value={caption}
              onChange={(event) => setCaption(event.target.value)}
            />
          </Field>
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs tabular-nums text-muted">{caption.length}/100</span>
            <div className="flex gap-1">
              {state.settings.caption && (
                <Button
                  variant="quiet"
                  aria-label="Einblendung entfernen"
                  disabled={disabled || pending.has('caption')}
                  onClick={() => void run('caption', () => saveSettings({ caption: '' }))}
                >
                  <X size={15} />
                </Button>
              )}
              <Button type="submit" disabled={disabled || pending.has('caption')}>
                <Check size={15} />
                Einblenden
              </Button>
            </div>
          </div>
        </form>
      </section>
      <section className="control-section" aria-label="Bildlook und Filterrahmen">
        <div className="mb-5 flex items-center justify-between">
          <h2>Bildlook & Filterrahmen</h2>
          <kbd>R</kbd>
        </div>
        <div>
          <Field label="Filterrahmen" htmlFor="frame-select">
            <select
              id="frame-select"
              className="input"
              value={state.settings.frame}
              aria-keyshortcuts="R"
              disabled={disabled || pending.has('frame')}
              onChange={(event) =>
                void run('frame', () => saveSettings({ frame: event.target.value as Frame }))
              }
            >
              {FRAMES.map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <p className="mt-2 text-xs leading-relaxed text-muted">
            Motive links und rechts, mit freier Bildmitte. Auf Vorschau und Beamer. Taste R wechselt
            den Rahmen.
          </p>
        </div>
        <div className="mt-6">
          <label className="mb-3 block text-sm text-soft">Bildlook</label>
          <div className="look-grid" role="group" aria-label="Bildlook wählen">
            {effects.map((effect) => (
              <button
                key={effect.value}
                className={`look-button ${state.settings.effect === effect.value ? 'selected' : ''}`}
                data-effect={effect.value}
                aria-pressed={state.settings.effect === effect.value}
                disabled={disabled || pending.has('effect')}
                onClick={() => void run('effect', () => saveSettings({ effect: effect.value }))}
              >
                <span className={`look-swatch look-${effect.value}`}>
                  <span />
                </span>
                <span>{effect.label}</span>
              </button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}

export function LiveControls({
  state,
  now,
  disabled,
  pending,
  action,
  saveSettings,
  run,
}: ControlProps) {
  return (
    <aside className="live-controls" aria-label="Party-Aktionen">
      <FunControl
        state={state}
        now={now}
        disabled={disabled}
        pending={pending}
        action={action}
        saveSettings={saveSettings}
        run={run}
      />
      <section className="control-section">
        <div className="mb-5 flex items-center justify-between">
          <h2>Aktionen</h2>
          <kbd>K</kbd>
        </div>
        <button
          id="confetti-button"
          aria-keyshortcuts="K"
          title="Konfetti (K)"
          className="confetti-button"
          disabled={disabled || pending.has('confetti')}
          onClick={() => void run('confetti', () => action('party/confetti'))}
        >
          <span className="confetti-icon">
            <PartyPopper size={20} strokeWidth={1.5} />
          </span>
          <span>
            <strong>Konfetti</strong>
            <small>Auf allen Anzeigen auslösen</small>
          </span>
          <span className="ml-auto text-lg text-muted">+</span>
        </button>
        <div className="mt-6 flex items-center justify-between gap-3">
          <span className="flex items-center gap-2 text-sm text-muted">
            <Clock3 size={15} />
            Party-Uhr
          </span>
          <div className="flex items-center gap-3">
            <span id="party-clock" className="font-mono text-sm tabular-nums text-soft">
              {timecode(state.started ? now - state.started : 0)}
            </span>
            <button
              id="party-start"
              className="icon-button"
              disabled={disabled || Boolean(state.started) || pending.has('clock')}
              aria-label={state.started ? 'Party-Uhr läuft' : 'Party-Uhr starten'}
              onClick={() => void run('clock', () => action('party/start'))}
            >
              {state.started ? <Check size={15} /> : <Play size={15} />}
            </button>
          </div>
        </div>
      </section>
      <DoctorControl
        state={state}
        disabled={disabled}
        pending={pending}
        saveSettings={saveSettings}
        run={run}
      />
    </aside>
  );
}

export function ExtraControls({
  state,
  now,
  disabled,
  pending,
  action,
  saveSettings,
  run,
}: ControlProps) {
  const remaining = state.challenge_end ? Math.max(0, Math.ceil(state.challenge_end - now)) : null;
  return (
    <div className="extra-controls" aria-label="Aufnahmen und weitere Einstellungen">
      <AutoPhotoControl
        state={state}
        now={now}
        disabled={disabled}
        pending={pending}
        saveSettings={saveSettings}
        run={run}
      />
      <LogoControl
        state={state}
        disabled={disabled}
        pending={pending}
        saveSettings={saveSettings}
        run={run}
      />
      <section className="control-section challenge-section">
        <div className="mb-4 flex items-center justify-between">
          <h2>Aufgabe für den Hut</h2>
          <Dices size={17} className="text-muted" />
        </div>
        {state.challenge ? (
          <>
            <h3 id="challenge-title" className="mb-2 text-base font-medium">
              {state.challenge.title}
            </h3>
            <p className="mb-4 text-sm leading-relaxed text-muted">{state.challenge.description}</p>
          </>
        ) : (
          <p className="mb-5 text-sm leading-relaxed text-muted">
            Wenn die Runde eine neue Idee braucht.
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <Button
            id="challenge-draw"
            disabled={disabled || pending.has('challenge')}
            onClick={() => void run('challenge', () => action('party/challenge'))}
          >
            <RotateCw size={14} />
            {state.challenge ? 'Andere Aufgabe' : 'Aufgabe ziehen'}
          </Button>
          {state.challenge && (
            <>
              <Button
                id="challenge-start"
                variant="quiet"
                disabled={disabled || (remaining !== null && remaining > 0) || pending.has('timer')}
                onClick={() => void run('timer', () => action('party/challenge-start'))}
              >
                {remaining !== null && remaining > 0 ? `${remaining} s` : 'Timer starten'}
              </Button>
              <button
                id="challenge-clear"
                className="icon-button ml-auto"
                aria-label="Aufgabe beenden"
                disabled={disabled}
                onClick={() => void run('challenge', () => action('party/challenge-clear'))}
              >
                <X size={15} />
              </button>
            </>
          )}
        </div>
        {state.challenge && (
          <p className="mt-3 text-xs text-muted" id="challenge-duration">
            {remaining === null
              ? state.challenge.duration
              : remaining > 0
                ? 'Timer läuft · auf dem Beamer sichtbar'
                : 'Zeit vorbei'}
          </p>
        )}
      </section>
    </div>
  );
}
