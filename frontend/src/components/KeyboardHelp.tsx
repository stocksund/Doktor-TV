import { useEffect, useState } from 'react';
import { Modal } from './ui';
import { SHORTCUTS } from '../shortcuts';

export function KeyboardHelp({
  open,
  initialTab,
  onClose,
}: {
  open: boolean;
  initialTab: 'guide' | 'shortcuts';
  onClose: () => void;
}) {
  const [tab, setTab] = useState(initialTab);
  useEffect(() => {
    if (open) setTab(initialTab);
  }, [open, initialTab]);
  return (
    <Modal open={open} onClose={onClose} title="Anleitung & Tastenkürzel">
      <div className="help-tabs" role="group" aria-label="Hilfethema">
        <button type="button" aria-pressed={tab === 'guide'} onClick={() => setTab('guide')}>
          Bedienung
        </button>
        <button
          type="button"
          aria-pressed={tab === 'shortcuts'}
          onClick={() => setTab('shortcuts')}
        >
          Tastenkürzel
        </button>
      </div>
      {tab === 'guide' ? (
        <div className="usage-guide">
          <p>
            Deine kurze Anleitung für DOKTOR TV. Starte mit dem Testbild und verbinde danach die
            Hutkamera.
          </p>
          <ol>
            <li>
              <strong>Bildquelle wählen</strong>
              <p>
                Das Testbild funktioniert sofort. Für die Kamera oben rechts an der Vorschau
                „Bildquelle“ öffnen, „Blink Outdoor“ wählen und anmelden. Einen angeforderten
                Bestätigungscode dort eingeben, dann Kamera auswählen und „Live starten“ drücken.
              </p>
            </li>
            <li>
              <strong>Bild gestalten</strong>
              <p>
                Auf großen Monitoren steht die Bildgestaltung links, die Vorschau in der Mitte und
                die Party-Steuerung rechts. Automatische Fotos, Logo-Blende und Aufgaben findest du
                darunter. Auf kleineren Bildschirmen folgen die Bereiche untereinander.
              </p>
              <p>
                Unter „Einblendungen“ Name und Titel bearbeiten und bei Bedarf einschalten.
                „Bildlook“ verändert die Farben. „Filterrahmen“ setzt Doktorhüte, Disco-Motive oder
                Laborsymbole an beide Bildränder; die Mitte bleibt frei.
              </p>
            </li>
            <li>
              <strong>Party starten</strong>
              <p>
                Emoji-Regen, Konfetti, Stempel und Sprüche lassen sich per Button oder Taste
                auslösen. Der Doktor-Modus markiert erkannte Gesichter. Mit „Effekt beenden“ oder X
                stoppst du den aktuellen Party-Effekt.
              </p>
            </li>
            <li>
              <strong>Beamer nutzen</strong>
              <p>
                „Beamer-Ausgabe“ öffnet ein eigenes Fenster. Auf den Beamer ziehen und mit F11 das
                Browser-Vollbild aktivieren. Einmal ins Fenster klicken, dann funktionieren die
                Tasten direkt dort. Die kleine Leiste oben rechts blendet sich nach kurzer Zeit
                vollständig aus. Mausbewegung, kurzes Antippen des Bildes oder Tab machen sie wieder
                sichtbar. H öffnet die Tastenübersicht; Esc schließt zuerst einen offenen Dialog und
                verlässt sonst den Beamer-Modus.
              </p>
            </li>
            <li>
              <strong>Ton und Fotos</strong>
              <p>
                Das Lautsprechersymbol schaltet Kameraton ein oder aus; daneben öffnest du die
                Lautstärke. Ton ist pro Fenster zunächst aus – am besten nur auf dem Beamer
                einschalten. P speichert einen Schnappschuss, F startet die Fotobox mit Countdown.
                Unter „Automatische Fotos“ ein Intervall von 1 bis 60 Minuten einstellen und
                einschalten. Die Live-Ansicht und der Server müssen dafür laufen.
              </p>
            </li>
            <li>
              <strong>Galerie und Beenden</strong>
              <p>
                Unter „Party-Tricks → Fotos speichern als“ zwischen „Originalfoto“ und „Foto mit
                Effekten“ wählen. Das Original enthält die gewählte Logo-Blende; das Effektfoto auch
                Bildlook, Rahmen, eingeschaltete Namen und Texte, Doktor-Boxen und aktive
                Party-Effekte. Die Auswahl gilt für Schnappschüsse, Fotobox und automatische Fotos
                und bleibt gespeichert. Fotos in der Galerie ansehen, herunterladen oder löschen.
                Effektfotos sind dort markiert. Countdown, Aufnahmeblitz und Bedienelemente
                erscheinen nicht auf dem Foto. „Stoppen“ beendet die Live-Ansicht. Zum Beenden der
                gesamten Software im Serverfenster Strg+C drücken. Zum nächsten Start{' '}
                <code>.\Start-MartinSnap.ps1</code> ausführen.
              </p>
            </li>
          </ol>
          <div className="guide-note">
            <strong>Wenn die Verbindung hängt</strong>
            <p>
              Bildquelle und Anmeldung prüfen. Bei „Verbindet“ den angezeigten Wiederholungsversuch
              abwarten; bei einem Fehler die Live-Ansicht neu starten. Nach einem Software-Update
              den Server neu starten und im Browser Strg+F5 drücken. Gespeicherte Einstellungen und
              die bestätigte Anmeldung bleiben erhalten; Blink kann gelegentlich einen neuen Code
              verlangen.
            </p>
          </div>
        </div>
      ) : (
        <>
          <p className="mb-5 text-sm leading-relaxed text-muted">
            Funktioniert in Regie und Beamer. Das gewünschte Fenster einmal anklicken, dann eine
            Taste drücken. Alle Party-Aktionen und Schalter werden mit den anderen Fenstern
            synchronisiert.
          </p>
          <dl className="shortcut-list">
            {SHORTCUTS.map(({ key, label }) => (
              <div key={key}>
                <dt>
                  <kbd>{key}</kbd>
                </dt>
                <dd>{label}</dd>
              </div>
            ))}
            <div>
              <dt>
                <kbd>H / ?</kbd>
              </dt>
              <dd>Diese Übersicht öffnen</dd>
            </div>
            <div>
              <dt>
                <kbd>Esc</kbd>
              </dt>
              <dd>Dialog schließen / Beamer verlassen</dd>
            </div>
          </dl>
          <p className="mt-5 text-xs leading-relaxed text-muted">
            Beim Schreiben und in geöffneten Dialogen sind die Aktionskürzel pausiert. Eine
            gehaltene Taste löst die Aktion nur einmal aus. Für Aktionen muss die Serververbindung
            stehen.
          </p>
        </>
      )}
    </Modal>
  );
}
