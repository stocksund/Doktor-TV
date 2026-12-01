import { Camera, Download, Image as ImageIcon, Trash2, X } from 'lucide-react';
import { useState } from 'react';
import { Button, Modal } from './ui';
import type { Action, Moment, Run } from '../types';

export function Gallery({
  moments,
  full = false,
  onAll,
  capture,
  action,
  run,
  disabled,
  captureDisabled,
}: {
  moments: Moment[];
  full?: boolean;
  onAll?: () => void;
  capture: () => void;
  action: Action;
  run: Run;
  disabled: boolean;
  captureDisabled: boolean;
}) {
  const [selected, setSelected] = useState<Moment | null>(null);
  const shown = full ? moments : moments.slice(0, 5);
  function remove(moment: Moment) {
    void run('delete', async () => {
      await action(`moments/${moment.id}`, {}, 'DELETE');
      setSelected((current) => (current?.id === moment.id ? null : current));
    });
  }
  return (
    <section className={`gallery ${full ? 'gallery-full' : ''}`} aria-label="Schnappschüsse">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h2>{full ? 'Galerie' : 'Schnappschüsse'}</h2>
          <span className="gallery-count">{moments.length}</span>
        </div>
        {!full && moments.length > 0 && (
          <button className="text-button" onClick={onAll}>
            Alle Bilder
          </button>
        )}
        {full && (
          <Button onClick={capture} disabled={captureDisabled}>
            <Camera size={16} />
            Schnappschuss
          </Button>
        )}
      </div>
      {shown.length ? (
        <div
          className={`grid gap-3 ${full ? 'grid-cols-2 md:grid-cols-3 xl:grid-cols-4' : 'grid-cols-2 sm:grid-cols-3 xl:grid-cols-5'}`}
        >
          {shown.map((moment) => (
            <div className="relative min-w-0" key={moment.id}>
              <button
                className="moment-tile group"
                type="button"
                onClick={() => setSelected(moment)}
                aria-label={`${moment.source === 'demo' ? 'Testbild' : 'Kamerabild'} von ${new Date(moment.created).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })} öffnen`}
              >
                <div className="relative overflow-hidden rounded-md bg-black">
                  <img
                    loading="lazy"
                    src={`/api/moments/${moment.id}`}
                    alt={
                      moment.source === 'demo'
                        ? 'Gespeichertes Testbild'
                        : `Schnappschuss von ${moment.name}`
                    }
                    className="aspect-video w-full object-cover transition-opacity group-hover:opacity-75"
                  />
                  {moment.source === 'demo' && <span className="moment-demo">TESTBILD</span>}
                </div>
                <div className="mt-2.5 flex justify-between gap-2 text-xs text-muted">
                  <span>
                    {new Date(moment.created).toLocaleTimeString('de-DE', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                  <span>
                    {moment.mode === 'effects' ? 'Mit Effekten' : <ImageIcon size={13} />}
                  </span>
                </div>
              </button>
              <button
                className="moment-remove"
                type="button"
                aria-label={`Schnappschuss von ${new Date(moment.created).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })} löschen`}
                title="Schnappschuss löschen"
                disabled={disabled}
                onClick={() => remove(moment)}
              >
                <X size={15} aria-hidden="true" />
              </button>
            </div>
          ))}
        </div>
      ) : (
        <div className="gallery-empty">
          <div className="empty-frame">
            <ImageIcon size={22} strokeWidth={1.3} />
          </div>
          <div>
            <h3>Noch keine Schnappschüsse</h3>
            <p>Das aktuelle Bild lässt sich jederzeit festhalten.</p>
          </div>
          <button
            className="icon-button ml-auto"
            aria-label="Ersten Schnappschuss aufnehmen"
            disabled={captureDisabled}
            onClick={capture}
          >
            <Camera size={19} />
          </button>
        </div>
      )}
      <p className="mt-4 text-xs text-muted">
        Lokal gespeichert · „Fotos speichern als“ bestimmt, ob Bildlook und Einblendungen im Foto
        enthalten sind. Effektfotos sind mit „Mit Effekten“ markiert.
      </p>
      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title={selected?.source === 'demo' ? 'Schnappschuss · Testbild' : 'Schnappschuss'}
        wide
      >
        {selected && (
          <>
            <img
              id="moment-detail-image"
              src={`/api/moments/${selected.id}`}
              alt="Gespeicherter Schnappschuss"
              className="aspect-video w-full rounded-md bg-black object-contain"
            />
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs text-muted">
                {selected.mode === 'effects' ? 'Foto mit Effekten' : 'Originalfoto'}
              </span>
              <a
                id="moment-download"
                className="button button-primary"
                href={`/api/moments/${selected.id}?download=true`}
                download
              >
                <Download size={16} />
                Herunterladen
              </a>
              <Button
                id="moment-delete"
                variant="danger"
                disabled={disabled}
                onClick={() => remove(selected)}
              >
                <Trash2 size={16} />
                Löschen
              </Button>
            </div>
          </>
        )}
      </Modal>
    </section>
  );
}
