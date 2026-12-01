import { useEffect, useState } from 'react';
import { Camera, Check } from 'lucide-react';
import { Button, Field } from './ui';
import { timecode } from '../hooks/useParty';
import type { PartyState, Run, Settings } from '../types';

export function AutoPhotoControl({
  state,
  now,
  disabled,
  pending,
  saveSettings,
  run,
}: {
  state: PartyState;
  now: number;
  disabled: boolean;
  pending: Set<string>;
  saveSettings: (patch: Partial<Settings>) => Promise<unknown>;
  run: Run;
}) {
  const [minutes, setMinutes] = useState(String(state.settings.auto_photo_minutes));
  useEffect(
    () => setMinutes(String(state.settings.auto_photo_minutes)),
    [state.settings.auto_photo_minutes],
  );
  const enabled = state.settings.auto_photo_enabled;
  const interval = Number(minutes);
  const valid = Number.isInteger(interval) && interval >= 1 && interval <= 60;
  const busy = disabled || pending.has('auto-photo');
  const timer = state.auto_photo;
  const due = timer?.next_at !== null && timer?.next_at !== undefined && timer.next_at <= now;
  return (
    <section className="control-section" aria-label="Automatische Fotos">
      <div className="flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2">
          <Camera size={17} className="text-muted" />
          Automatische Fotos
        </h2>
        <button
          id="auto-photo-toggle"
          type="button"
          role="switch"
          aria-label="Automatische Fotos"
          aria-checked={enabled}
          className="toggle-switch"
          disabled={busy || (!enabled && !valid)}
          onClick={() =>
            void run('auto-photo', () =>
              saveSettings(
                enabled
                  ? { auto_photo_enabled: false }
                  : { auto_photo_enabled: true, auto_photo_minutes: interval },
              ),
            )
          }
        >
          <span />
        </button>
      </div>
      <p className="mt-3 text-sm leading-relaxed text-muted">
        Speichert regelmäßig ein aktuelles Blink-Kamerabild mit DOKTOR TV-Blende in der Galerie.
      </p>
      <form
        className="mt-4 space-y-3"
        id="auto-photo-form"
        onSubmit={(event) => {
          event.preventDefault();
          if (valid)
            void run(
              'auto-photo',
              () => saveSettings({ auto_photo_minutes: interval }),
              'Foto-Intervall gespeichert.',
            );
        }}
      >
        <Field label="Abstand in Minuten" htmlFor="auto-photo-minutes">
          <input
            id="auto-photo-minutes"
            className="input"
            type="number"
            inputMode="numeric"
            min={1}
            max={60}
            step={1}
            required
            value={minutes}
            disabled={busy}
            onChange={(event) => setMinutes(event.target.value)}
          />
        </Field>
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs text-muted">1 bis 60 Minuten</span>
          <Button
            type="submit"
            disabled={busy || !valid || interval === state.settings.auto_photo_minutes}
          >
            <Check size={14} />
            Übernehmen
          </Button>
        </div>
      </form>
      <p className="mt-4 text-xs leading-relaxed text-soft" id="auto-photo-status" role="status">
        {!enabled
          ? 'Ausgeschaltet'
          : due
            ? timer?.message || 'Foto wird aufgenommen …'
            : timer?.next_at
              ? `Nächstes Foto in ${timecode(Math.ceil(timer.next_at - now))}`
              : 'Automatische Fotos aktiv'}
      </p>
      {enabled && !due && timer?.message && (
        <p className="mt-2 text-xs text-muted">{timer.message}</p>
      )}
      {timer?.last_at && (
        <p className="mt-2 text-xs text-muted">
          Letztes automatisches Foto: {new Date(timer.last_at * 1000).toLocaleTimeString('de-DE')}
        </p>
      )}
      <p className="mt-3 text-xs leading-relaxed text-muted">
        Bei einer Kamerapause wartet die Aufnahme auf ein frisches Livebild. Läuft auch bei
        geschlossenem Browser, solange die Software läuft.
      </p>
    </section>
  );
}
