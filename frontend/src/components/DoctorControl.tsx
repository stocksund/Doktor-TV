import { useEffect, useRef, useState } from 'react';
import { ImagePlus, LoaderCircle, ScanFace } from 'lucide-react';
import { Button, Modal } from './ui';
import type { PartyState, Run, Settings } from '../types';

export function DoctorControl({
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
  const input = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<{ url: string; faces: number } | null>(null);
  useEffect(
    () => () => {
      if (preview) URL.revokeObjectURL(preview.url);
    },
    [preview],
  );
  const busy = pending.has('doctor') || pending.has('doctor-preview');

  function testFile(file: File | undefined) {
    if (!file) return;
    void run('doctor-preview', async () => {
      if (!['image/jpeg', 'image/png'].includes(file.type))
        throw new Error('Bitte ein JPEG- oder PNG-Bild auswählen.');
      if (file.size > 8_000_000) throw new Error('Das Bild darf höchstens 8 MB groß sein.');
      const response = await fetch('/api/doctor/preview', {
        method: 'POST',
        headers: { 'Content-Type': file.type, 'X-Hutcam-Control': '1' },
        body: file,
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Das Testbild konnte nicht verarbeitet werden.');
      }
      setPreview({
        url: URL.createObjectURL(await response.blob()),
        faces: Number(response.headers.get('X-Doctor-Faces') || 0),
      });
    });
  }

  return (
    <section className="control-section doctor-section" aria-label="Gesichtserkennung">
      <div className="flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2">
          <ScanFace size={17} className="text-muted" />
          Doktor-Modus
        </h2>
        <button
          id="doctor-toggle"
          type="button"
          role="switch"
          aria-checked={state.settings.doctor_enabled}
          aria-label="Doktor-Modus"
          aria-keyshortcuts="D"
          title="Doktor-Modus (D)"
          className="toggle-switch"
          disabled={disabled || busy || (!state.doctor.available && !state.settings.doctor_enabled)}
          onClick={() =>
            void run('doctor', () =>
              saveSettings({ doctor_enabled: !state.settings.doctor_enabled }),
            )
          }
        >
          <span />
        </button>
      </div>
      <p className="mt-3 text-sm leading-relaxed text-muted">
        Jedes erkannte Gesicht bekommt eine Box mit „Doktor“.
      </p>
      {state.doctor.error ? (
        <p className="mt-3 text-xs leading-relaxed text-[#edb2a7]" role="status">
          {state.doctor.error}
        </p>
      ) : !state.doctor.available ? (
        <p className="mt-3 text-xs leading-relaxed text-muted">
          Erkennung noch nicht verfügbar. Python-Pakete und Gesichtsmodell installieren.
        </p>
      ) : (
        state.settings.doctor_enabled && (
          <p className="mt-3 text-xs text-success" id="doctor-status">
            {state.source === 'demo'
              ? 'Aktiv · wartet auf Kamerabild'
              : 'Aktiv · alle sichtbaren Gesichter'}
          </p>
        )
      )}
      <input
        ref={input}
        id="doctor-test-file"
        type="file"
        accept="image/jpeg,image/png"
        className="hidden"
        onChange={(event) => {
          testFile(event.target.files?.[0]);
          event.target.value = '';
        }}
      />
      <Button
        id="doctor-preview"
        variant="quiet"
        className="mt-3 -ml-3"
        disabled={disabled || busy || !state.doctor.available}
        onClick={() => input.current?.click()}
      >
        {pending.has('doctor-preview') ? (
          <LoaderCircle size={15} className="animate-spin" />
        ) : (
          <ImagePlus size={15} />
        )}
        Mit Foto testen
      </Button>
      <Modal
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
        title="Doktor-Modus · Fototest"
        wide
      >
        {preview && (
          <>
            <p className="mb-4 text-sm text-soft" id="doctor-preview-count">
              {preview.faces} {preview.faces === 1 ? 'Gesicht erkannt' : 'Gesichter erkannt'}
            </p>
            <img
              id="doctor-preview-image"
              src={preview.url}
              alt="Fototest mit Doktor-Bounding-Boxes auf erkannten Gesichtern"
              className="max-h-[60dvh] w-full rounded-md bg-black object-contain"
            />
            <p className="mt-4 text-xs leading-relaxed text-muted">
              Das Foto wurde nur lokal verarbeitet und nicht gespeichert. „Doktor“ ist das
              festgelegte Party-Label.
            </p>
          </>
        )}
      </Modal>
    </section>
  );
}
