import { Camera, Hand, Newspaper, Stamp, Tv, X } from 'lucide-react';
import { Button, Field } from './ui';
import type { Action, PartyState, Run, Settings } from '../types';

export function FunControl({
  state,
  now,
  disabled,
  pending,
  action,
  saveSettings,
  run,
}: {
  state: PartyState;
  now: number;
  disabled: boolean;
  pending: Set<string>;
  action: Action;
  saveSettings: (patch: Partial<Settings>) => Promise<unknown>;
  run: Run;
}) {
  const countdown = Boolean(
    state.photobooth?.capturing || (state.photobooth?.ends_at && state.photobooth.ends_at > now),
  );
  const tricks = [
    { key: 'applause', label: 'Emoji-Regen', hotkey: 'E', Icon: Hand },
    { key: 'stamp', label: 'Bestanden!', hotkey: 'B', Icon: Stamp },
    { key: 'headline', label: 'Spruchmaschine', hotkey: 'S', Icon: Newspaper },
  ];
  return (
    <section className="control-section" aria-label="Party-Tricks">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2>Party-Tricks</h2>
        <span className="text-xs text-muted">Auch auf dem Beamer</span>
      </div>
      <div className="mb-4">
        <Field label="Fotos speichern als" htmlFor="photo-mode">
          <select
            id="photo-mode"
            className="input"
            value={state.settings.photo_mode}
            disabled={disabled || pending.has('photo-mode') || countdown}
            onChange={(event) =>
              void run('photo-mode', () =>
                saveSettings({ photo_mode: event.target.value as Settings['photo_mode'] }),
              )
            }
          >
            <option value="original">Originalfoto</option>
            <option value="effects">Foto mit Effekten</option>
          </select>
        </Field>
        <p className="mt-2 text-xs leading-relaxed text-muted">
          {state.settings.photo_mode === 'effects'
            ? 'Mit Bildlook, Rahmen, Texten, Doktor-Boxen und aktiven Party-Effekten. Gilt auch für P und automatische Fotos.'
            : 'Kamerabild mit gewählter Logo-Blende. Gilt für Schnappschüsse, Fotobox und automatische Fotos.'}
        </p>
      </div>
      <div className="party-tricks">
        {tricks.map(({ key, label, hotkey, Icon }) => (
          <Button
            key={key}
            id={`party-${key}`}
            aria-keyshortcuts={hotkey}
            title={`${label} (${hotkey})`}
            disabled={disabled || pending.has(key)}
            onClick={() => void run(key, () => action(`party/${key}`))}
          >
            <Icon size={17} />
            {label}
          </Button>
        ))}
        <Button
          id="party-photobooth"
          aria-keyshortcuts="F"
          title="Fotobox (F)"
          disabled={
            disabled ||
            countdown ||
            pending.has('photobooth') ||
            state.moments.length >= 100 ||
            (state.source === 'blink' && state.camera.status !== 'live')
          }
          onClick={() => void run('photobooth', () => action('party/photobooth'))}
        >
          <Camera size={17} />
          {countdown ? 'Bitte lächeln …' : '3–2–1 Fotobox'}
        </Button>
      </div>
      {state.party_effect && state.party_effect.ends_at > now && (
        <Button
          variant="quiet"
          className="mt-3 -ml-3"
          disabled={disabled}
          onClick={() => void run('effect-clear', () => action('party/effect-clear'))}
        >
          <X size={14} />
          Effekt beenden
        </Button>
      )}
      {state.photobooth?.error && (
        <p className="mt-3 text-xs text-[#edb2a7]" role="status">
          {state.photobooth.error}
        </p>
      )}
      <p className="mt-3 text-xs leading-relaxed text-muted">
        Die Fotobox zählt auf allen Anzeigen herunter und speichert dann ein Foto.
      </p>
    </section>
  );
}

export function LogoControl({
  state,
  disabled,
  pending,
  saveSettings,
  run,
}: {
  state: PartyState;
  disabled: boolean;
  pending: Set<string>;
  saveSettings: (patch: Partial<Settings>) => Promise<unknown>;
  run: Run;
}) {
  return (
    <section className="control-section" aria-label="Logo-Blende">
      <div className="flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2">
          <Tv size={17} className="text-muted" />
          Logo-Blende
        </h2>
        <button
          id="logo-toggle"
          type="button"
          role="switch"
          aria-label="Blink-Logo ausblenden"
          aria-checked={state.settings.hide_blink_logo}
          className="toggle-switch"
          disabled={disabled || pending.has('logo')}
          onClick={() =>
            void run('logo', () =>
              saveSettings({ hide_blink_logo: !state.settings.hide_blink_logo }),
            )
          }
        >
          <span />
        </button>
      </div>
      <p className="mt-3 text-sm leading-relaxed text-muted">
        Eine DOKTOR TV-Blende deckt das Blink-Logo oben links ab. Auch im Stream und in neuen
        Kamerafotos.
      </p>
      {state.settings.hide_blink_logo && (
        <div className="mt-4">
          <Field label="Größe der Blende" htmlFor="logo-size">
            <select
              id="logo-size"
              className="input"
              value={`${state.settings.logo_width}:${state.settings.logo_height}`}
              disabled={disabled || pending.has('logo')}
              onChange={(event) => {
                const [logo_width, logo_height] = event.target.value.split(':').map(Number);
                void run('logo', () => saveSettings({ logo_width, logo_height }));
              }}
            >
              <option value="11:10">Standard</option>
              <option value="14:12">Etwas größer</option>
              <option value="18:15">Groß</option>
              <option value="22:18">Extra groß</option>
              {!['11:10', '14:12', '18:15', '22:18'].includes(
                `${state.settings.logo_width}:${state.settings.logo_height}`,
              ) && (
                <option value={`${state.settings.logo_width}:${state.settings.logo_height}`}>
                  Eigene Größe
                </option>
              )}
            </select>
          </Field>
        </div>
      )}
    </section>
  );
}
